# Maintaining selsamman/DecDSSS

Keep the [fork overview](../.github/README.md), this file,
`.github/upstream-release` and `.github/workflows/fork.yml` downstream.
GitHub displays the fork overview first. The [root README](../README.md)
retains the original modem guide. The `codex/release-drafts` branch contains
the complete upstream proposal without fork maintenance files. It builds on
`codex/qualification`, `codex/releases` and `codex/lambda`. Include the final
draft change when offering releases upstream. Earlier release commits still
contain the opt-in automatic publisher. There are no modem or application
changes.

## Maintainer workflow

Use `main` for the integrated fork. The earlier `codex/fork` branch was used
to trial the full build before merging. It does not need to be kept current.
Ordinary pushes to `main` and pull requests run CI. Release preparation
runs separately on demand, even if CI already passed for that commit.

1. Push the reviewed changes to **selsamman/DecDSSS** on `main` from
   IntelliJ. Leave **Push tags** unchecked.
2. Open [Prepare Release](https://github.com/selsamman/DecDSSS/actions/workflows/release.yml)
   under **Actions**. Select **Run workflow** on `main`. Enter the new
   packaging version, for example `0.0.16-fork.2`, and start the run.
   Keep the upstream version and original attribution intact. Increment
   the last number for each subsequent packaging revision.
3. Leave the GitHub Releases page alone until the **stage** job succeeds.
   The workflow checks the proposed name, qualifies all six builds and
   prepares the draft against the exact commit. No separate tag is needed.
4. Open the verified draft from the run summary. Check the notes, six
   platform archives, source and checksums, then click **Publish release**
   when ready. See [verification and recovery](RELEASES.md).

## Upstream monitoring

GitHub schedules use the default branch. The fork workflow checks upstream
daily and on demand. A failed monitor job signals a new stable release,
unmerged commits, a merge conflict or an API error. Read its log and summary.
It never runs code from the fetched upstream branch.

## Review a synchronization

Work from a clean checkout. Use a fresh branch each time and avoid importing
upstream release tags into the fork. These commands create a local proposal.

```sh
git fetch --no-tags origin main
git fetch --no-tags https://github.com/CasualArclamp/DecDSSS.git refs/heads/main
upstream=$(git rev-parse FETCH_HEAD)
git switch -c "codex/sync-$(git rev-parse --short "$upstream")" origin/main
git log --oneline "HEAD..$upstream"
git merge --no-ff --no-commit "$upstream"
```

Review the staged diff, especially workflows, lockfile and target settings.
If Git reports conflicts, inspect `git status` and resolve each path explicitly,
or use `git merge --abort`. Never force-push main. Review any new stable
release separately and write its exact tag to `.github/upstream-release`.
If only the release changed, commit just that marker.

Commit the reviewed merge and marker, then push the new branch to origin.
Create a PR **against selsamman/DecDSSS main**. With the GitHub CLI specify
`gh pr create --repo selsamman/DecDSSS --base main --head "$(git branch --show-current)"`.
Require the full CI including interoperation. Repeat the private replay on
each target before promoting binaries. Merge with a merge commit to retain
upstream ancestry for the monitor. Do not squash synchronization PRs.
