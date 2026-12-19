import unittest
from unittest.mock import patch

import numpy as np

from core.tts.base import TTSBase, TTSAudio
from core.tts.engine import TTSEngine
from core.tts.silero import SileroTTS


class FakeTensor:

    def cpu(self):
        return self

    def numpy(self):
        return np.array([0.1, 0.2, 0.3], dtype=np.float32)


class FakeSileroModel:

    def __init__(self):
        self.arguments = None

    def apply_tts(self, **kwargs):
        self.arguments = kwargs
        return FakeTensor()


class FakeSynthesizer(TTSBase):

    def __init__(self):
        self.loaded = False

    def load_model(self):
        self.loaded = True

    def synthesize(self, text: str) -> TTSAudio:
        return TTSAudio(
            audio=np.array([0.1, 0.2], dtype=np.float32),
            sample_rate=22050,
        )

    def unload_model(self):
        self.loaded = False


class TTSAudioTests(unittest.TestCase):

    def test_accepts_valid_audio(self):
        samples = np.array([0.1, 0.2], dtype=np.float32)

        result = TTSAudio(
            audio=samples,
            sample_rate=22050,
        )

        self.assertIs(result.audio, samples)
        self.assertEqual(result.sample_rate, 22050)

    def test_rejects_non_numpy_audio(self):
        with self.assertRaises(TypeError):
            TTSAudio(
                audio=[0.1, 0.2],
                sample_rate=22050,
            )

    def test_rejects_invalid_sample_rate(self):
        for sample_rate in (0, -1, 22050.5, True):
            with self.subTest(sample_rate=sample_rate):
                with self.assertRaises(ValueError):
                    TTSAudio(
                        audio=np.array([0.1], dtype=np.float32),
                        sample_rate=sample_rate,
                    )


class SileroTTSTests(unittest.TestCase):

    def test_supports_non_default_sample_rate(self):
        synthesizer = SileroTTS(sample_rate=24000)
        model = FakeSileroModel()
        synthesizer.model = model

        result = synthesizer.synthesize("Тест")

        self.assertEqual(result.sample_rate, 24000)
        self.assertEqual(
            model.arguments["sample_rate"],
            24000,
        )

        self.assertIsInstance(result, TTSAudio)

    def test_synthesize_uses_ssml_speech_rate(self):

        synthesizer = SileroTTS(
            speech_rate="slow",
        )

        model = FakeSileroModel()
        synthesizer.model = model

        result = synthesizer.synthesize(
            "Проверка <тега> & текста"
        )

        self.assertEqual(
            model.arguments["ssml_text"],
            (
                "<speak>"
                '<prosody rate="slow">'
                "Проверка &lt;тега&gt; &amp; текста"
                "</prosody>"
                "</speak>"
            ),
        )

        self.assertEqual(
            model.arguments["speaker"],
            "xenia",
        )

        self.assertIsInstance(result, TTSAudio)

    def test_default_speech_rate_is_medium(self):

        synthesizer = SileroTTS()

        self.assertEqual(
            synthesizer.speech_rate,
            "medium",
        )

    def test_rejects_unsupported_speech_rate(self):

        for value in ("turbo", "", None):

            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    SileroTTS(
                        speech_rate=value,
                    )

    def test_exposes_conservative_input_limit(self):

        synthesizer = SileroTTS()

        self.assertEqual(
            synthesizer.max_input_chars,
            768,
        )

class TTSEngineTests(unittest.TestCase):

    def setUp(self):
        self.synthesizer = FakeSynthesizer()
        self.engine = TTSEngine(self.synthesizer)

        self.engine.load_model()

    def tearDown(self):
        if self.engine.model_loaded:
            self.engine.unload_model()

    @patch("core.tts.engine.sd.wait")
    @patch("core.tts.engine.sd.play")
    def test_speak_uses_synthesized_sample_rate(
        self,
        play_mock,
        wait_mock,
    ):
        self.engine.speak("Тест")

        play_mock.assert_called_once()

        self.assertEqual(
            play_mock.call_args.kwargs["samplerate"],
            22050,
        )

        wait_mock.assert_called_once()

    @patch("core.tts.engine.sd.wait")
    @patch("core.tts.engine.sd.play")
    def test_stream_uses_synthesized_sample_rate(
        self,
        play_mock,
        wait_mock,
    ):
        self.engine.start_stream()
        self.engine.add_text("Тест")
        self.engine.finish_stream()

        play_mock.assert_called_once()

        self.assertEqual(
            play_mock.call_args.kwargs["samplerate"],
            22050,
        )

        wait_mock.assert_called_once()

    def test_rejects_invalid_synthesizer_result(self):

        class InvalidSynthesizer(FakeSynthesizer):

            def synthesize(self, text):
                return np.array([0.1, 0.2])

        engine = TTSEngine(InvalidSynthesizer())
        engine.model_loaded = True

        with self.assertRaises(TypeError):
            engine.synthesize("Тест")

    def test_exposes_synthesizer_input_limit(self):

        class LimitedSynthesizer(FakeSynthesizer):

            @property
            def max_input_chars(self):
                return 128

        engine = TTSEngine(LimitedSynthesizer())

        self.assertEqual(
            engine.max_input_chars,
            128,
        )

    def test_default_input_limit_is_unrestricted(self):

        self.assertIsNone(
            self.engine.max_input_chars
        )


if __name__ == "__main__":
    unittest.main()