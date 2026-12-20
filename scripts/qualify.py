"""Exercise the shipped CLI offline, or receive another builder's synthetic WAV."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def qualify(cli, work, export=None, receive=None):
    payload = work / "reference.bin"
    expected = bytes(range(256)) + b"\x00DecDSSS\r\n" * 50
    payload.write_bytes(expected)

    def run(*args):
        subprocess.run([cli, *args], cwd=work, check=True)

    def check(profile, recording):
        out = work / profile
        out.mkdir()
        run("rx", "--profile", profile, "--out-dir", out, recording)
        recovered = out / payload.name
        if not recovered.is_file() or recovered.read_bytes() != expected:
            raise ValueError(f"{profile}: missing or corrupt {recovered.name}")

    if receive:
        check("3k", receive)
        return

    for profile, mode, impairments in [
        ("3k", "ds2-3/4", ["--snr", "18", "--offset", "6"]),
        ("2k4", "ds8-1/2", ["--snr", "10", "--fading", "good", "--clock-ppm", "25"]),
        ("4k", "csk64-1/2", ["--snr", "12", "--offset", "12"]),
    ]:
        print(f"Testing {profile} {mode}", flush=True)
        tx = work / "tx.wav"
        wav = work / (profile + ".wav")
        run("tx", payload, "--call", "VK2ABC", "--session", "47",
            "--mode", mode, "--profile", profile, "--parity", "50", "-o", tx)
        run("channel", tx, wav, "--profile", profile, "--seed", "33", *impairments)
        check(profile, wav)
    if export:
        export.write_bytes((work / "3k.wav").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", type=Path, help="save the synthetic 3 kHz recording")
    group.add_argument("--receive", type=Path, help="check a synthetic 3 kHz recording")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        qualify(args.cli.resolve(), Path(tmp), args.export,
                args.receive.resolve() if args.receive else None)
