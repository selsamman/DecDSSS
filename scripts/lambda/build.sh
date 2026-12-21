#!/usr/bin/env bash
# Inside the disposable x86_64 Rust builder only. See scripts/build-lambda.sh.
set -euo pipefail
test "$PWD" = /src
test "$(dpkg --print-architecture)" = amd64

bash scripts/lambda/debian.sh build
dpkg-deb -x libasound2_*.deb /
dpkg-deb -x libasound2-dev_*.deb /
test "$(pkg-config --modversion alsa)" = 1.2.4

# Bookworm's libm binds hypot/hypotf at GLIBC_2.35. Put only Bullseye's
# libm in the link search path. The runtime supplies its own libm and libc.
dpkg-deb -x libc6_*.deb older
mkdir compat
cp older/lib/x86_64-linux-gnu/libm.so.6 compat/libm.so
cargo rustc --locked --release --no-default-features -p decdsss-cli -- -L native=/src/compat

version=$(python3 -c 'import tomllib; print(tomllib.load(open("Cargo.toml","rb"))["workspace"]["package"]["version"])')
mkdir package
cp target/release/decdsss package/
strip package/decdsss
cp -L /usr/lib/x86_64-linux-gnu/libasound.so.2 package/
test "$(LD_LIBRARY_PATH=/src/package package/decdsss --version)" = "decdsss $version"
python3 scripts/lambda/check-abi.py package/decdsss package/libasound.so.2

cp LICENSE package/
cp crates/decdsss-codec2/c/COPYING package/COPYING-Codec2
cp crates/decdsss-codec2/README.md package/Codec2.md
cp /usr/share/doc/libasound2/copyright package/ALSA-copyright
cp /usr/share/common-licenses/LGPL-2.1 package/COPYING-ALSA
cat >package/BUILD.txt <<END
DecDSSS v$version by CasualArclamp (GPL-3.0-or-later)
Linux x86_64 CLI for AWS Lambda Python 3.13 (Amazon Linux 2023)
Source https://github.com/$REPOSITORY/tree/$COMMIT
Source date $(date -u -d "@$SOURCE_DATE_EPOCH" +%FT%TZ)
Build with bash scripts/build-lambda.sh using $(rustc --version)
Builder $BUILDER
Runtime $RUNTIME
Debian libasound2 1.2.4-1.1 amd64 (LGPL-2.1+), Codec2 (LGPL-2.1)
The release source archive includes alsa-source/ and the locked Rust dependencies.
Bullseye libc6 2.31-13+deb11u11 libm used at link time only.
Set LD_LIBRARY_PATH to the directory containing decdsss and libasound.so.2.
END
chmod 755 package/decdsss
chmod 644 package/{libasound.so.2,LICENSE,COPYING-*,*.md,ALSA-copyright,BUILD.txt}
(cd package && sha256sum decdsss libasound.so.2 >SHA256SUMS)
tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner \
    -czf "/out/DecDSSS-v$version-linux-x86_64-lambda.tar.gz" -C package .
