import unittest
from unittest.mock import patch

from core.tts.settings import (
    TTSProviderDescriptor,
    TTSSettingDescriptor,
    TTSSettingOption,
)
from core.tts.silero_settings import get_silero_tts_descriptor
from application.factories.tts_factory import TTSFactory


class TTSSettingsDescriptorTests(unittest.TestCase):

    def test_silero_descriptor_contains_expected_settings(self):

        with patch(
            "core.tts.silero_settings._cuda_available",
            return_value=False,
        ):
            descriptor = get_silero_tts_descriptor()

        self.assertEqual(descriptor.provider_id, "silero")

        settings = {
            setting.key: setting
            for setting in descriptor.settings
        }

        self.assertEqual(
            set(settings),
            {
                "device",
                "speaker",
                "sample_rate",
                "speech_rate",
            },
        )

        self.assertEqual(
            settings["speaker"].control,
            "choice",
        )

        self.assertEqual(
            settings["device"].control,
            "choice",
        )

        self.assertTrue(
            settings["sample_rate"].advanced
        )

    def test_silero_descriptor_contains_supported_voices(self):

        descriptor = get_silero_tts_descriptor()

        speaker = next(
            setting
            for setting in descriptor.settings
            if setting.key == "speaker"
        )

        values = {
            option.value
            for option in speaker.options
        }

        self.assertEqual(
            values,
            {
                "aidar",
                "baya",
                "kseniya",
                "xenia",
                "eugene",
                "random",
            },
        )

    def test_silero_descriptor_contains_speech_rate_options(self):

        descriptor = get_silero_tts_descriptor()

        setting = next(
            item
            for item in descriptor.settings
            if item.key == "speech_rate"
        )

        self.assertEqual(
            setting.control,
            "choice",
        )

        values = tuple(
            option.value
            for option in setting.options
        )

        self.assertEqual(
            values,
            (
                "x-slow",
                "slow",
                "medium",
                "fast",
                "x-fast",
            ),
        )

    def test_cuda_option_is_available_when_supported(self):

        with patch(
            "core.tts.silero_settings._cuda_available",
            return_value=True,
        ):
            descriptor = get_silero_tts_descriptor()

        device = next(
            setting
            for setting in descriptor.settings
            if setting.key == "device"
        )

        cuda = next(
            option
            for option in device.options
            if option.value == "cuda"
        )

        self.assertTrue(cuda.enabled)

    def test_cuda_option_is_disabled_when_unavailable(self):

        with patch(
            "core.tts.silero_settings._cuda_available",
            return_value=False,
        ):
            descriptor = get_silero_tts_descriptor()

        device = next(
            setting
            for setting in descriptor.settings
            if setting.key == "device"
        )

        cuda = next(
            option
            for option in device.options
            if option.value == "cuda"
        )

        self.assertFalse(cuda.enabled)

    def test_choice_requires_options(self):

        with self.assertRaises(ValueError):
            TTSSettingDescriptor(
                key="voice",
                label="Голос",
                control="choice",
            )

    def test_choice_rejects_duplicate_values(self):

        with self.assertRaises(ValueError):
            TTSSettingDescriptor(
                key="voice",
                label="Голос",
                control="choice",
                options=(
                    TTSSettingOption("xenia", "Ксения"),
                    TTSSettingOption("xenia", "Другой вариант"),
                ),
            )

    def test_provider_rejects_duplicate_setting_keys(self):

        setting = TTSSettingDescriptor(
            key="voice",
            label="Голос",
            control="choice",
            options=(
                TTSSettingOption("xenia", "Ксения"),
            ),
        )

        with self.assertRaises(ValueError):
            TTSProviderDescriptor(
                provider_id="test",
                display_name="Test",
                description="Test provider",
                settings=(setting, setting),
            )

    def test_factory_returns_provider_descriptors(self):

        factory = TTSFactory()

        descriptors = factory.get_provider_descriptors()

        self.assertEqual(len(descriptors), 1)
        self.assertEqual(descriptors[0].provider_id, "silero")

    def test_factory_supports_static_descriptor_registration(self):

        factory = TTSFactory()

        descriptor = TTSProviderDescriptor(
            provider_id="fake",
            display_name="Fake TTS",
            description="Test",
            settings=(),
        )

        factory.register_provider(
            name="fake",
            factory=lambda config: None,
            descriptor=descriptor,
        )

        descriptors = factory.get_provider_descriptors()

        ids = {
            item.provider_id
            for item in descriptors
        }

        self.assertIn("fake", ids)

    def test_factory_supports_descriptor_factory(self):

        factory = TTSFactory()

        factory.register_provider(
            name="fake",
            factory=lambda config: None,
            descriptor=lambda: TTSProviderDescriptor(
                provider_id="fake",
                display_name="Fake TTS",
                description="Test",
                settings=(),
            ),
        )

        descriptors = factory.get_provider_descriptors()

        self.assertIn(
            "fake",
            {item.provider_id for item in descriptors},
        )


if __name__ == "__main__":
    unittest.main()