
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from infrastructure.storage.json_settings_store import (
    JsonSettingsStore,
)


class JsonSettingsStoreTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "settings.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_creates_file_with_defaults(self):

        defaults = {
            "hotkey": "Ctrl+Space",
            "thinking_enabled": True,
        }

        store = JsonSettingsStore(
            self.file_path,
            defaults,
        )

        self.assertEqual(store.settings, defaults)
        self.assertTrue(self.file_path.exists())

        with open(self.file_path, encoding="utf-8") as file:
            saved = json.load(file)

        self.assertEqual(saved, defaults)

    def test_loads_existing_values_and_keeps_legacy_keys(self):

        legacy_data = {
            "hotkey": "Alt+X",
            "theme": "light",
            "font_size": 16,
        }

        with open(self.file_path, "w", encoding="utf-8") as file:
            json.dump(legacy_data, file)

        store = JsonSettingsStore(
            self.file_path,
            {
                "hotkey": "Ctrl+Space",
                "thinking_enabled": True,
            },
        )

        self.assertEqual(store.get("hotkey"), "Alt+X")
        self.assertEqual(store.get("thinking_enabled"), True)
        self.assertEqual(store.get("theme"), "light")
        self.assertEqual(store.get("font_size"), 16)

    def test_update_persists_values(self):

        store = JsonSettingsStore(
            self.file_path,
            {"enabled": True},
        )

        store.update({"enabled": False})

        restored = JsonSettingsStore(
            self.file_path,
            {"enabled": True},
        )

        self.assertFalse(restored.get("enabled"))

    def test_update_restores_values_after_save_error(self):

        store = JsonSettingsStore(
            self.file_path,
            {"enabled": True},
        )

        with patch.object(
            store,
            "save",
            side_effect=OSError("Тестовая ошибка"),
        ):
            with self.assertRaises(OSError):
                store.update({"enabled": False})

        self.assertTrue(store.get("enabled"))

    def test_invalid_json_raises_runtime_error(self):

        self.file_path.write_text(
            "{invalid json",
            encoding="utf-8",
        )

        with self.assertRaises(RuntimeError):
            JsonSettingsStore(
                self.file_path,
                {"enabled": True},
            )

    def test_non_dictionary_json_raises_runtime_error(self):

        self.file_path.write_text(
            "[]",
            encoding="utf-8",
        )

        with self.assertRaises(RuntimeError):
            JsonSettingsStore(
                self.file_path,
                {"enabled": True},
            )

    def test_remove_persists_removed_keys(self):

        defaults = {
            "hotkey": "Ctrl+Space",
        }

        store = JsonSettingsStore(
            self.file_path,
            defaults,
        )

        # Имитируем старую настройку, которая не входит в defaults.
        store.update({
            "theme": "dark",
        })

        removed = store.remove(["theme"])

        self.assertEqual(removed, {"theme": "dark"})
        self.assertIsNone(store.get("theme"))

        restored = JsonSettingsStore(
            self.file_path,
            defaults,
        )

        self.assertIsNone(restored.get("theme"))
        self.assertEqual(restored.get("hotkey"), "Ctrl+Space")


    def test_remove_restores_values_after_save_error(self):

        store = JsonSettingsStore(
            self.file_path,
            {"theme": "dark"},
        )

        with patch.object(
            store,
            "save",
            side_effect=OSError("Тестовая ошибка"),
        ):
            with self.assertRaises(OSError):
                store.remove(["theme"])

        self.assertEqual(store.get("theme"), "dark")


if __name__ == "__main__":
    unittest.main()
