#!/usr/bin/env bash
# Verified Bullseye packages. Never install a second glibc into the build image.
set -euo pipefail

fetch() {
    local file=${1##*/}
    curl --fail --silent --show-error --location --retry 3 \
        "https://deb.debian.org/debian/pool/main/$1" -o "$file"
    echo "$2  $file" | shasum -a 256 -c -
}

case "$1" in
    build)
        fetch a/alsa-lib/libasound2_1.2.4-1.1_amd64.deb d8c9b5182768db2a7c5c73f1eed0b1be1431ae4f41084d502b325d06d5b0f648
        fetch a/alsa-lib/libasound2-dev_1.2.4-1.1_amd64.deb 73d8b3fa8d161c7a9f3dcb38718925eaf8dbd9d94c1d687087b23aa0719f53e5
        fetch g/glibc/libc6_2.31-13+deb11u11_amd64.deb 05f7264da867b37f4c5ce49266b558ea1e81e05a9464f623152fca70f3550282
        ;;
    source)
        fetch a/alsa-lib/alsa-lib_1.2.4-1.1.dsc d9715901cbfcd2fe53373b7d3fa8acafb90e02ad8e1bc48aa758c670d10b6138
        fetch a/alsa-lib/alsa-lib_1.2.4.orig.tar.bz2 f7554be1a56cdff468b58fc1c29b95b64864c590038dd309c7a978c7116908f7
        fetch a/alsa-lib/alsa-lib_1.2.4-1.1.debian.tar.xz 6c5259a724a3d034590ccdfa8fc5a907a7927d97ed9d5864388d0d54d2eaa2eb
        ;;
    *) exit 2 ;;
esac
