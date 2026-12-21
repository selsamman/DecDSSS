# Optional releases

[CI](BUILDS.md) runs independently. Keep both repository variables unset for
manual publication. The release workflow can also be omitted entirely.
Before enabling publication, restrict tag creation and updates to trusted
maintainers, review workflows on the default branch and configure the
`releases` environment. Required reviewers there add a final approval step
to **both** release types. No personal token is required.

Under Settings → Secrets and variables → Actions → Variables, enable either
capability by setting its variable to the string `true`.

* `ENABLE_NIGHTLIES` checks the default branch at 04:37 UTC each day.
  The last published nightly's source commit suppresses repeat builds.
  A new commit, including a workflow or documentation change, triggers a
  fresh prerelease with a unique date, short commit and run ID. Previous
  nightlies stay available. Review storage and prune old ones manually if
  needed, keeping the corresponding source with each release.
* `ENABLE_TAG_RELEASES` handles a push of a `v*` tag. First update the workspace
  version and Cargo.lock together and merge the reviewed change. For version
  0.0.17, tag that commit `v0.0.17`. The workflow rejects mismatches before
  starting builds and checks the remote tag again before publishing.

The tag workflow comes from the tagged revision. Only tag reviewed code.
Scheduled workflows run from the default branch. Check that Actions and
schedules are enabled, especially on a fork. For a build without publication,
use **CI → Run workflow**. No tag is needed.

Both paths call the same read-only CI, including interoperation. A separate
read-only job exports the exact Git tree, vendors Cargo.lock dependencies
and checks offline metadata. The archive includes the vendored Codec2 C source,
notices and rebuild scripts. It also includes the matching Debian ALSA source
package under `alsa-source/` (the .dsc, upstream tarball and Debian changes).
Extract it and follow [the build instructions](BUILDS.md)
with Cargo's `--offline` option after installing the compiler and system headers.
GitHub's automatic source ZIP alone does not include the vendored Rust crates.

Only the final job has contents write access. It checks for five desktop
archives, the qualified Lambda CLI archive and one source archive,
generates SHA256SUMS, creates a draft and verifies the uploaded asset names,
states and SHA-256 digests before publishing. Official releases use GitHub's
generated notes too. Verify downloads together with `sha256sum -c SHA256SUMS`
or `shasum -a 256 -c SHA256SUMS`. These checksums are not signatures.

For Lambda deployments, pin an explicit release tag and archive SHA-256.
The download convention is
`https://github.com/OWNER/DecDSSS/releases/download/v<VERSION>/DecDSSS-v<VERSION>-linux-x86_64-lambda.tar.gz`.
Use the same release's `SHA256SUMS` to obtain the archive digest after
reviewing the release. The inner manifest covers the two runtime files.
The Lambda filename omits the commit for stable version-based downloads.
The qualification job verifies the full commit in BUILD.txt before upload.

Artifact transfers and transient draft asset upload failures use the same
15, 30 and 60 second retry delays. After a lost upload response the publisher
checks the draft first. It accepts a matching SHA-256, retries a missing asset
and stops for a conflicting or incomplete asset. Draft creation, tag creation
and publication are never automatically repeated within the job.

A failed upload or verification can leave a draft and, for nightlies, an
unpublished tag. Inspect these in GitHub before retrying. Discard only the
failed draft and its unused nightly tag if necessary. Never replace a
published tag. Re-run the whole workflow if temporary artifacts have expired.
The next scheduled run retries unpublished work independently.

For offline checks run `python3 -B scripts/test_release.py` with Python 3.11+
and `bash scripts/source.sh DecDSSS-local-source` from the checkout root.
The latter downloads locked sources and writes to `target/dist`.
