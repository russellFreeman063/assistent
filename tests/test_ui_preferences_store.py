
import json
import tempfile
import unittest

from pathlib import Path

from infrastructure.storage.json_settings_store import (
    JsonSettingsStore,
)
from ui.preferences.preferences_store import UIPreferencesStore


class UIPreferencesStoreTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.legacy_path = self.root / "settings.json"
        self.preferences_path = self.root / "ui_preferences.json"

        self.legacy_store = JsonSettingsStore(
            self.legacy_path,
            {
                "hotkey": "Ctrl+Shift+Space",
                "thinking_enabled": True,
            },
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_migrates_legacy_ui_preferences(self):

        self.legacy_store.update({
            "theme": "light",
            "font_size": 18,
            "sidebar_collapsed": True,
        })

        preferences = UIPreferencesStore(
            legacy_store=self.legacy_store,
            file_path=self.preferences_path,
        )

        self.assertEqual(preferences.get("theme"), "light")
        self.assertEqual(preferences.get("font_size"), 18)
        self.assertTrue(preferences.get("sidebar_collapsed"))

        self.assertIsNone(self.legacy_store.get("theme"))
        self.assertIsNone(self.legacy_store.get("font_size"))
        self.assertIsNone(
            self.legacy_store.get("sidebar_collapsed")
        )

        self.assertEqual(
            self.legacy_store.get("hotkey"),
            "Ctrl+Shift+Space",
        )

    def test_existing_preferences_take_priority(self):

        self.legacy_store.update({
            "theme": "light",
            "font_size": 18,
        })

        self.preferences_path.write_text(
            json.dumps({
                "theme": "dark",
                "font_size": 15,
                "sidebar_collapsed": False,
            }),
            encoding="utf-8",
        )

        preferences = UIPreferencesStore(
            legacy_store=self.legacy_store,
            file_path=self.preferences_path,
        )

        self.assertEqual(preferences.get("theme"), "dark")
        self.assertEqual(preferences.get("font_size"), 15)

        self.assertIsNone(self.legacy_store.get("theme"))

    def test_defaults_are_used_without_legacy_values(self):

        preferences = UIPreferencesStore(
            legacy_store=self.legacy_store,
            file_path=self.preferences_path,
        )

        self.assertEqual(preferences.get("theme"), "dark")
        self.assertEqual(preferences.get("font_size"), 14)
        self.assertFalse(
            preferences.get("sidebar_collapsed")
        )

    def test_preferences_survive_reloading(self):

        preferences = UIPreferencesStore(
            legacy_store=self.legacy_store,
            file_path=self.preferences_path,
        )

        preferences.update_preferences({
            "theme": "light",
            "font_size": 17,
        })

        restored = UIPreferencesStore(
            legacy_store=self.legacy_store,
            file_path=self.preferences_path,
        )

        self.assertEqual(restored.get("theme"), "light")
        self.assertEqual(restored.get("font_size"), 17)


if __name__ == "__main__":
    unittest.main()
