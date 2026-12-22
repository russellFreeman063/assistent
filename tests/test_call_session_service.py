import threading
import time
import unittest

from application.services.call_session_service import CallSessionService


class FakeCallAudioService:

    def __init__(self, idle_timeout_seconds=60):
        self.idle_timeout_seconds = idle_timeout_seconds

        self._lock = threading.RLock()

        self._active = False
        self._muted = False

        self.silence_duration = None
        self.idle_duration = 0.0
        self.next_audio = None

        self.recognized_text = "Распознанная фраза"
        self.recognition_error = None
        self.block_recognition = False

        self.recognition_started = threading.Event()
        self.recognition_release = threading.Event()
        self.stop_called = threading.Event()

        self.fail_start = False
        self.speech_started_pending = False

    @property
    def is_active(self):
        with self._lock:
            return self._active

    @property
    def is_muted(self):
        with self._lock:
            return self._muted

    @property
    def is_listening(self):
        with self._lock:
            return self._active and not self._muted

    def start(self):
        if self.fail_start:
            raise RuntimeError("Ошибка запуска аудио.")

        with self._lock:
            self._active = True
            self._muted = False
            self.idle_duration = 0.0

    def stop(self):
        with self._lock:
            self._active = False
            self._muted = False

        self.stop_called.set()

    def mute(self):
        with self._lock:
            if not self._active or self._muted:
                return False

            self._muted = True
            return True

    def unmute(self):
        with self._lock:
            if not self._active or not self._muted:
                return False

            self._muted = False
            return True

    def get_silence_duration(self):
        with self._lock:
            return self.silence_duration

    def get_idle_duration(self):
        with self._lock:
            return self.idle_duration

    def take_utterance(self):
        with self._lock:
            audio = self.next_audio

            self.next_audio = None
            self.silence_duration = None
            self.idle_duration = 0.0
            self.speech_started_pending = False

            return audio

    def recognize(self, audio):
        self.recognition_started.set()

        if self.block_recognition:
            self.recognition_release.wait(timeout=3)

        if self.recognition_error is not None:
            raise self.recognition_error

        return self.recognized_text

    def trigger_utterance(self, audio, silence_duration):
        with self._lock:
            self.next_audio = audio
            self.silence_duration = silence_duration
            self.speech_started_pending = True

    def set_silence(self, duration):
        with self._lock:
            self.silence_duration = duration

    def consume_speech_started(self):
        started = self.speech_started_pending
        self.speech_started_pending = False
        return started


class CallSessionServiceTests(unittest.TestCase):

    def setUp(self):
        self.audio = FakeCallAudioService()

        self.service = CallSessionService(
            audio_service=self.audio,
            utterance_silence_seconds=0.1,
            poll_interval_seconds=0.01,
        )

    def tearDown(self):
        self.audio.recognition_release.set()
        self.service.stop()

    def test_start_starts_audio_session(self):
        self.service.start()

        self.assertTrue(self.service.is_active)
        self.assertTrue(self.service.is_listening)
        self.assertTrue(self.audio.is_active)

    def test_rejects_second_start(self):
        self.service.start()

        with self.assertRaises(RuntimeError):
            self.service.start()

    def test_waits_for_silence_before_recognition(self):
        received = []
        completed = threading.Event()

        self.service.start(
            on_transcript=lambda text: (
                received.append(text),
                completed.set(),
            )
        )

        self.audio.trigger_utterance(
            b"audio",
            silence_duration=0.05,
        )

        time.sleep(0.05)

        self.assertFalse(completed.is_set())

        self.audio.set_silence(0.15)

        self.assertTrue(completed.wait(timeout=2))

        self.assertEqual(
            received,
            ["Распознанная фраза"],
        )

    def test_mute_and_unmute_keep_session_active(self):
        self.service.start()

        self.assertTrue(self.service.mute())
        self.assertTrue(self.service.is_active)
        self.assertTrue(self.service.is_muted)
        self.assertFalse(self.service.is_listening)

        self.assertTrue(self.service.unmute())
        self.assertTrue(self.service.is_active)
        self.assertFalse(self.service.is_muted)
        self.assertTrue(self.service.is_listening)

    def test_idle_timeout_stops_session(self):
        self.audio.idle_timeout_seconds = 0.1

        timed_out = threading.Event()

        self.service.start(
            on_idle_timeout=timed_out.set,
        )

        self.audio.idle_duration = 0.2

        self.assertTrue(timed_out.wait(timeout=2))

        self.assertTrue(self.audio.stop_called.is_set())
        self.assertFalse(self.service.is_active)

    def test_stop_waits_for_active_recognition(self):
        self.audio.block_recognition = True

        self.service.start()

        self.audio.trigger_utterance(
            b"audio",
            silence_duration=0.15,
        )

        self.assertTrue(
            self.audio.recognition_started.wait(timeout=2)
        )

        stop_finished = threading.Event()

        def stop_session():
            self.service.stop()
            stop_finished.set()

        stopper = threading.Thread(target=stop_session)
        stopper.start()

        time.sleep(0.05)

        # ASR ещё работает — освобождать аудиосессию пока нельзя.
        self.assertFalse(self.audio.stop_called.is_set())

        self.audio.recognition_release.set()

        self.assertTrue(stop_finished.wait(timeout=2))
        stopper.join(timeout=2)

        self.assertTrue(self.audio.stop_called.is_set())
        self.assertFalse(self.service.is_active)

    def test_recognition_error_is_reported(self):
        error_received = threading.Event()

        self.audio.recognition_error = ValueError(
            "Тестовая ошибка ASR"
        )

        self.service.start(
            on_error=lambda error: error_received.set(),
        )

        self.audio.trigger_utterance(
            b"audio",
            silence_duration=0.15,
        )

        self.assertTrue(error_received.wait(timeout=2))

        # Ошибка одной фразы не должна завершать весь звонок.
        self.assertTrue(self.service.is_active)

    def test_failed_start_cleans_up(self):
        self.audio.fail_start = True

        with self.assertRaises(RuntimeError):
            self.service.start()

        self.assertFalse(self.service.is_active)
        self.assertTrue(self.audio.stop_called.is_set())

    def test_speech_started_callback_is_invoked_once(self):
        started = threading.Event()
        started_count = []

        self.service.start(
            on_speech_started=lambda: (
                started_count.append(True),
                started.set(),
            )
        )

        self.audio.trigger_utterance(
            b"audio",
            silence_duration=0.05,
        )

        self.assertTrue(started.wait(timeout=2))

        # Монитор должен сообщить о начале одной фразы
        # только один раз, даже при повторных проверках VAD.
        time.sleep(0.05)

        self.assertEqual(len(started_count), 1)


if __name__ == "__main__":
    unittest.main()