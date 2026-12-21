# Portable builds and qualification

Run **CI** from Actions, open a pull request, or push to main. It has read access
and cannot publish releases. Download the matching `dist-*` artifact within
seven days. Unpack the inner tarball (ZIP on Windows) to keep execute permissions.
Desktop archives contain both programs, licences and a build record. The
[Lambda archive](#aws-lambda-python-313) contains only the CLI and its runtime files.
Treat pull-request binaries as untrusted code.

For integration testing, use a trusted build at a known commit. A release
tag is optional. Extract the CLI (`decdsss` or `decdsss-v<version>.exe`) and
run it with `--version` and `modes` on the target machine. The CLI works
independently of the GUI. Check the actual output file when testing reception
because a clean exit is possible with no recovered payload. Keep the licences,
build record and matching source with any distribution.

Artifact transfers retry on the same runner after 15, 30 and 60 seconds.
The build and radio tests run once. An upload retry can replace a partial
artifact with the same unique name. Each download attempt uses a fresh
directory. A fourth failure fails the job and blocks dependent jobs.

| System | Native runner | Distribution build |
| --- | --- | --- |
| Windows 10/11 x64 | windows-2025 | MSVC, static CRT, versioned EXEs |
| macOS 15+ Apple Silicon | macos-15 | arm64, deployment target 15.0 |
| macOS 12+ Intel | macos-15-intel | x86_64, deployment target 12.0 |
| Debian/Ubuntu x86_64 | ubuntu-24.04 | Debian 12 container |
| Debian/Raspberry Pi OS arm64 | ubuntu-24.04-arm | Debian 12 container |
| AWS Lambda Python 3.13 x86_64 | ubuntu-24.04 | Amazon Linux 2023 qualification, glibc 2.34 |

These are deployment targets. The hosted jobs do not exercise older OS versions,
a physical radio, a window server or audio hardware. The GUI smoke test runs
`--version`. The binaries are not signed for distribution or notarized.

Both desktop Linux jobs build and test with PipeWire and ALSA, then build the distribution
with ALSA alone. This allows a machine without PipeWire to start the CLI.
Use 64-bit Bookworm or Trixie, Ubuntu 24.04 or a compatible system with glibc
and libasound.so.2 (libasound2 or libasound2t64). The GUI also needs a desktop
and OpenGL. Check `ldd` on the target. No 32-bit Pi or musl build is implied.
See [Linux setup](LINUX.md) to enable PipeWire.

## AWS Lambda Python 3.13

Use the **dist-linux-x86_64-lambda** artifact for file-based encoding and
decoding. The general-purpose Bookworm executable can require GLIBC_2.35
for `hypot` and `hypotf`. Amazon Linux 2023 supplies glibc 2.34.

From a clean checkout with Docker running, build the committed revision.
On an ARM Mac Docker must support linux/amd64 emulation.

```sh
bash scripts/build-lambda.sh
cd target/lambda
shasum -a 256 -c DecDSSS-v*-linux-x86_64-lambda.tar.gz.sha256
```

To recheck an existing archive, check out its source revision and run
`bash scripts/build-lambda.sh --check /path/to/DecDSSS-v0.0.16-linux-x86_64-lambda.tar.gz`.
The builder and the [official AWS runtime](https://docs.aws.amazon.com/lambda/latest/dg/python-image.html)
are pinned by digest in the script. Update these pins deliberately.

The Rust 1.95.0 Bookworm builder uses the locked CLI dependencies with
PipeWire disabled. It extracts SHA-256-verified Bullseye libasound2 and
development files (1.2.4-1.1) and links against just the libm from libc6
2.31-13+deb11u11. Both shipped ELF files must pass the glibc symbol check.
The loader, libc and libm come from the runtime. No GUI is built.

The second container extracts the finished tarball as an unprivileged user
with a read-only root, writable temporary space, no network and no sound card.
It checks licences, hashes, executable mode, dynamic linking, version and modes.
Three Python subprocess tests cover DS2 3/4 and DS4 2/3 across 3k, 2k4 and 4k,
including repeat transmission. Each requires a complete 48 kHz mono PCM16
WAV and byte-identical recovered data. No packages are installed at runtime.

For deployment, verify the [release checksum](RELEASES.md), extract the tarball
with permissions intact, and keep `decdsss` and `libasound.so.2` together.
Preserve mode 0755 on the executable when creating the deployment ZIP. Pass
an absolute executable path and a private writable working directory. Limit
the loader path to the child process. For example, with `directory` and
`work` as absolute Python paths, the following checks the installation.

```python
import subprocess

subprocess.run([directory / "decdsss", "--version"], cwd=work,
               env={"LD_LIBRARY_PATH": str(directory)}, check=True, timeout=5)
```

File operations never need a sound card. The existing CLI links the ALSA
backend at startup, so the shared library is required even for WAV files.
Retain the notices and corresponding source when redistributing.

## Local checks

Use Rust 1.95.0, a native C compiler and Python 3.9 or later. CI pins Rust and
uses Cargo.lock. Formatting and Clippy use a separate newer toolchain.
Update the build compiler and both Linux image digests together.
On macOS install Xcode command line tools and export
`MACOSX_DEPLOYMENT_TARGET=15.0` on arm64 or `12.0` on Intel before building.

```sh
rustup toolchain install 1.100.1 --profile minimal --component clippy,rustfmt
cargo +1.100.1 fmt --all --check
cargo +1.100.1 clippy --locked --workspace --all-targets -- -D warnings
cargo build --locked --workspace --all-targets
cargo test --locked --workspace
cargo build --locked --release -p decdsss-cli -p decdsss-gui
python3 scripts/qualify.py target/release/decdsss --export target/signal.wav
```

Append `--no-default-features` to the release command on Linux. On Windows use
`powershell -ExecutionPolicy Bypass -File scripts/build-portable.ps1` instead
of the release command and pass the versioned CLI from `exe` to Python.
For an archive, run `python3 scripts/package.py macos-arm64 "$(git rev-parse HEAD)" OWNER/DecDSSS`
with the appropriate platform from the CI matrix and repository. Use a clean
checkout. This runs the checks on the actual distribution files.

Each builder transmits a binary file with a fixed session, applies a seeded
channel and checks the received bytes in a fresh directory. Cases cover DS2
3/4 at 3 kHz, DS8 1/2 with fading and clock error at 2.4 kHz and CSK64 1/2 at
4 kHz. A Linux x86_64 receiver repeats the 3 kHz test with all five recordings.
Use `--receive other-builder.wav` in place of `--export target/signal.wav` to
do this locally. The payload must agree even if floating-point samples differ.

## Optional private reception check

For each platform run the unpacked CLI locally with the operator's original
16 kHz stereo IQ excerpts. Keep them outside the checkout and Actions.
No capture, received HTML or statistics file is distributed.

```sh
python3 scripts/check-rrr33.py /path/to/decdsss /path/to/samples --extended
```

Without `--extended` only `win_dsss_iq.wav` is needed. This is the RNEI RRR-33
transmission on WRMI 5850 kHz, 20 December 2026. Use **3 kHz**.
Success requires exactly 18,297 bytes in RNEI-RRR33.html and SHA-256
`a92b1a2e525859d0793174a23567a70e42f945c1ce9c51227a8b0d1f038e1594`.
A successful receiver exit alone is insufficient.

The extended run also needs `air_dsss_iq.wav`. It checks an incomplete
reception, both input orders, two individually incomplete mono copies that
succeed together and recovery of all 56 systematic frames from parity alone.
Only the frame map is checked in the parity sidecar. Timestamps and signal
levels may vary. All receiver output is temporary.
