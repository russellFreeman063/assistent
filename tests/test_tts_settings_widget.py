import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QComboBox

from core.tts.silero_settings import get_silero_tts_descriptor
from ui.widgets.tts_settings_widget import TTSSettingsWidget


class TTSSettingsWidgetTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.app = QApplication.instance()

        if cls.app is None:
            cls.app = QApplication([])

    def setUp(self):

        with patch(
            "core.tts.silero_settings._cuda_available",
            return_value=False,
        ):
            descriptor = get_silero_tts_descriptor()

        self.configuration = {
            "enabled": True,
            "provider": "silero",
            "providers": {
                "silero": {
                    "repo_or_dir": "snakers4/silero-models",
                    "model": "silero_tts",
                    "model_version": "v4_ru",
                    "language": "ru",
                    "speaker": "xenia",
                    "speech_rate": "medium",
                    "sample_rate": 48000,
                    "device": "cpu",
                },
            },
        }

        self.defaults = {
            "enabled": True,
            "provider": "silero",
            "providers": {
                "silero": {
                    "speaker": "xenia",
                    "speech_rate": "medium",
                    "sample_rate": 48000,
                    "device": "cpu",
                },
            },
        }

        self.widget = TTSSettingsWidget(
            configuration=self.configuration,
            default_configuration=self.defaults,
            provider_descriptors=(descriptor,),
        )

    def tearDown(self):
        self.widget.close()
        self.widget.deleteLater()
        self.app.processEvents()

    def test_builds_registered_provider(self):

        self.assertEqual(
            self.widget._provider_combo.currentData(),
            "silero",
        )

    def test_only_declared_settings_are_displayed(self):

        editors = self.widget._editors["silero"]

        self.assertEqual(
            set(editors),
            {
                "device",
                "speaker",
                "speech_rate",
                "sample_rate",
            },
        )

        self.assertNotIn("repo_or_dir", editors)
        self.assertNotIn("model", editors)
        self.assertNotIn("model_version", editors)

    def test_choice_controls_use_saved_values(self):

        editors = self.widget._editors["silero"]

        self.assertIsInstance(
            editors["speaker"],
            QComboBox,
        )

        self.assertEqual(
            editors["speaker"].currentData(),
            "xenia",
        )

        self.assertEqual(
            editors["speech_rate"].currentData(),
            "medium",
        )

        self.assertEqual(
            editors["device"].currentData(),
            "cpu",
        )

    def test_returns_only_user_facing_settings(self):

        result = self.widget.get_configuration()

        self.assertEqual(result["provider"], "silero")

        self.assertEqual(
            set(result["provider_settings"]),
            {
                "device",
                "speaker",
                "speech_rate",
                "sample_rate",
            },
        )

        self.assertTrue(result["enabled"])

    def test_changes_are_returned(self):

        editors = self.widget._editors["silero"]

        editors["speaker"].setCurrentIndex(
            editors["speaker"].findData("aidar")
        )

        editors["speech_rate"].setCurrentIndex(
            editors["speech_rate"].findData("slow")
        )

        result = self.widget.get_configuration()

        self.assertEqual(
            result["provider_settings"]["speaker"],
            "aidar",
        )

        self.assertEqual(
            result["provider_settings"]["speech_rate"],
            "slow",
        )

    def test_reset_restores_provider_defaults(self):

        editors = self.widget._editors["silero"]

        editors["speaker"].setCurrentIndex(
            editors["speaker"].findData("aidar")
        )

        editors["speech_rate"].setCurrentIndex(
            editors["speech_rate"].findData("fast")
        )

        self.widget.reset_current_provider()

        self.assertEqual(
            editors["speaker"].currentData(),
            "xenia",
        )

        self.assertEqual(
            editors["speech_rate"].currentData(),
            "medium",
        )

    def test_unavailable_cuda_is_disabled(self):

        device = self.widget._editors["silero"]["device"]

        cuda_index = device.findData("cuda")

        self.assertGreaterEqual(cuda_index, 0)

        item = device.model().item(cuda_index)

        self.assertFalse(item.isEnabled())

    def test_enabled_state_is_returned(self):

        self.widget.enabled_checkbox.setChecked(False)

        result = self.widget.get_configuration()

        self.assertFalse(result["enabled"])


if __name__ == "__main__":
    unittest.main()