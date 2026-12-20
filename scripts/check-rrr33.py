"""Private offline replay. Only paths supplied by the operator are read."""
import argparse
import hashlib
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import wave


def checked(directory, name, digest):
    path = directory / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected recording: {path}")
    return path


def controls(iq, work):
    # AM envelope, centred in signed PCM16. Keep time during a dropout.
    with wave.open(str(iq), "rb") as wav:
        pairs = struct.iter_unpack("<hh", wav.readframes(86 * 16000))
        audio = b"".join(struct.pack("<h", math.isqrt(i*i + q*q) - 16000)
                         for i, q in pairs)
    for name, end, start, stop in [
        ("early", 48, 0, 0), ("gap", 65, 26, 44), ("parity", 86, 21, 51)
    ]:
        pcm = bytearray(audio[:end * 32000])
        pcm[start*32000:stop*32000] = bytes((stop-start) * 32000)
        path = work / (name + ".wav")
        with wave.open(str(path), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(pcm)
        yield path


def replay(cli, samples, extended, work):
    def decode(case, *inputs, iq=False, incomplete=False):
        print(f"Checking {case}", flush=True)
        out = work / case
        out.mkdir()
        result = subprocess.run(
            [cli, "rx", "--profile", "3k", "--out-dir", out,
             *(["--iq"] if iq else []), *inputs],
            cwd=work, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        page = out / "RNEI-RRR33.html"
        if incomplete:
            if list(out.glob("*.html")) or b"0 file(s) complete" not in result.stdout or b"RNEI/RRR" not in result.stdout:
                raise ValueError(f"{case}: expected header but no complete file\n{result.stdout!r}")
            return
        data = page.read_bytes() if page.exists() else b""
        digest = hashlib.sha256(data).hexdigest()
        if len(data) != 18297 or digest != "a92b1a2e525859d0793174a23567a70e42f945c1ce9c51227a8b0d1f038e1594":
            raise ValueError(f"{case}: {len(data)} bytes, SHA-256 {digest}\n{result.stdout!r}")
        if case == "parity":
            pattern = 'rebuilt:56,map:"' + 'r'*56 + 'g'*56 + '"'
            if pattern not in page.with_suffix(".js").read_text(encoding="utf-8"):
                raise ValueError("Expected reconstruction from parity frames alone")
        print(f"{case}: {len(data)} bytes, SHA-256 {digest}", flush=True)

    win = checked(samples, "win_dsss_iq.wav",
                  "09a2c0662b14a19e23dca44d6603cbc19ae7d8c1d134e6d439ab8a05739b73cd")
    decode("win", win, iq=True)
    if extended:
        early, gap, parity = controls(win, work)
        decode("early", early, incomplete=True)
        decode("gap", gap, incomplete=True)
        decode("pooled", early, gap)
        decode("parity", parity)
        air = checked(samples, "air_dsss_iq.wav",
                      "b02f615354049a1a60080a278754b58879d42a523c15e7aa0ca653763bf35d9e")
        decode("air", air, iq=True, incomplete=True)
        decode("win-air", win, air, iq=True)
        decode("air-win", air, win, iq=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--extended", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        replay(args.cli.resolve(), args.samples.resolve(), args.extended, Path(tmp))
