"""Plan releases read-only. Publish only verified drafts from a separate job."""
from datetime import datetime, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import tomllib

TARGETS = ("windows-x86_64", "macos-arm64", "macos-x86_64",
           "linux-arm64", "linux-x86_64", "source")


def api(endpoint, method="GET", **fields):
    cmd = ["gh", "api", f"repos/{os.environ['GITHUB_REPOSITORY']}/{endpoint}",
           "--method", method]
    if fields:
        cmd.extend(["--input", "-"])
    return json.loads(subprocess.check_output(cmd, input=json.dumps(fields).encode()))


def plan(event, ref, version, sha):
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[A-Za-z0-9.-]+)?", version):
        raise ValueError(f"Unsupported version {version}")
    if event == "push":
        if ref != f"refs/tags/v{version}":
            raise ValueError(f"{ref} does not match Cargo.toml v{version}")
        return f"v{version}"
    if event != "schedule":
        raise ValueError(event)
    # Drafts and unrelated prereleases cannot suppress a retry.
    page = 1
    while True:
        items = api(f"releases?per_page=100&page={page}")
        nightlies = [r for r in items if not r["draft"] and r["prerelease"]
                     and r["tag_name"].startswith("nightly-")]
        if nightlies:
            latest = max(nightlies, key=lambda r: r["published_at"])
            if latest["target_commitish"] == sha:
                return ""
            break
        if len(items) < 100:
            break
        page += 1
    date = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"nightly-{date}-{sha[:12]}-{os.environ['GITHUB_RUN_ID']}"


def checksums(directory, version, sha):
    expected = {f"DecDSSS-v{version}-{target}-{sha[:12]}." +
                ("zip" if target.startswith("windows") else "tar.gz")
                for target in TARGETS}
    expected.add(f"DecDSSS-v{version}-linux-x86_64-lambda.tar.gz")
    files = sorted(directory.iterdir())
    if {p.name for p in files} != expected:
        raise ValueError(f"Missing or unexpected assets: {expected ^ {p.name for p in files}}")
    if any(not p.is_file() or p.is_symlink() or not p.stat().st_size for p in files):
        raise ValueError("Invalid asset")
    sums = directory / "SHA256SUMS"
    hashes = {}
    for path in files:
        with path.open("rb") as f:
            hashes[path.name] = hashlib.file_digest(f, "sha256").hexdigest()
    sums.write_text("".join(f"{h}  {name}\n" for name, h in hashes.items()))
    hashes[sums.name] = hashlib.sha256(sums.read_bytes()).hexdigest()
    return hashes


def upload(endpoint, path):
    # Address this draft by numeric ID even if a published tag already exists.
    conn = http.client.HTTPSConnection("uploads.github.com", timeout=180)
    try:
        url = f"/repos/{os.environ['GITHUB_REPOSITORY']}/{endpoint}/assets?name={path.name}"
        with path.open("rb") as stream:
            conn.request("POST", url, body=stream, headers={
                "User-Agent": "DecDSSS-release",
                "Authorization": "Bearer " + os.environ["GH_TOKEN"],
                "Content-Type": "application/octet-stream",
                "Content-Length": str(path.stat().st_size),
            })
        response = conn.getresponse()
        if response.status in (408, 500, 502, 503, 504):
            raise ConnectionError(f"Upload failed: {path.name}, HTTP {response.status}")
        if response.status != 201:
            raise RuntimeError(f"Upload failed: {path.name}, HTTP {response.status}")
    finally:
        conn.close()


def already_uploaded(endpoint, name, digest):
    # A lost response can mean GitHub already has the complete file.
    # Never delete or overwrite a conflicting asset on a release.
    draft = api(endpoint)
    if not draft["draft"]:
        raise ValueError("Release is no longer a draft")
    for asset in draft["assets"]:
        if asset["name"] == name:
            if asset["state"] == "uploaded" and asset.get("digest") == "sha256:" + digest:
                return True
            raise ValueError(f"Conflicting or incomplete draft asset: {name}")
    return False


def upload_with_retries(endpoint, path, digest):
    delays = (0, 15, 30, 60)
    for attempt, delay in enumerate(delays):
        if delay:
            time.sleep(delay)
        try:
            if attempt and already_uploaded(endpoint, path.name, digest):
                return
            upload(endpoint, path)
            return
        except (socket.gaierror, TimeoutError, ConnectionError, http.client.IncompleteRead,
                subprocess.CalledProcessError) as error:
            if attempt == len(delays) - 1:
                raise
            print(f"Retrying {path.name} in {delays[attempt + 1]}s after {error}", flush=True)


def publish(directory, tag, version, sha):
    nightly = tag.startswith("nightly-")
    hashes = checksums(directory, version, sha)
    repo = os.environ["GITHUB_REPOSITORY"]
    date = datetime.now(timezone.utc).date()
    title = f"DecDSSS nightly {date} ({sha[:12]})" if nightly else f"DecDSSS {tag}"
    notes = (f"Built {date} UTC from [{sha}](https://github.com/{repo}/tree/{sha}).\n\n"
             "Windows x64, macOS arm64 and Intel, Linux arm64 and x86_64 (ALSA). "
             "Desktop archives contain the CLI and GUI. The separate linux-x86_64-lambda "
             "archive contains the CLI and libasound.so.2 for Amazon Linux 2023. "
             "Verify against SHA256SUMS.\n\n"
             "DecDSSS by CasualArclamp, GPL-3.0-or-later. The source archive includes "
             "the build scripts, Codec2, ALSA sources and locked Rust dependencies with their licences.")
    draft = api("releases", "POST", tag_name=tag, target_commitish=sha,
                name=title, body=notes, draft=True, prerelease=nightly,
                generate_release_notes=not nightly)
    endpoint = f"releases/{draft['id']}"
    for name, digest in hashes.items():
        upload_with_retries(endpoint, directory / name, digest)
    remote = api(endpoint)
    assets = remote["assets"]
    if (not remote["draft"] or remote["tag_name"] != tag or
            len(assets) != len(hashes) or
            {a["name"]: a["digest"] for a in assets if a["state"] == "uploaded"} !=
            {name: "sha256:" + digest for name, digest in hashes.items()}):
        raise ValueError("Draft or uploaded assets changed, leaving unpublished")
    if nightly:
        # Keep previous tags and releases untouched. Never move a rolling tag.
        api("git/refs", "POST", ref=f"refs/tags/{tag}", sha=sha)
    elif tag != f"v{version}" or api(f"commits/{tag}")["sha"] != sha:
        raise ValueError("Tag changed during qualification")
    api(endpoint, "PATCH", draft=False)


if __name__ == "__main__":
    env = os.environ
    version = tomllib.loads(Path("Cargo.toml").read_text())["workspace"]["package"]["version"]
    sha = env["GITHUB_SHA"]
    if sys.argv[1:] == ["plan"]:
        tag = plan(env["GITHUB_EVENT_NAME"], env["GITHUB_REF"], version, sha)
        with open(env["GITHUB_OUTPUT"], "a") as out:
            print(f"tag={tag}", file=out)
            print(f"source=DecDSSS-v{version}-source-{sha[:12]}", file=out)
        print(f"Qualifying {tag}" if tag else "Already published this commit")
    elif sys.argv[1:] == ["publish"]:
        publish(Path("assets-to-publish"), env["RELEASE_TAG"], version, sha)
    else:
        sys.exit("Expected plan or publish")
