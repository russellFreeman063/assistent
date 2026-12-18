import os
import threading
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ui.controllers.tts_controller import TTSController


class FakeTTSService:

    def __init__(self, enabled=True, blocking=False, error=None):
        self.enabled = enabled
        self.blocking = blocking
        self.error = error

        self.started = threading.Event()
        self.release = threading.Event()
        self.spoken_text = None

    def speak(self, text):
        self.spoken_text = text
        self.started.set()

        if self.blocking:
            self.release.wait(timeout=3)

        if self.error is not None:
            raise RuntimeError(self.error)

    def stop(self):
        self.release.set()


class FakeMessageView:

    def __init__(self):
        self.on_speak = None
        self.speech_enabled = None
        self.speaking_message_id = None

    def set_speech_enabled(self, enabled):
        self.speech_enabled = enabled

    def set_speaking_message(self, message_id):
        self.speaking_message_id = message_id


class TTSControllerTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.app = QApplication.instance()

        if cls.app is None:
            cls.app = QApplication([])

    def setUp(self):

        self.service = FakeTTSService()
        self.view = FakeMessageView()
        self.statuses = []

        self.controller = TTSController(
            tts_service=self.service,
            message_view=self.view,
            status_callback=self.statuses.append,
        )

    def tearDown(self):

        self.service.release.set()
        self.controller.shutdown()
        self.app.processEvents()

    def test_speech_runs_in_worker(self):

        self.controller.speak_message(
            "assistant-1",
            "Привет",
        )

        worker = self.controller.worker

        self.assertIsNotNone(worker)
        self.assertTrue(
            self.service.started.wait(timeout=2)
        )

        worker.wait(2000)
        self.app.processEvents()

        self.assertEqual(
            self.service.spoken_text,
            "Привет",
        )

        self.assertIsNone(self.controller.worker)
        self.assertIsNone(self.view.speaking_message_id)

        self.assertIn(
            "Озвучивание завершено.",
            self.statuses,
        )

    def test_rejects_second_request_while_speaking(self):

        self.service.blocking = True

        self.controller.speak_message(
            "assistant-1",
            "Первое сообщение",
        )

        self.assertTrue(
            self.service.started.wait(timeout=2)
        )

        self.controller.speak_message(
            "assistant-2",
            "Второе сообщение",
        )

        self.assertEqual(
            self.service.spoken_text,
            "Первое сообщение",
        )

        self.assertIn(
            "Дождитесь завершения текущего озвучивания.",
            self.statuses,
        )

        self.service.release.set()

        worker = self.controller.worker
        worker.wait(2000)
        self.app.processEvents()

    def test_disabled_tts_does_not_start_worker(self):

        self.controller.shutdown()

        self.service = FakeTTSService(enabled=False)

        self.controller = TTSController(
            tts_service=self.service,
            message_view=self.view,
            status_callback=self.statuses.append,
        )

        self.assertFalse(self.view.speech_enabled)

        self.controller.speak_message(
            "assistant-1",
            "Привет",
        )

        self.assertIsNone(self.controller.worker)

        self.assertIn(
            "Синтез речи отключён в настройках.",
            self.statuses,
        )

    def test_reports_worker_error(self):

        self.service.error = "Ошибка тестового синтезатора"

        self.controller.speak_message(
            "assistant-1",
            "Проверка",
        )

        worker = self.controller.worker
        worker.wait(2000)
        self.app.processEvents()

        self.assertTrue(
            any(
                status.startswith("Ошибка озвучивания:")
                for status in self.statuses
            )
        )

        self.assertIsNone(self.view.speaking_message_id)


if __name__ == "__main__":
    unittest.main()