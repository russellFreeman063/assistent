import unittest
from unittest.mock import patch

from application.factories.tts_factory import TTSFactory
from core.tts.base import TTSBase


class FakeTTS(TTSBase):

    def load_model(self):
        pass

    def synthesize(self, text):
        pass

    def unload_model(self):
        pass


class TTSFactoryTests(unittest.TestCase):

    def setUp(self):
        self.factory = TTSFactory()

    @staticmethod
    def make_config(
        provider="silero",
        provider_config=None,
        enabled=True,
    ):
        return {
            "enabled": enabled,
            "provider": provider,
            "providers": {
                provider: provider_config or {},
            },
        }

    def test_silero_is_registered_by_default(self):

        self.assertIn(
            "silero",
            self.factory.registered_providers,
        )

    def test_register_provider(self):

        self.factory.register_provider(
            "fake",
            lambda config: FakeTTS(),
        )

        self.assertIn(
            "fake",
            self.factory.registered_providers,
        )

    def test_create_registered_provider(self):

        synthesizer = FakeTTS()

        self.factory.register_provider(
            "fake",
            lambda config: synthesizer,
        )

        result = self.factory.create(
            self.make_config(provider="fake")
        )

        self.assertIs(result, synthesizer)

    def test_disabled_provider_returns_none(self):

        result = self.factory.create(
            {
                "enabled": False,
            }
        )

        self.assertIsNone(result)

    def test_register_provider_rejects_duplicate(self):

        self.factory.register_provider(
            "fake",
            lambda config: FakeTTS(),
        )

        with self.assertRaises(ValueError):
            self.factory.register_provider(
                "fake",
                lambda config: FakeTTS(),
            )

    def test_register_provider_can_replace_existing(self):

        first = FakeTTS()
        second = FakeTTS()

        self.factory.register_provider(
            "fake",
            lambda config: first,
        )

        self.factory.register_provider(
            "fake",
            lambda config: second,
            replace=True,
        )

        result = self.factory.create(
            self.make_config(provider="fake")
        )

        self.assertIs(result, second)

    def test_rejects_empty_provider_name(self):

        with self.assertRaises(ValueError):
            self.factory.register_provider(
                " ",
                lambda config: FakeTTS(),
            )

    def test_rejects_non_callable_factory(self):

        with self.assertRaises(TypeError):
            self.factory.register_provider(
                "fake",
                "not_callable",
            )

    def test_rejects_non_boolean_replace(self):

        with self.assertRaises(TypeError):
            self.factory.register_provider(
                "fake",
                lambda config: FakeTTS(),
                replace=1,
            )

    def test_rejects_invalid_engine_config(self):

        with self.assertRaises(TypeError):
            self.factory.create([])

    def test_rejects_missing_enabled(self):

        with self.assertRaises(ValueError):
            self.factory.create({})

    def test_rejects_invalid_enabled(self):

        with self.assertRaises(ValueError):
            self.factory.create({
                "enabled": None,
            })

    def test_rejects_missing_provider(self):

        with self.assertRaises(ValueError):
            self.factory.create({
                "enabled": True,
                "providers": {},
            })

    def test_rejects_invalid_providers_config(self):

        with self.assertRaises(ValueError):
            self.factory.create({
                "enabled": True,
                "provider": "silero",
                "providers": [],
            })

    def test_rejects_missing_provider_settings(self):

        with self.assertRaises(ValueError):
            self.factory.create({
                "enabled": True,
                "provider": "silero",
                "providers": {},
            })

    def test_rejects_unknown_provider(self):

        with self.assertRaises(ValueError):
            self.factory.create(
                self.make_config(provider="unknown")
            )

    def test_rejects_invalid_provider_result(self):

        self.factory.register_provider(
            "invalid",
            lambda config: object(),
        )

        with self.assertRaises(TypeError):
            self.factory.create(
                self.make_config(provider="invalid")
            )

    def test_provider_receives_copy_of_configuration(self):

        original_config = {
            "nested": {
                "value": 10,
            },
        }

        def create_provider(config):
            config["nested"]["value"] = 20
            return FakeTTS()

        self.factory.register_provider(
            "fake",
            create_provider,
        )

        self.factory.create({
            "enabled": True,
            "provider": "fake",
            "providers": {
                "fake": original_config,
            },
        })

        self.assertEqual(
            original_config["nested"]["value"],
            10,
        )

    @patch(
        "core.tts.silero.SileroTTS",
        autospec=True,
    )
    def test_creates_silero_provider(self, silero_mock):

        synthesizer = FakeTTS()
        silero_mock.return_value = synthesizer

        configuration = self.make_config(
            provider="silero",
            provider_config={
                "language": "ru",
                "speaker": "xenia",
                "sample_rate": 48000,
            },
        )

        result = self.factory.create(configuration)

        self.assertIs(result, synthesizer)

        silero_mock.assert_called_once_with(
            language="ru",
            speaker="xenia",
            sample_rate=48000,
        )


if __name__ == "__main__":
    unittest.main()