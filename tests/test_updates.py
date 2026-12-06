from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk

from pulseclick import __version__
from pulseclick.models import Settings
from pulseclick.updates import (
    ReleaseInfo, cached_release, fetch_latest_release, is_newer_version,
    release_from_payload, version_number,
)


RELEASE_URL = "https://github.com/GreeMight/PulseClick/releases/tag/v2.6.0"


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit=-1):
        return json.dumps(self.payload).encode("utf-8")


class UpdateClientTests(unittest.TestCase):
    def test_numeric_version_comparison(self):
        self.assertEqual(version_number("v2.5.0"), (2, 5, 0, 0))
        self.assertTrue(is_newer_version("v2.6.0", "2.5.0"))
        self.assertTrue(is_newer_version("2.5.1", "2.5.0"))
        self.assertFalse(is_newer_version("2.1.0", "2.5.0"))
        self.assertFalse(is_newer_version("broken", "2.5.0"))

    def test_release_payload_validation(self):
        release = release_from_payload({
            "tag_name": "v2.6.0", "html_url": RELEASE_URL,
            "draft": False, "prerelease": False,
        })
        self.assertEqual(release, ReleaseInfo("2.6.0", "v2.6.0", RELEASE_URL))
        for payload in (
            {"tag_name": "v0", "html_url": RELEASE_URL},
            {"tag_name": "latest", "html_url": RELEASE_URL},
            {"tag_name": "v2.6.0", "html_url": "https://example.com/malware.exe"},
            {"tag_name": "v2.6.0", "html_url": RELEASE_URL, "draft": True},
            {"tag_name": "v2.6.0", "html_url": RELEASE_URL, "prerelease": True},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                release_from_payload(payload)
        self.assertIsNone(cached_release("2.6.0", "v2.6.0", "http://unsafe"))

    def test_fetch_latest_release_uses_bounded_github_request(self):
        payload = {"tag_name": "v2.6.0", "html_url": RELEASE_URL}
        with patch("pulseclick.updates.urlopen", return_value=FakeResponse(payload)) as opened:
            release = fetch_latest_release(timeout=2)
        self.assertEqual(release.version, "2.6.0")
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/repos/GreeMight/PulseClick/releases/latest")
        self.assertEqual(opened.call_args.kwargs["timeout"], 2)

    def test_update_settings_round_trip(self):
        settings = Settings.from_dict({
            "update_notifications": False,
            "update_last_check": 123456,
            "update_latest_version": "2.6.0",
            "update_release_url": RELEASE_URL,
            "update_dismissed_version": "2.6.0",
        })
        restored = Settings.from_dict(settings.to_dict())
        self.assertFalse(restored.update_notifications)
        self.assertEqual(restored.update_last_check, 123456)
        self.assertEqual(restored.update_latest_version, "2.6.0")
        self.assertEqual(restored.update_release_url, RELEASE_URL)
        self.assertEqual(restored.update_dismissed_version, "2.6.0")


class UpdateUITests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        os.environ["PULSECLICK_PROFILE_PATH"] = str(Path(self.temp.name) / "profile.json")
        from pulseclick.ui import PulseClickApp
        self.app = PulseClickApp()
        self.app.update()

    def tearDown(self):
        time.sleep(0.08)
        self.app.update()
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def test_new_release_shows_banner_and_dismiss_is_persistent(self):
        release = ReleaseInfo("2.6.0", "v2.6.0", RELEASE_URL)
        self.app._update_request_finished(release)
        self.assertIsNotNone(self.app.update_banner)
        self.assertTrue(self.app.update_banner.winfo_exists())
        self.assertEqual(self.app.settings.update_latest_version, "2.6.0")
        with patch("pulseclick.update_ui.webbrowser.open") as opened:
            self.app._open_update_release()
        opened.assert_called_once_with(RELEASE_URL, new=2)
        self.app._dismiss_update()
        self.assertIsNone(self.app.update_banner)
        self.assertEqual(self.app.settings.update_dismissed_version, "2.6.0")
        self.app._update_request_finished(release)
        self.assertIsNone(self.app.update_banner)
        self.app._update_request_finished(release, manual=True)
        self.assertIsNotNone(self.app.update_banner)

    def test_current_release_hides_banner_and_manual_error_is_quietly_reported(self):
        self.app._update_request_finished(ReleaseInfo("2.6.0", "v2.6.0", RELEASE_URL))
        self.app._update_request_finished(
            ReleaseInfo(__version__, f"v{__version__}", f"https://github.com/GreeMight/PulseClick/releases/tag/v{__version__}"),
            manual=True,
        )
        self.assertIsNone(self.app.update_banner)
        self.assertIn(__version__, self.app.status_label.cget("text"))
        self.app._update_request_finished(None, manual=True, error="offline")
        self.assertIn(self.app.t("updates.error"), self.app.status_label.cget("text"))

    def test_automatic_check_is_throttled_and_disabled_for_isolated_profiles(self):
        self.assertFalse(self.app.check_for_updates(False))
        with patch("pulseclick.update_ui.fetch_latest_release") as fetch:
            self.assertFalse(self.app.check_for_updates(False))
            fetch.assert_not_called()

    def test_manual_check_runs_worker_and_returns_through_ui_queue(self):
        current = ReleaseInfo(
            __version__, f"v{__version__}",
            f"https://github.com/GreeMight/PulseClick/releases/tag/v{__version__}",
        )
        with patch("pulseclick.update_ui.fetch_latest_release", return_value=current) as fetch:
            self.assertTrue(self.app.check_for_updates(True))
            self.assertFalse(self.app.check_for_updates(True))
            deadline = time.monotonic() + 2
            while self.app._update_checking and time.monotonic() < deadline:
                self.app.update()
                time.sleep(0.01)
            self.app.update()
        fetch.assert_called_once_with()
        self.assertFalse(self.app._update_checking)
        self.assertGreater(self.app.settings.update_last_check, 0)


if __name__ == "__main__":
    unittest.main()
