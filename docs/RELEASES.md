# Prepare Release

## Prepare a versioned release

1. Merge the reviewed changes into the default branch. Verify the version
   in the workspace Cargo.toml and Cargo.lock. Keep the usual [CI](BUILDS.md)
   workflow for builds that need no release.
2. In GitHub, choose **Actions → Prepare Release → Run workflow**. Select
   the default branch and enter the version, for example `0.0.17` or
   `v0.0.17`. Click **Run workflow**. Leave tag and release creation to
   the workflow and GitHub.
3. Wait for **stage** to succeed. Follow the verified draft link in the run
   summary. Review the commit, release notes and eight attachments. Check
   that the proposed tag and target still match the summary.
4. Edit the notes as needed and select **Publish release**. This is the
   manual publication step. There is no separate tag push.

The requested version must match the application version. Forks can append
a packaging revision such as `-fork.2`. For example, entering
`0.0.16-fork.2` proposes tag `v0.0.16-fork.2` and keeps `0.0.16` in the CLI
and archive names. Choose a fresh revision for each new build.

The planner checks for a conflicting draft, published release or tag
before starting any platform builds or source packaging. The staging job
checks again after qualification. If a name is taken, review the existing
release or choose an unused revision. The workflow never replaces it.
The draft targets the full commit SHA selected when the run started.
GitHub can create the tag on publication. Pushing a tag or creating a
release manually does not start this version of the workflow.

## Controls

The release workflow is optional. It must be present on the default branch
to show **Run workflow**. It uses the built-in GitHub token. No personal
token or repository variable is needed for manual releases. The previous
`ENABLE_TAG_RELEASES` variable has no effect on this workflow.

Protect the default branch and restrict tag changes to trusted maintainers.
The **plan** job needs contents write permission because GitHub limits
[draft visibility](https://docs.github.com/en/rest/releases/releases#list-releases)
to callers with push access. It only reads release and tag metadata. The
**stage** job uses the `releases` environment and writes the draft. Allow the
default branch in any environment deployment rules. Required reviewers there
control staging. A maintainer still publishes the verified versioned draft.

Leave `ENABLE_NIGHTLIES` unset for manual publication only. Under **Settings
→ Secrets and variables → Actions → Variables**, setting it to `true` opts
into **automatic nightly prereleases**. At 04:37 UTC each day the workflow
checks the default branch against the last published nightly. A new commit,
including a workflow or documentation change, triggers a prerelease with a
unique date, short commit and run ID. Previous nightlies stay available.
Keep the corresponding source with each release when managing storage.

## Contents and verification

Both paths call the same read-only CI, including interoperation. A separate
read-only job exports the exact Git tree, vendors Cargo.lock dependencies
and checks offline metadata. The archive includes the vendored Codec2 C source,
notices and rebuild scripts. It also includes the matching Debian ALSA source
package under `alsa-source/` (the .dsc, upstream tarball and Debian changes).
Extract it and follow [the build instructions](BUILDS.md)
with Cargo's `--offline` option after installing the compiler and system headers.
GitHub's automatic source ZIP alone does not include the vendored Rust crates.

The staging job checks for five desktop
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
the failed draft and any unused nightly tag. If the proposed version is
still unused, re-run the failed jobs from Actions. Re-run the entire
workflow if the temporary artifacts expired. If the name is already in
use, start a new run with a fresh revision. Never move a published tag.
Scheduled nightly retries are independent of manual releases.

For offline checks run `python3 -B scripts/test_release.py` with Python 3.11+
and `bash scripts/source.sh DecDSSS-local-source` from the checkout root.
The latter downloads locked sources and writes to `target/dist`.
