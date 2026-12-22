# Release drafts and optional nightlies

## Prepare a versioned release

1. Review the commit and check the version in the workspace Cargo.toml and
   Cargo.lock. The workflow runs from the tagged revision. Use a commit
   containing this draft workflow.
2. Push a **new tag** such as `v0.0.17` for version `0.0.17`. For a fork
   packaging the same application version, append `-fork.1`, `-fork.2`, etc.
   The suffix changes only the tag. The version in the CLI and archive names
   stays the same. The tag is public in a public repository.
3. Watch **Actions → Release drafts and optional nightlies**. The workflow
   checks the version, runs the full build and prepares corresponding source.
   After all checks pass it stages the files in an unpublished draft.
4. Wait for the **stage** job to succeed. Its summary links to the draft
   and lists the archive checksums. Review the commit, edit the release
   notes and check all eight attachments. Choose **Publish release** in
   GitHub when ready. A version tag never publishes automatically.

Create the tag in your Git client. Creating a release on GitHub in advance
can leave a conflicting draft or a public release without its downloads.
If a draft or release already exists for a tag, the workflow stops without
replacing it. Moving or deleting a tag does not trigger a new build.

## Controls

[CI](BUILDS.md) runs independently. Use **CI → Run workflow** on the
default branch for a build without a release. No tag is needed.

With this workflow installed, new version tags prepare drafts by default.
Set `ENABLE_TAG_RELEASES` to `false` to disable this, or omit the release
workflow entirely. Leave `ENABLE_NIGHTLIES` unset for manual publication
only. Both are repository variables under **Settings → Secrets and variables
→ Actions → Variables**. No personal token is required.

Restrict tag creation and updates to trusted maintainers. Review the
`releases` environment policies for the intended tags and branches. Required
reviewers there control whether the job can stage files. Maintainers still
choose when to publish a versioned draft.

Setting `ENABLE_NIGHTLIES` to `true` separately opts into **automatic nightly
prereleases**. At 04:37 UTC each day the workflow checks the default branch
against the last published nightly. A new commit, including a workflow or
documentation change, triggers a prerelease with a unique date, short commit
and run ID. Previous nightlies stay available. Keep the corresponding source
with each release when managing storage.

## Contents and verification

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
states and SHA-256 digests against the local files. Versioned drafts include
GitHub's generated notes. Verify downloads together with `sha256sum -c SHA256SUMS`
or `shasum -a 256 -c SHA256SUMS`. These checksums are not signatures.

For Lambda deployments, pin an explicit release tag and archive SHA-256.
The download convention is
`https://github.com/OWNER/DecDSSS/releases/download/<TAG>/DecDSSS-v<VERSION>-linux-x86_64-lambda.tar.gz`.
Use the same release's `SHA256SUMS` to obtain the archive digest after
reviewing the release. The inner manifest covers the two runtime files.
The Lambda filename omits the commit for stable version-based downloads.
The qualification job verifies the full commit in BUILD.txt before upload.

Artifact transfers and transient draft asset upload failures use the same
15, 30 and 60 second retry delays. After a lost upload response the publisher
checks the draft first. It accepts a matching SHA-256, retries a missing asset
and stops for a conflicting or incomplete asset. Draft creation, tag creation
and publication are never automatically repeated within the job.

A failed upload or verification can leave an incomplete draft. Do not
publish it. Inspect the error, preserve any edited notes and discard only
the failed draft and any unused nightly tag. Keep the original version tag.
Re-run the failed jobs from Actions, or re-run the whole workflow if
temporary artifacts have expired. Never replace a published tag.
The next scheduled run retries unpublished work independently.

For offline checks run `python3 -B scripts/test_release.py` with Python 3.11+
and `bash scripts/source.sh DecDSSS-local-source` from the checkout root.
The latter downloads locked sources and writes to `target/dist`.
