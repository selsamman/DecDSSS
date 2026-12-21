"""Offline publication tests. No tokens, tags or network calls required."""
import hashlib
import os
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import call, patch

import release


@patch.dict(os.environ, GITHUB_REPOSITORY="example/DecDSSS", GITHUB_RUN_ID="101")
class Releases(unittest.TestCase):
    def test_tag(self):
        self.assertEqual(release.plan("push", "refs/tags/v1.2.3", "1.2.3", "abc"), "v1.2.3")
        with self.assertRaises(ValueError):
            release.plan("push", "refs/tags/v1.2.4", "1.2.3", "abc")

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
        self.directory = Path(work.name)
        for target in release.TARGETS:
            ext = "zip" if target.startswith("windows") else "tar.gz"
            (self.directory / f"DecDSSS-v1.2.3-{target}-abc.{ext}").write_bytes(b"fixture")
        self.lambda_archive = self.directory / "DecDSSS-v1.2.3-linux-x86_64-lambda.tar.gz"
        self.lambda_archive.write_bytes(b"lambda")

    @patch("release.api")
    def test_missing_lambda(self, api):
        self.lambda_archive.unlink()
        with self.assertRaises(ValueError):
            release.publish(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    @patch("release.api")
    def test_missing_platform(self, api):
        next(self.directory.glob("*.zip")).unlink()
        with self.assertRaises(ValueError):
            release.publish(self.directory, "v1.2.3", "1.2.3", "abc")
        api.assert_not_called()

    def stage(self, tag, corrupt=False, moved=False):
        assets = []
        calls = []

        def api(endpoint, method="GET", **data):
            calls.append(method)
            if endpoint == "releases":
                return {"id": 42}
            if endpoint.startswith("commits/"):
                return {"sha": "def" if moved else "abc"}
            return dict(draft=True, tag_name=tag, assets=assets)

        def upload(endpoint, path):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assets.append(dict(name=path.name, state="uploaded",
                               digest="bad" if corrupt else "sha256:" + digest))

        with patch("release.api", api), patch("release.upload", upload):
            if corrupt or moved:
                with self.assertRaises(ValueError):
                    release.publish(self.directory, tag, "1.2.3", "abc")
                self.assertNotIn("PATCH", calls)
            else:
                release.publish(self.directory, tag, "1.2.3", "abc")
                self.assertEqual(len(assets), 8)
                self.assertEqual(calls[-1], "PATCH")

    def test_release(self):
        self.stage("v1.2.3")

    def test_prerelease(self):
        self.stage("nightly-1")

    def test_bad_digest(self):
        self.stage("v1.2.3", corrupt=True)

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
