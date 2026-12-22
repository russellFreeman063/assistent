import unittest

import numpy as np

from application.services.call_audio_service import CallAudioService
from application.services.engine_manager import EngineManager


class FakeEngine:

    def __init__(self):
        self.loaded = False
        self.unloaded = False

    def load_model(self):
        self.loaded = True

    def unload_model(self):
        self.unloaded = True
        self.loaded = False


class FakeSpeechEngine:

    def __init__(self):
        self.recognizer = None
        self.vad = None

        self.recognizer_loaded = False
        self.vad_loaded = False

        self.stream = None
        self.interruption = False
        self.silence_duration = None

        self.recognized_audio = None
        self.monitor_start_result = True

    def set_recognizer(self, recognizer, loaded=False):
        if self.stream is not None:
            raise RuntimeError("Audio stream is active")

        self.recognizer = recognizer
        self.recognizer_loaded = bool(
            recognizer is not None and loaded
        )

    def set_vad(self, vad, loaded=False):
        if self.stream is not None:
            raise RuntimeError("Audio stream is active")

        self.vad = vad
        self.vad_loaded = bool(
            vad is not None and loaded
        )

    def start_interruption_monitor(self):
        if not self.vad_loaded:
            return False

        if not self.monitor_start_result:
            return False

        self.stream = object()
        self.interruption = False
        self.silence_duration = None

        return True

    def stop_recording(self):
        self.stream = None
        self.interruption = False
        self.silence_duration = None

        return np.array([0.1, 0.2], dtype=np.float32)

    def cancel_recording(self):
        self.stream = None
        self.interruption = False
        self.silence_duration = None

    def has_interruption(self):
        return self.interruption

    def get_silence_duration(self):
        if not self.interruption:
            return None

        return self.silence_duration

    def recognize_speech(self, audio):
        self.recognized_audio = audio
        return "Распознанная фраза"


class CallAudioServiceTests(unittest.TestCase):

    def setUp(self):

        self.asr = FakeEngine()
        self.vad = FakeEngine()
        self.speech = FakeSpeechEngine()

        self.manager = EngineManager()

        self.manager.register(
            name="asr",
            factory=lambda: self.asr,
            loader=lambda engine: engine.load_model(),
            unloader=lambda engine: engine.unload_model(),
            auto_unload=False,
        )

        self.manager.register(
            name="vad",
            factory=lambda: self.vad,
            loader=lambda engine: engine.load_model(),
            unloader=lambda engine: engine.unload_model(),
            auto_unload=False,
        )

        self.service = CallAudioService(
            speech=self.speech,
            engine_manager=self.manager,
            idle_timeout_seconds=600,
        )

    def tearDown(self):

        self.service.stop()

        if not self.manager.closed:
            self.manager.shutdown()

    def test_start_loads_asr_and_vad(self):

        self.service.start()

        self.assertTrue(self.service.is_active)
        self.assertTrue(self.service.is_listening)

        self.assertTrue(self.asr.loaded)
        self.assertTrue(self.vad.loaded)

        self.assertIs(
            self.speech.recognizer,
            self.asr,
        )

        self.assertIs(
            self.speech.vad,
            self.vad,
        )

        self.assertEqual(
            self.manager.get_status("asr")["active_users"],
            1,
        )

        self.assertEqual(
            self.manager.get_status("vad")["active_users"],
            1,
        )

    def test_rejects_second_start(self):

        self.service.start()

        with self.assertRaises(RuntimeError):
            self.service.start()

    def test_take_utterance_restarts_monitoring(self):

        self.service.start()

        self.speech.interruption = True
        self.speech.silence_duration = 2.0

        audio = self.service.take_utterance()

        self.assertIsInstance(audio, np.ndarray)
        self.assertTrue(self.service.is_listening)

    def test_recognize_uses_loaded_asr(self):

        self.service.start()

        audio = np.array([0.1, 0.2], dtype=np.float32)

        result = self.service.recognize(audio)

        self.assertEqual(
            result,
            "Распознанная фраза",
        )

        self.assertIs(
            self.speech.recognized_audio,
            audio,
        )

    def test_mute_stops_microphone_without_releasing_models(self):

        self.service.start()

        self.assertTrue(self.service.mute())

        self.assertTrue(self.service.is_active)
        self.assertTrue(self.service.is_muted)
        self.assertFalse(self.service.is_listening)

        self.assertTrue(self.asr.loaded)
        self.assertTrue(self.vad.loaded)

        self.assertEqual(
            self.manager.get_status("asr")["active_users"],
            1,
        )

        self.assertEqual(
            self.manager.get_status("vad")["active_users"],
            1,
        )

    def test_unmute_resumes_monitoring(self):

        self.service.start()
        self.service.mute()

        self.assertTrue(self.service.unmute())

        self.assertTrue(self.service.is_active)
        self.assertFalse(self.service.is_muted)
        self.assertTrue(self.service.is_listening)

    def test_stop_releases_asr_and_vad(self):

        self.service.start()
        self.service.stop()

        self.assertFalse(self.service.is_active)
        self.assertFalse(self.service.is_listening)

        self.assertIsNone(self.speech.recognizer)
        self.assertIsNone(self.speech.vad)

        self.assertEqual(
            self.manager.get_status("asr")["active_users"],
            0,
        )

        self.assertEqual(
            self.manager.get_status("vad")["active_users"],
            0,
        )

    def test_vad_disabled_prevents_call_start(self):

        self.manager.shutdown()

        self.manager = EngineManager()

        self.manager.register(
            name="asr",
            factory=lambda: self.asr,
            loader=lambda engine: engine.load_model(),
            unloader=lambda engine: engine.unload_model(),
            auto_unload=False,
        )

        self.manager.register(
            name="vad",
            factory=lambda: self.vad,
            loader=lambda engine: engine.load_model(),
            unloader=lambda engine: engine.unload_model(),
            enabled=False,
            auto_unload=False,
        )

        self.service = CallAudioService(
            speech=self.speech,
            engine_manager=self.manager,
        )

        with self.assertRaises(RuntimeError):
            self.service.start()

        self.assertEqual(
            self.manager.get_status("asr")["active_users"],
            0,
        )

        self.assertIsNone(self.speech.recognizer)
        self.assertIsNone(self.speech.vad)

    def test_failed_monitor_start_releases_resources(self):

        self.speech.monitor_start_result = False

        with self.assertRaises(RuntimeError):
            self.service.start()

        self.assertEqual(
            self.manager.get_status("asr")["active_users"],
            0,
        )

        self.assertEqual(
            self.manager.get_status("vad")["active_users"],
            0,
        )

        self.assertFalse(self.service.is_active)

    def test_speech_started_is_reported_once(self):
        self.service.start()

        self.speech.interruption = True
        self.speech.silence_duration = 0.2

        self.service.get_silence_duration()

        self.assertTrue(
            self.service.consume_speech_started()
        )

        self.assertFalse(
            self.service.consume_speech_started()
        )


if __name__ == "__main__":
    unittest.main()