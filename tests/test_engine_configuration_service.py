import tempfile
import unittest

from pathlib import Path

from application.services.engine_configuration_service import (
    EngineConfigurationService,
)
from infrastructure.storage.json_engine_config_store import (
    JsonEngineConfigStore,
)


class EngineConfigurationServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

        config_path = Path(self.temp_dir.name) / "engines.json"

        self.store = JsonEngineConfigStore(
            file_path=config_path,
        )

        self.service = EngineConfigurationService(
            config_store=self.store,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_asr_configuration(self):

        config = self.service.get_asr_configuration()

        self.assertEqual(
            config["provider"],
            "faster_whisper",
        )

        settings = config["providers"]["faster_whisper"]

        self.assertEqual(settings["model_size"], "small")
        self.assertEqual(settings["device"], "cuda")
        self.assertEqual(settings["compute_type"], "int8")
        self.assertEqual(settings["language"], "ru")
        self.assertEqual(settings["beam_size"], 5)

    def test_update_asr_configuration(self):

        updated = self.service.update_asr_configuration(
            provider="faster_whisper",
            provider_settings={
                "model_size": "medium",
                "device": "auto",
                "compute_type": "auto",
                "language": None,
                "beam_size": 3,
            },
        )

        settings = updated["providers"]["faster_whisper"]

        self.assertEqual(settings["model_size"], "medium")
        self.assertEqual(settings["device"], "auto")
        self.assertEqual(settings["compute_type"], "auto")
        self.assertIsNone(settings["language"])
        self.assertEqual(settings["beam_size"], 3)

        # Неизменённые параметры сохраняются.
        self.assertTrue(settings["local_files_only"])

    def test_update_preserves_unmodified_asr_settings(self):

        self.service.update_asr_configuration(
            provider="faster_whisper",
            provider_settings={
                "model_size": "base",
            },
        )

        settings = (
            self.service.get_asr_configuration()
            ["providers"]["faster_whisper"]
        )

        self.assertEqual(settings["model_size"], "base")
        self.assertEqual(settings["device"], "cuda")
        self.assertEqual(settings["compute_type"], "int8")
        self.assertEqual(settings["language"], "ru")
        self.assertEqual(settings["beam_size"], 5)

    def test_update_persists_asr_configuration(self):

        self.service.update_asr_configuration(
            provider="faster_whisper",
            provider_settings={
                "model_size": "medium",
                "beam_size": 4,
            },
        )

        restored_store = JsonEngineConfigStore(
            file_path=self.store.file_path,
        )

        restored_service = EngineConfigurationService(
            config_store=restored_store,
        )

        settings = (
            restored_service.get_asr_configuration()
            ["providers"]["faster_whisper"]
        )

        self.assertEqual(settings["model_size"], "medium")
        self.assertEqual(settings["beam_size"], 4)

    def test_auto_language_is_normalized_to_none(self):

        self.service.update_asr_configuration(
            provider="faster_whisper",
            provider_settings={
                "language": "auto",
            },
        )

        settings = (
            self.service.get_asr_configuration()
            ["providers"]["faster_whisper"]
        )

        self.assertIsNone(settings["language"])

    def test_rejects_unsupported_device(self):

        with self.assertRaises(ValueError):
            self.service.update_asr_configuration(
                provider="faster_whisper",
                provider_settings={
                    "device": "tpu",
                },
            )

    def test_rejects_unsupported_compute_type(self):

        with self.assertRaises(ValueError):
            self.service.update_asr_configuration(
                provider="faster_whisper",
                provider_settings={
                    "compute_type": "int4",
                },
            )

    def test_rejects_invalid_beam_size(self):

        for value in (0, 21, 1.5, True):

            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.update_asr_configuration(
                        provider="faster_whisper",
                        provider_settings={
                            "beam_size": value,
                        },
                    )

    def test_rejects_unknown_asr_parameter(self):

        with self.assertRaises(ValueError):
            self.service.update_asr_configuration(
                provider="faster_whisper",
                provider_settings={
                    "unknown_option": True,
                },
            )

    def test_get_default_asr_configurations(self):

        defaults = self.service.get_default_asr_configurations()

        self.assertIn("faster_whisper", defaults)
        self.assertEqual(
            defaults["faster_whisper"]["model_size"],
            "small",
        )


if __name__ == "__main__":
    unittest.main()