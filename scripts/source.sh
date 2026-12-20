#!/usr/bin/env bash
# Package exactly the tagged tree plus the sources and notices of locked crates.
set -euo pipefail
name=$1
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
)
tar -czf "$dest/$name.tar.gz" -C "$work" "$name"
