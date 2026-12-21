"""Offline qualification in the stock AWS Lambda Python 3.13 runtime."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import tempfile
import wave


def check(archive_name, commit, work):
    system = platform.freedesktop_os_release()
    if (system["ID"], system["VERSION_ID"], platform.machine(), sys.version_info[:2],
            os.confstr("CS_GNU_LIBC_VERSION")) != ("amzn", "2023", "x86_64", (3, 13), "glibc 2.34"):
        raise RuntimeError("Unexpected Lambda runtime")
    print(system["PRETTY_NAME"], platform.machine(), platform.python_version(), platform.libc_ver())
    if Path("/dev/snd").exists():
        raise RuntimeError("Audio devices must be absent")

    package = work / "package"
    with tarfile.open("/archive.tar.gz", "r:gz") as archive:
        archive.extractall(package, filter="data")
    expected = {"decdsss", "libasound.so.2", "LICENSE", "BUILD.txt", "SHA256SUMS",
                "ALSA-copyright", "COPYING-ALSA", "Codec2.md", "COPYING-Codec2"}
    if {p.name for p in package.iterdir()} != expected or any(
        p.is_symlink() or not p.is_file() or not p.stat().st_size for p in package.iterdir()
    ):
        raise ValueError("Unexpected archive contents")
    if f"/tree/{commit}\n" not in (package / "BUILD.txt").read_text():
        raise ValueError("Archive source does not match the checkout")
    cli = package / "decdsss"
    if not os.access(cli, os.X_OK):
        raise ValueError("Missing executable permission")
    sums = "".join(f"{hashlib.sha256((package / name).read_bytes()).hexdigest()}  {name}\n"
                   for name in ("decdsss", "libasound.so.2"))
    if (package / "SHA256SUMS").read_text() != sums:
        raise ValueError("Packaged checksum mismatch")

    # The child receives only the loader path. Work and application files
    # are separate, as in a Python subprocess running from a request directory.
    def run(*args, cwd=work, timeout=90):
        result = subprocess.run(args, cwd=cwd, env={"LD_LIBRARY_PATH": str(package)},
                                capture_output=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(f"{args} failed: {result.stderr[-1000:]!r}")
        return result.stdout

    libs = run("/usr/bin/ldd", cli).decode()
    print(libs)
    if "not found" in libs or "libpipewire" in libs or f"libasound.so.2 => {package}/libasound.so.2 " not in libs:
        raise RuntimeError("Unexpected runtime dependencies")
    version = run(cli, "--version", timeout=5).decode().strip()
    if not version.startswith("decdsss ") or archive_name != f"DecDSSS-v{version.split()[1]}-linux-x86_64-lambda.tar.gz":
        raise ValueError(f"{version} disagrees with {archive_name}")
    print(version)
    modes = run(cli, "modes")
    for profile, mode, parity, repeat in [
        ("3k", "ds2-3/4", 50, 1),
        ("2k4", "ds4-2/3", 25, 2),
        ("4k", "ds2-3/4", 0, 1),
    ]:
        if mode.encode() not in modes:
            raise ValueError(f"Missing mode {mode}")
        case = work / profile
        (case / "input").mkdir(parents=True)
        payload = bytes(range(256)) + b"\x00DecDSSS\r\n" * 50
        name = "test payload.bin"
        (case / "input" / name).write_bytes(payload)
        signal = case / "signal.wav"
        run(cli, "tx", f"input/{name}", "--call", "VK2ABC", "--rate", "48000",
            "--session", "47", "-o", signal, "--profile", profile, "--mode", mode,
            "--depth", "4", "--parity", str(parity), "--repeat", str(repeat), cwd=case)
        with wave.open(str(signal), "rb") as wav:
            frames = wav.getnframes()
            if (wav.getnchannels(), wav.getframerate(), wav.getsampwidth(), wav.getcomptype()) != (1, 48000, 2, "NONE"):
                raise ValueError("Expected mono 48 kHz PCM16")
            if not frames or len(wav.readframes(frames)) != 2 * frames:
                raise ValueError("Empty or truncated WAV")
        run(cli, "rx", signal, "--profile", profile, "--out-dir", "received", cwd=case)
        if (case / "received" / name).read_bytes() != payload:
            raise ValueError("Received bytes differ")
        print(f"{profile} {mode}: {frames} mono PCM16 frames at 48000 Hz, {len(payload)} bytes recovered")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(sys.argv[1], sys.argv[2], Path(tmp))
