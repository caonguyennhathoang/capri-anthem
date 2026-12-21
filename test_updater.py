from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from update_extractor import update


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.old = self.root / "versions/old"
        (self.old / "bin").mkdir(parents=True)
        (self.old / "bin/python").touch()
        (self.root / "current").symlink_to(self.old)
        self.latest = {"yt-dlp": "2026.12.12", "yt-dlp-ejs": "0.9.0"}
        self.before = {"yt-dlp": "2026.10.26", "yt-dlp-ejs": "0.8.0"}

    def test_current_version_does_not_reinstall_or_validate(self):
        with patch("update_extractor.latest_versions", return_value=self.latest), \
                patch("update_extractor.installed_versions", return_value=self.latest), \
                patch("update_extractor.build_release") as build, \
                patch("update_extractor.validate_release") as validate:
            self.assertFalse(update(self.root))
        build.assert_not_called()
        validate.assert_not_called()
        self.assertEqual((self.root / "current").resolve(), self.old)

    def test_success_promotes_validated_release_and_keeps_previous(self):
        with patch("update_extractor.latest_versions", return_value=self.latest), \
                patch("update_extractor.installed_versions", side_effect=[self.before, self.latest]), \
                patch("update_extractor.build_release"), \
                patch("update_extractor.validate_release") as validate:
            self.assertTrue(update(self.root))
        self.assertNotEqual((self.root / "current").resolve(), self.old)
        self.assertEqual((self.root / "previous").resolve(), self.old)
        self.assertEqual(validate.call_args.args[0], (self.root / "current").resolve())
        self.assertTrue(self.old.is_dir())

    def test_failed_audio_check_keeps_current_and_removes_candidate(self):
        with patch("update_extractor.latest_versions", return_value=self.latest), \
                patch("update_extractor.installed_versions", side_effect=[self.before, self.latest]), \
                patch("update_extractor.build_release"), \
                patch("update_extractor.validate_release", side_effect=RuntimeError("audio unavailable")):
            with self.assertRaises(RuntimeError):
                update(self.root)
        self.assertEqual((self.root / "current").resolve(), self.old)
        self.assertEqual(list((self.root / "versions").iterdir()), [self.old])

    def test_failed_install_keeps_current(self):
        with patch("update_extractor.latest_versions", return_value=self.latest), \
                patch("update_extractor.installed_versions", return_value=self.before), \
                patch("update_extractor.build_release", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                update(self.root)
        self.assertEqual((self.root / "current").resolve(), self.old)
        self.assertEqual(list((self.root / "versions").iterdir()), [self.old])
