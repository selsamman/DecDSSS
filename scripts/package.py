"""Smoke-test and archive one native pair of release binaries."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


def package(target, commit, repository):
    system, arch = target.split("-")
    machine = platform.machine().lower()
    if system != platform.system().lower().replace("darwin", "macos") or (
        arch != {"aarch64": "arm64", "amd64": "x86_64"}.get(machine, machine)
    ):
        raise ValueError(f"{target} does not match this host")

    metadata = subprocess.check_output(["cargo", "metadata", "--locked", "--no-deps",
                                        "--format-version", "1"])
    version, = {p["version"] for p in json.loads(metadata)["packages"]}
    name = f"DecDSSS-v{version}-{target}-{commit[:12]}"
    windows = system == "windows"
    folder = Path("exe" if windows else "target/release")
    suffix = f"-v{version}.exe" if windows else ""
    cli = folder / ("decdsss" + suffix)
    gui = folder / ("decdsss-gui" + suffix)
    out = Path("target/dist")
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for binary in (cli, gui):
            if system == "macos":
                libs = subprocess.check_output(["otool", "-L", binary], text=True)
                print(libs)
                for lib in libs.splitlines()[1:]:
                    if not lib.strip().startswith(("/System/Library/", "/usr/lib/")):
                        raise ValueError(f"Non-system dependency: {lib}")
                info = subprocess.check_output(["vtool", "-show-build", binary], text=True)
                if ["minos", os.environ["MACOSX_DEPLOYMENT_TARGET"]] not in [
                    line.split() for line in info.splitlines()
                ]:
                    raise ValueError(info)
            elif system == "linux":
                libs = subprocess.check_output(["ldd", binary], text=True)
                print(libs)
                if "not found" in libs or "libpipewire" in libs or "libasound.so.2" not in libs:
                    raise ValueError(f"Unexpected Linux dependencies for {binary}")
            shutil.copy2(binary, stage)
        subprocess.run([cli, "modes"], check=True)
        subprocess.run([gui, "--version"], check=True)
        subprocess.run([sys.executable, "scripts/qualify.py", cli, "--export",
                        f"target/{target}.wav"], check=True)
        shutil.copy("LICENSE", stage)
        shutil.copy("crates/decdsss-codec2/c/COPYING", stage / "COPYING-Codec2")
        shutil.copy("crates/decdsss-codec2/README.md", stage / "Codec2.md")
        date = datetime.now(timezone.utc).isoformat()
        (stage / "BUILD.txt").write_text(
            f"DecDSSS v{version} by CasualArclamp (GPL-3.0-or-later)\n"
            f"{target} built {date}\nSource https://github.com/{repository}/tree/{commit}\n"
            "See Cargo.lock for dependencies and scripts for build instructions.\n",
            encoding="utf-8")
        shutil.make_archive(str(out / name), "zip" if windows else "gztar", stage)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("commit")
    parser.add_argument("repository")
    package(**vars(parser.parse_args()))
