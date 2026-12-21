#!/usr/bin/env bash
# From the repository root, build committed sources and test the actual archive.
set -euo pipefail

builder=rust:1.95.0-bookworm@sha256:4c2fd73ef19c5ef9d54bee03b06b2839a392604fbfcd578ed948b71b37c1d7fb
runtime=public.ecr.aws/lambda/python:3.13@sha256:52dd585ea7dcaf2f13d7fc3c8413472c9afac1747dd56177e37bdaa94852c23a
out=$PWD/target/lambda
commit=$(git rev-parse HEAD)
mkdir -p "$out"

if [[ $# == 0 ]]; then
    repository=${GITHUB_REPOSITORY:-$(git remote get-url origin)}
    repository=${repository#https://github.com/}
    repository=${repository#git@github.com:}
    repository=${repository%.git}
    if [[ ! "$repository" =~ ^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$ ]]; then
        echo "Set GITHUB_REPOSITORY to the GitHub owner/repository for build provenance" >&2
        exit 1
    fi
    work=$(mktemp -d "$out/build.XXXXXX")
    trap 'rm -rf "$work"' EXIT
    git archive "$commit" | docker run --rm -i --platform linux/amd64 \
        -e COMMIT="$commit" -e SOURCE_DATE_EPOCH="$(git log -1 --format=%ct "$commit")" \
        -e REPOSITORY="$repository" \
        -e BUILDER="$builder" -e RUNTIME="$runtime" -e CARGO_HOME=/src/cargo-cache \
        -v "$work:/out" -w /src "$builder" bash -ec \
        'tar -xf - && bash scripts/lambda/build.sh'
    archives=("$work"/DecDSSS-v*-linux-x86_64-lambda.tar.gz)
    test "${#archives[@]}" -eq 1
    archive=${archives[0]}
elif [[ $# == 2 && $1 == --check ]]; then
    archive=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
else
    echo "Usage: bash scripts/build-lambda.sh [--check ARCHIVE]" >&2
    exit 2
fi
test -f "$archive"
name=$(basename "$archive")
docker run --rm --platform linux/amd64 --network none --read-only \
    --user 10001:10001 --tmpfs /tmp:exec,nosuid,nodev,size=512m \
    -v "$archive:/archive.tar.gz:ro" -v "$PWD/scripts/lambda/check.py:/check.py:ro" \
    --entrypoint /var/lang/bin/python3.13 "$runtime" -IB /check.py "$name" "$commit"

if [[ $# == 0 ]]; then
    mv "$archive" "$out/$name"
    (cd "$out" && shasum -a 256 "$name" | tee "$name.sha256")
fi
