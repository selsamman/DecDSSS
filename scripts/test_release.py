"""Offline publication tests. No tokens, tags or network calls required."""
import hashlib
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import call, patch

import release


@patch.dict(os.environ, GITHUB_REPOSITORY="example/DecDSSS", GITHUB_RUN_ID="101",
            GITHUB_EVENT_NAME="workflow_dispatch", REQUESTED_VERSION="1.2.3")
class Releases(unittest.TestCase):
    @patch("release.api", return_value=[])
    def test_manual_version(self, api):
        for version in ("1.2.3", "v1.2.3", " 1.2.3 "):
            self.assertEqual(release.plan("workflow_dispatch", version, "1.2.3", "abc"), "v1.2.3")
        self.assertEqual(api.call_args_list, [call("releases?per_page=100&page=1"),
                                              call("git/matching-refs/tags/v1.2.3")] * 3)

    @patch("release.api")
    def test_invalid_inputs_never_reach_api(self, api):
        for value in ("", "v1.2.3-fork.0", "v1.2.3-fork.1-extra", "v1.2.4-fork.1",
                      "refs/tags/v1.2.3", "v1.2.3-rc.1", "1.2.3\ntag=other", "1.2.4"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                release.plan("workflow_dispatch", value, "1.2.3", "abc")
        for event in ("push", "pull_request", "release"):
            with self.assertRaises(ValueError):
                release.plan(event, "1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_packaging_revision(self, api):
        api.side_effect = [[{"tag_name": "v1.2.3-fork.1", "draft": False}],
                           [{"ref": "refs/tags/v1.2.3-fork.20"}]]
        self.assertEqual(release.plan("workflow_dispatch", "1.2.3-fork.2", "1.2.3", "abc"),
                         "v1.2.3-fork.2")

    @patch("release.api")
    def test_preflight_detects_drafts_and_published_releases(self, api):
        for draft in (True, False):
            api.side_effect = [[{"tag_name": "other"}] * 100,
                               [{"tag_name": "v1.2.3", "draft": draft}]]
            with self.assertRaisesRegex(ValueError, "already exists"):
                release.plan("workflow_dispatch", "1.2.3", "1.2.3", "abc")
        self.assertTrue(all(len(c.args) == 1 for c in api.call_args_list))

    @patch("release.api")
    def test_preflight_detects_existing_tag(self, api):
        api.side_effect = [[], [{"ref": "refs/tags/v1.2.3"}]]
        with self.assertRaisesRegex(ValueError, "Tag v1.2.3 already exists"):
            release.plan("workflow_dispatch", "v1.2.3", "1.2.3", "abc")

    @patch("release.api")
    def test_nightly(self, api):
        api.return_value = [dict(prerelease=True, draft=False, tag_name="nightly-1",
                                 target_commitish="abc", published_at="2026-01-01")]
        self.assertFalse(release.plan("schedule", "", "1.2.3", "abc"))
        self.assertTrue(release.plan("schedule", "", "1.2.3", "def"))
        api.return_value[0]["draft"] = True
        self.assertTrue(release.plan("schedule", "", "1.2.3", "abc"))

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name) / "assets"
        self.directory.mkdir()
        self.summary = Path(work.name) / "summary"
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.summary)
        for target in release.TARGETS:
            ext = "zip" if target.startswith("windows") else "tar.gz"
            (self.directory / f"DecDSSS-v1.2.3-{target}-abc.{ext}").write_bytes(b"fixture")
        self.lambda_archive = self.directory / "DecDSSS-v1.2.3-linux-x86_64-lambda.tar.gz"
        self.lambda_archive.write_bytes(b"lambda")

    @patch("release.api")
    def test_missing_lambda(self, api):
        self.lambda_archive.unlink()
        with self.assertRaises(ValueError):
            release.prepare_draft(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_missing_platform(self, api):
        next(self.directory.glob("*.zip")).unlink()
        with self.assertRaises(ValueError):
            release.prepare_draft(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_missing_source(self, api):
        next(self.directory.glob("*-source-*")).unlink()
        with self.assertRaises(ValueError):
            release.prepare_draft(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_wrong_event_or_tag(self, api):
        with self.assertRaises(ValueError):
            release.prepare_draft(self.directory, "v1.2.3-fork.1", "1.2.3", "abc")
        with self.assertRaises(ValueError):
            release.publish_nightly(self.directory, "nightly-20260101-abc-101", "1.2.3", "abc")
        with patch.dict(os.environ, GITHUB_EVENT_NAME="schedule"):
            with self.assertRaises(ValueError):
                release.publish_nightly(self.directory, "v1.2.3", "1.2.3", "abc")
            with self.assertRaises(ValueError):
                release.prepare_draft(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_release_created_during_build(self, api):
        api.side_effect = [[], [], [{"tag_name": "v1.2.3", "draft": False}]]
        release.plan("workflow_dispatch", "v1.2.3", "1.2.3", "abc")
        with self.assertRaisesRegex(ValueError, "already exists"):
            release.prepare_draft(self.directory, "v1.2.3", "1.2.3", "abc")
        self.assertEqual(api.call_count, 3)

    def stage(self, tag, corrupt=False, moved=False, wrong_target=False):
        nightly = tag.startswith("nightly-")
        assets = []
        writes = []
        url = "https://github.com/example/DecDSSS/releases/42"

        def api(endpoint, method="GET", **data):
            if method != "GET":
                writes.append((endpoint, method, data))
            if endpoint.startswith("releases?"):
                return []
            if endpoint == "git/matching-refs/tags/" + tag:
                return [{"ref": "refs/tags/" + tag}] if moved and assets else []
            if endpoint == "releases":
                self.assertTrue(data["draft"])
                self.assertEqual(data["prerelease"], nightly)
                self.assertEqual(data["tag_name"], tag)
                self.assertEqual(data["target_commitish"], "abc")
                return {"id": 42, **data}
            if endpoint == "commits/refs/tags/" + tag:
                return {"sha": "def" if moved and assets else "abc"}
            return dict(id=42, html_url=url, draft=True, tag_name=tag, assets=assets,
                        target_commitish="main" if wrong_target else "abc")

        def upload(endpoint, path):
            self.assertEqual(endpoint, "releases/42")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assets.append(dict(name=path.name, state="uploaded",
                               digest="bad" if corrupt else "sha256:" + digest))

        action = release.publish_nightly if nightly else release.prepare_draft
        event = "schedule" if nightly else "workflow_dispatch"
        with patch("release.api", api), patch("release.upload", upload), patch.dict(
                os.environ, REQUESTED_VERSION=tag, GITHUB_EVENT_NAME=event):
            if corrupt or moved or wrong_target:
                with self.assertRaises(ValueError):
                    action(self.directory, tag, "1.2.3", "abc")
                self.assertFalse(self.summary.exists())
            else:
                with patch("builtins.print"):
                    action(self.directory, tag, "1.2.3", "abc")
                self.assertEqual(len(assets), 8)
                if nightly:
                    self.assertEqual(writes[1:], [
                        ("git/refs", "POST", {"ref": "refs/tags/" + tag, "sha": "abc"}),
                        ("releases/42", "PATCH", {"draft": False})])
                    return
                summary = self.summary.read_text()
                self.assertIn(url, summary)
                self.assertIn(hashlib.sha256(b"lambda").hexdigest(), summary)
            self.assertEqual([(e, m) for e, m, _ in writes], [("releases", "POST")])

    def test_release_stays_draft(self):
        self.stage("v1.2.3")

    def test_fork_stays_draft(self):
        self.stage("v1.2.3-fork.1")

    def test_prerelease(self):
        self.stage("nightly-20260101-abc-101")

    def test_bad_digest(self):
        self.stage("v1.2.3", corrupt=True)

    def test_draft_commit_changed(self):
        self.stage("v1.2.3", wrong_target=True)

    def test_moved_tag(self):
        self.stage("v1.2.3", moved=True)


@patch("release.api", return_value={"draft": True, "assets": []})
@patch("release.upload")
@patch("release.time.sleep")
class Transfers(unittest.TestCase):
    def test_dns_then_success(self, sleep, upload, api):
        upload.side_effect = [socket.gaierror("ENOTFOUND"), None]
        release.upload_with_retries("draft", Path("cli"), "abc")
        sleep.assert_called_once_with(15)
        self.assertEqual(upload.call_count, 2)

    def test_lost_response(self, sleep, upload, api):
        upload.side_effect = TimeoutError()
        api.return_value = dict(draft=True, assets=[
            dict(name="cli", state="uploaded", digest="sha256:abc")])
        release.upload_with_retries("draft", Path("cli"), "abc")
        upload.assert_called_once()

    def test_conflicting_asset(self, sleep, upload, api):
        upload.side_effect = ConnectionError()
        api.return_value = dict(draft=True, assets=[
            dict(name="cli", state="uploaded", digest="sha256:bad")])
        with self.assertRaises(ValueError):
            release.upload_with_retries("draft", Path("cli"), "abc")
        upload.assert_called_once()

    def test_exhaustion(self, sleep, upload, api):
        upload.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            release.upload_with_retries("draft", Path("cli"), "abc")
        self.assertEqual(upload.call_count, 4)
        self.assertEqual(sleep.call_args_list, [call(15), call(30), call(60)])

    def test_permanent_failure(self, sleep, upload, api):
        upload.side_effect = RuntimeError("HTTP 403")
        with self.assertRaises(RuntimeError):
            release.upload_with_retries("draft", Path("cli"), "abc")
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
