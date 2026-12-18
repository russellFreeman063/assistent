import threading
import unittest

from application.services.engine_manager import EngineManager
from application.services.tts_service import TTSService


class FakeTTSEngine:

    def __init__(self, blocking=False):
        self.loaded = False
        self.unloaded = False
        self.spoken_text = None
        self.stop_called = False

        self.blocking = blocking
        self.started = threading.Event()
        self.release = threading.Event()

    def load_model(self):
        self.loaded = True

    def speak(self, text):
        self.spoken_text = text
        self.started.set()

        if self.blocking:
            self.release.wait(timeout=3)

    def stop(self):
        self.stop_called = True

    def unload_model(self):
        self.unloaded = True
        self.loaded = False


class TTSServiceTests(unittest.TestCase):

    def setUp(self):
        self.engine = FakeTTSEngine()
        self.manager = EngineManager()

        self.manager.register(
            name="tts",
            factory=lambda: self.engine,
            loader=lambda engine: engine.load_model(),
            unloader=lambda engine: engine.unload_model(),
            auto_unload=False,
        )

        self.service = TTSService(
            engine_manager=self.manager,
        )

    def tearDown(self):
        self.engine.release.set()

        if not self.manager.closed:
            self.manager.shutdown()

    def test_speak_loads_engine_and_uses_it(self):

        self.service.speak("Проверка озвучивания")

        self.assertTrue(self.engine.loaded)

        self.assertEqual(
            self.engine.spoken_text,
            "Проверка озвучивания",
        )

        status = self.manager.get_status("tts")

        self.assertEqual(status["active_users"], 0)
        self.assertEqual(status["state"], "loaded")
        self.assertFalse(self.service.is_speaking)

    def test_rejects_empty_text(self):

        for value in ("", "   ", "\n"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.service.speak(value)

        self.assertFalse(self.engine.loaded)

    def test_rejects_non_string_text(self):

        with self.assertRaises(TypeError):
            self.service.speak(None)

        self.assertFalse(self.engine.loaded)

    def test_rejects_concurrent_speech(self):

        self.engine.blocking = True

        worker = threading.Thread(
            target=self.service.speak,
            args=("Первое сообщение",),
        )

        worker.start()

        self.assertTrue(
            self.engine.started.wait(timeout=2)
        )

        with self.assertRaises(RuntimeError):
            self.service.speak("Второе сообщение")

        self.engine.release.set()
        worker.join(timeout=2)

        self.assertFalse(worker.is_alive())
        self.assertFalse(self.service.is_speaking)

    def test_stop_forwards_to_active_engine(self):

        self.engine.blocking = True

        worker = threading.Thread(
            target=self.service.speak,
            args=("Проверка остановки",),
        )

        worker.start()

        self.assertTrue(
            self.engine.started.wait(timeout=2)
        )

        self.assertTrue(self.service.stop())
        self.assertTrue(self.engine.stop_called)

        self.engine.release.set()
        worker.join(timeout=2)

        self.assertFalse(worker.is_alive())

    def test_stop_returns_false_when_idle(self):

        self.assertFalse(self.service.stop())


if __name__ == "__main__":
    unittest.main()