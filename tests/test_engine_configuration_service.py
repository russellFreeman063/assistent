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

    # --------------------------------------------------
    # TTS
    # --------------------------------------------------

    def test_get_tts_configuration(self):

        config = self.service.get_tts_configuration()

        self.assertEqual(config["provider"], "silero")
        self.assertTrue(config["enabled"])

        settings = config["providers"]["silero"]

        self.assertEqual(settings["model"], "silero_tts")
        self.assertEqual(settings["model_version"], "v4_ru")
        self.assertEqual(settings["language"], "ru")
        self.assertEqual(settings["speaker"], "xenia")
        self.assertEqual(settings["speech_rate"], "medium")
        self.assertEqual(settings["sample_rate"], 48000)
        self.assertEqual(settings["device"], "cpu")

    def test_update_tts_configuration(self):

        updated = self.service.update_tts_configuration(
            provider="silero",
            provider_settings={
                "speaker": "aidar",
                "speech_rate": "slow",
                "sample_rate": 24000,
            },
        )

        settings = updated["providers"]["silero"]

        self.assertEqual(settings["speaker"], "aidar")
        self.assertEqual(settings["speech_rate"], "slow")
        self.assertEqual(settings["sample_rate"], 24000)

        # Остальные настройки сохраняются.
        self.assertEqual(settings["language"], "ru")
        self.assertEqual(settings["model_version"], "v4_ru")
        self.assertEqual(settings["device"], "cpu")

    def test_update_preserves_other_provider_settings(self):

        self.store.update({
            "tts": {
                "providers": {
                    "test_provider": {
                        "model": "test-model",
                        "quality": 5,
                    },
                },
            },
        })

        self.service.update_tts_configuration(
            provider="silero",
            provider_settings={
                "speaker": "aidar",
            },
        )

        config = self.service.get_tts_configuration()

        self.assertEqual(
            config["providers"]["test_provider"]["model"],
            "test-model",
        )

        self.assertEqual(
            config["providers"]["test_provider"]["quality"],
            5,
        )

    def test_accepts_configured_provider_without_silero_specific_rules(self):

        self.store.update({
            "tts": {
                "providers": {
                    "test_provider": {
                        "model": "test-model",
                        "quality": 5,
                        "enabled_option": True,
                    },
                },
            },
        })

        updated = self.service.update_tts_configuration(
            provider="test_provider",
            provider_settings={
                "model": "another-model",
                "quality": 7,
                "enabled_option": False,
            },
        )

        settings = updated["providers"]["test_provider"]

        self.assertEqual(settings["model"], "another-model")
        self.assertEqual(settings["quality"], 7)
        self.assertFalse(settings["enabled_option"])

        self.assertEqual(updated["provider"], "test_provider")

    def test_update_persists_tts_configuration(self):

        self.service.update_tts_configuration(
            provider="silero",
            provider_settings={
                "speaker": "aidar",
                "sample_rate": 24000,
            },
        )

        restored_store = JsonEngineConfigStore(
            file_path=self.store.file_path,
        )

        restored_service = EngineConfigurationService(
            config_store=restored_store,
        )

        settings = (
            restored_service.get_tts_configuration()
            ["providers"]["silero"]
        )

        self.assertEqual(settings["speaker"], "aidar")
        self.assertEqual(settings["sample_rate"], 24000)

    def test_update_tts_enabled(self):

        updated = self.service.update_tts_configuration(
            provider="silero",
            provider_settings={},
            enabled=False,
        )

        self.assertFalse(updated["enabled"])

    def test_rejects_unknown_tts_provider(self):

        with self.assertRaises(ValueError):
            self.service.update_tts_configuration(
                provider="unknown",
                provider_settings={},
            )

    def test_rejects_unknown_tts_parameter(self):

        with self.assertRaises(ValueError):
            self.service.update_tts_configuration(
                provider="silero",
                provider_settings={
                    "unknown_option": True,
                },
            )

    def test_rejects_invalid_tts_enabled(self):

        with self.assertRaises(TypeError):
            self.service.update_tts_configuration(
                provider="silero",
                provider_settings={},
                enabled=1,
            )

    def test_rejects_invalid_tts_sample_rate(self):

        for value in (0, -1, 24000.5, True):

            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.update_tts_configuration(
                        provider="silero",
                        provider_settings={
                            "sample_rate": value,
                        },
                    )

    def test_rejects_invalid_tts_parameter_type(self):

        with self.assertRaises(ValueError):
            self.service.update_tts_configuration(
                provider="silero",
                provider_settings={
                    "speaker": 123,
                },
            )

    def test_get_default_tts_configuration(self):

        defaults = self.service.get_default_tts_configuration()

        self.assertEqual(defaults["provider"], "silero")
        self.assertTrue(defaults["enabled"])

        self.assertIn("silero", defaults["providers"])
        self.assertEqual(
            defaults["providers"]["silero"]["model_version"],
            "v4_ru",
        )

        # Проверяем, что вызывающий код не меняет defaults.
        defaults["providers"]["silero"]["speaker"] = "changed"

        fresh_defaults = self.service.get_default_tts_configuration()

        self.assertEqual(
            fresh_defaults["providers"]["silero"]["speaker"],
            "xenia",
        )


if __name__ == "__main__":
    unittest.main()