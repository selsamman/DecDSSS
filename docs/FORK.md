# Maintaining selsamman/DecDSSS

Keep the [fork overview](../.github/README.md), this file,
`.github/upstream-release` and `.github/workflows/fork.yml` downstream.
GitHub displays the fork overview first. The [root README](../README.md)
retains the original modem guide. Offer `codex/qualification` first, then
the optional release automation in `codex/releases` and the Lambda target
in `codex/lambda`. There are no modem or application changes.

## First hosted run

Enable Actions in the fork and push `git push -u origin codex/fork` from the
reviewed local branch. **Fork checks** calls the full read-only CI on this push.
There is no need to change main, configure a token for the jobs or push a tag.
After merging to main, the normal pull-request and manual CI triggers apply.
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

For a fork-only release, give the workspace and lockfile a distinct version
such as `0.0.17-fork.1` on a reviewed release branch and use its matching tag.
Keep the original attribution. Do not re-publish an upstream tag. See
[optional publication](RELEASES.md).
