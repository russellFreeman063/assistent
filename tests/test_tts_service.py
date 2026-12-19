import threading
import time
import unittest

from application.services.engine_manager import EngineManager
from application.services.tts_service import TTSService


class FakeTTSEngine:

    def __init__(self, blocking=False):
        self.loaded = False
        self.unloaded = False

        self.max_input_chars = None

        self.stream_chunks = []
        self.stream_started = False
        self.stream_finished = False

        self.stop_called = False

        self.blocking = blocking
        self.started = threading.Event()
        self.finish_started = threading.Event()
        self.release = threading.Event()

        self.blocking_load = False
        self.load_started = threading.Event()
        self.load_release = threading.Event()

    def load_model(self):
        self.load_started.set()

        if self.blocking_load:
            self.load_release.wait(timeout=3)

        self.loaded = True

    def start_stream(self):
        if self.stream_started:
            raise RuntimeError("Stream already started")

        self.stream_chunks = []
        self.stream_started = True
        self.stream_finished = False

    def add_text(self, text):
        if not self.stream_started:
            raise RuntimeError("Stream is not active")

        self.stream_chunks.append(text)
        self.started.set()

    def finish_stream(self):
        self.finish_started.set()

        if self.blocking:
            self.release.wait(timeout=3)

        self.stream_finished = True
        self.stream_started = False

    def stop(self):
        self.stop_called = True
        self.release.set()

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
        self.engine.load_release.set()

        self.service.stop()

        if not self.manager.closed:
            self.manager.shutdown()

    def test_speak_loads_engine_and_uses_it(self):

        self.service.speak("Проверка озвучивания")

        self.assertTrue(self.engine.loaded)

        self.assertEqual(
            self.engine.stream_chunks,
            ["Проверка озвучивания"],
        )

        self.assertTrue(self.engine.stream_finished)
        self.assertFalse(self.engine.stream_started)

        status = self.manager.get_status("tts")

        self.assertEqual(status["active_users"], 0)
        self.assertEqual(status["state"], "loaded")
        self.assertFalse(self.service.is_speaking)

    def test_speak_sends_sentences_to_stream_queue(self):

        self.service.speak(
            "Первое предложение достаточно длинное. "
            "Второе предложение тоже достаточно длинное. "
            "Третье предложение уже готово."
        )

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Первое предложение достаточно длинное.",
                "Второе предложение тоже достаточно длинное.",
                "Третье предложение уже готово.",
            ],
        )

    def test_speak_merges_short_first_sentence(self):

        self.service.speak(
            "Да. "
            "Это второе предложение достаточно длинное. "
            "Третье предложение тоже достаточно длинное."
        )

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Да. Это второе предложение достаточно длинное.",
                "Третье предложение тоже достаточно длинное.",
            ],
        )

    def test_speak_preserves_unterminated_final_fragment(self):

        self.service.speak(
            "Первое предложение достаточно длинное. "
            "Последний фрагмент без точки"
        )

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Первое предложение достаточно длинное.",
                "Последний фрагмент без точки",
            ],
        )

    def test_speak_splits_long_sentence_by_provider_limit(self):

        self.engine.max_input_chars = 40

        text = (
            "Это достаточно длинное предложение, "
            "которое необходимо разделить на несколько "
            "последовательных частей без потери слов."
        )

        self.service.speak(text)

        self.assertGreater(
            len(self.engine.stream_chunks),
            1,
        )

        self.assertTrue(
            all(
                len(chunk) <= 40
                for chunk in self.engine.stream_chunks
            )
        )

        self.assertEqual(
            " ".join(self.engine.stream_chunks),
            text,
        )

    def test_stream_session_sends_completed_sentences_incrementally(self):

        session = self.service.start_stream()

        self.assertTrue(self.service.is_speaking)

        self.assertEqual(
            self.manager.get_status("tts")["active_users"],
            1,
        )

        session.feed("Первое предложение достаточно ")

        self.assertEqual(
            self.engine.stream_chunks,
            [],
        )

        session.feed("длинное. Второе предложение")

        # Первое завершённое предложение уже передано в очередь,
        # хотя вся генерация ещё не закончилась.
        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Первое предложение достаточно длинное.",
            ],
        )

        session.finish()

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Первое предложение достаточно длинное.",
                "Второе предложение",
            ],
        )

        self.assertTrue(self.engine.stream_finished)
        self.assertFalse(self.service.is_speaking)

        self.assertEqual(
            self.manager.get_status("tts")["active_users"],
            0,
        )

    def test_stream_session_merges_short_first_sentence(self):

        session = self.service.start_stream()

        session.feed("Да. ")

        self.assertEqual(
            self.engine.stream_chunks,
            [],
        )

        session.feed(
            "Это второе предложение достаточно длинное. "
        )

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Да. Это второе предложение достаточно длинное.",
            ],
        )

        session.feed(
            "Третье предложение тоже достаточно длинное. "
        )

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Да. Это второе предложение достаточно длинное.",
                "Третье предложение тоже достаточно длинное.",
            ],
        )

        session.finish()

    def test_stream_session_stop_discards_incomplete_text(self):

        session = self.service.start_stream()

        session.feed(
            "Первое предложение достаточно длинное. "
        )

        session.feed("Незавершённый фрагмент")

        self.assertTrue(session.stop())

        self.assertEqual(
            self.engine.stream_chunks,
            [
                "Первое предложение достаточно длинное.",
            ],
        )

        self.assertTrue(self.engine.stop_called)
        self.assertTrue(self.engine.stream_finished)

        self.assertFalse(self.service.is_speaking)

        self.assertEqual(
            self.manager.get_status("tts")["active_users"],
            0,
        )

        self.assertFalse(
            session.feed("Текст после остановки.")
        )

    def test_rejects_parallel_stream_sessions(self):

        session = self.service.start_stream()

        with self.assertRaises(RuntimeError):
            self.service.start_stream()

        session.finish()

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
            self.engine.finish_started.wait(timeout=2)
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
            self.engine.finish_started.wait(timeout=2)
        )

        self.assertTrue(self.service.stop())
        self.assertTrue(self.engine.stop_called)

        worker.join(timeout=2)

        self.assertFalse(worker.is_alive())
        self.assertFalse(self.service.is_speaking)

        self.assertEqual(
            self.manager.get_status("tts")["active_users"],
            0,
        )

    def test_stop_during_engine_loading(self):

        self.engine.blocking_load = True

        start_finished = threading.Event()
        stop_finished = threading.Event()

        def start_session():
            try:
                self.service.start_stream()

            finally:
                start_finished.set()

        def stop_session():
            self.service.stop()
            stop_finished.set()

        starter = threading.Thread(target=start_session)
        starter.start()

        self.assertTrue(
            self.engine.load_started.wait(timeout=2)
        )

        stopper = threading.Thread(target=stop_session)
        stopper.start()

        time.sleep(0.05)

        self.assertFalse(stop_finished.is_set())

        self.engine.load_release.set()

        self.assertTrue(start_finished.wait(timeout=2))
        self.assertTrue(stop_finished.wait(timeout=2))

        starter.join(timeout=2)
        stopper.join(timeout=2)

        self.assertTrue(self.engine.stop_called)
        self.assertFalse(self.service.is_speaking)

        self.assertEqual(
            self.manager.get_status("tts")["active_users"],
            0,
        )

    def test_stop_returns_false_when_idle(self):

        self.assertFalse(self.service.stop())


if __name__ == "__main__":
    unittest.main()