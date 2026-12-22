#!/usr/bin/env bash
# Package the exact checked-out commit plus the sources and notices of locked crates.
set -euo pipefail
# Keep macOS extended attributes out of local rehearsal archives.
export COPYFILE_DISABLE=1
name=$1
[[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || exit 2
dest=$PWD/target/dist
mkdir -p "$dest"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive --prefix="$name/" HEAD | tar -xf - -C "$work"
(
  cd "$work/$name"
  mkdir -p .cargo
  cargo vendor --locked vendor >.cargo/config.toml
  cargo metadata --offline --locked --format-version 1 >/dev/null
  mkdir alsa-source
  (cd alsa-source && bash ../scripts/lambda/debian.sh source)
)
tar -czf "$dest/$name.tar.gz" -C "$work" "$name"
