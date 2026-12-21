# DecDSSS cross-platform builds

[Using DecDSSS](../README.md) · [Fork releases](https://github.com/selsamman/DecDSSS/releases) · [Builds on GitHub Actions](https://github.com/selsamman/DecDSSS/actions) · [Original project](https://github.com/CasualArclamp/DecDSSS)

[CasualArclamp](https://github.com/CasualArclamp) created DecDSSS, a narrowband
spread-spectrum modem for amateur radio and digital broadcasts. This fork
builds and tests the standalone programs on six targets. It began with
GramSurfer's need for a command-line receiver and encoder that can run on a
desktop, a Raspberry Pi or AWS Lambda. Anyone can use the binaries independently.

The v0.0.16 builds use [upstream's application source](https://github.com/CasualArclamp/DecDSSS/tree/613084d42c6ae8b4e8a604a24040be7ae6ea286e)
unchanged, including the modem, protocol, CLI, GUI and locked dependencies.
This fork adds build scripts, automated tests, packaging and optional release
workflows. We aim to contribute these tools upstream while keeping fork
maintenance separate. DecDSSS remains [GPL-3.0-or-later](../LICENSE).

## Choosing a download

| Target | Archive identifier | Contents |
| --- | --- | --- |
| Windows 10/11 x64 | `windows-x86_64` | Portable CLI and GUI |
| macOS 15+ Apple Silicon | `macos-arm64` | CLI and GUI |
| macOS 12+ Intel | `macos-x86_64` | CLI and GUI |
| Debian/Ubuntu x64 | `linux-x86_64` | CLI and GUI with ALSA |
| 64-bit Raspberry Pi OS Bookworm/Trixie | `linux-arm64` | CLI and GUI with ALSA |
| AWS Lambda Python 3.13 on Amazon Linux 2023 | `linux-x86_64-lambda` | CLI and bundled ALSA library for glibc 2.34 |

For a **published build**, choose a version from [this fork's releases](https://github.com/selsamman/DecDSSS/releases).
The [upstream releases](https://github.com/CasualArclamp/DecDSSS/releases) are
published separately by CasualArclamp.

For an **evaluation build**, open a successful run under [Actions](https://github.com/selsamman/DecDSSS/actions)
and download the matching `dist-*` artifact while signed in. These expire
after seven days. Unpack the outer ZIP and then the archive inside it.
The `signal-*` artifacts are synthetic test recordings.

Run the CLI with `--version` and `modes` to check the installation. For Lambda,
keep `libasound.so.2` beside `decdsss` and set the child process's
`LD_LIBRARY_PATH` to that directory. See [build and installation details](../docs/BUILDS.md).

## How releases work

Ordinary builds never publish a release. Pull requests, pushes to `main`
and manual CI runs build and test the programs. A Linux receiver decodes
synthetic recordings from all five desktop builds. The Lambda job tests the packaged
CLI offline in the official Python 3.13 image.

Maintainers can enable either release trigger independently. Both are off
by default, so maintainers can keep publishing manually.

| Trigger | Result when enabled |
| --- | --- |
| Daily check at 04:37 UTC (`ENABLE_NIGHTLIES`) | A dated prerelease if the default branch has changed since the last successful nightly. Previous nightlies remain available. |
| Push a version tag (`ENABLE_TAG_RELEASES`) | A release only if the tag matches the Cargo workspace version. For example, `v0.0.17` requires `0.0.17`. |

Both paths require all six targets and qualification checks to pass. The
publisher stages a draft with six binary archives, corresponding source and
`SHA256SUMS`. It verifies the uploaded files against their SHA-256 digests
before publishing. For automated deployments, pin the release tag and the
digest of the selected archive.

See [release controls and verification](../docs/RELEASES.md) and
[how we track upstream changes](../docs/FORK.md).
