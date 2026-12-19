import queue
import threading
import unittest

from application.services.call_conversation_service import (
    CallConversationService,
)


class FakeCallSessionService:

    def __init__(self):
        self.active = False
        self.muted = False
        self.callbacks = {}
        self.stop_called = False
        self.fail_start = False

    def start(self, **callbacks):
        if self.fail_start:
            raise RuntimeError("Ошибка запуска звонка.")

        self.callbacks = callbacks
        self.active = True

    def stop(self):
        self.active = False
        self.stop_called = True
        return True

    def mute(self):
        if not self.active or self.muted:
            return False

        self.muted = True
        return True

    def unmute(self):
        if not self.active or not self.muted:
            return False

        self.muted = False
        return True

    @property
    def is_muted(self):
        return self.muted

    def emit_transcript(self, text):
        self.callbacks["on_transcript"](text)

    def emit_error(self, error):
        self.callbacks["on_error"](error)

    def emit_idle_timeout(self):
        self.active = False
        self.callbacks["on_idle_timeout"]()


class FakeConversationService:

    def __init__(self):
        self.chat_id = "chat-1"
        self.messages = []

        self.selected_chat = None
        self.prepared_texts = []

    def select_chat(self, chat_id):
        if chat_id != self.chat_id:
            return None

        self.selected_chat = chat_id

        return {
            "id": chat_id,
            "messages": [],
        }

    def add_user_message(self, chat_id, text):
        if chat_id != self.chat_id:
            return None

        message = {
            "role": "user",
            "content": text,
        }

        self.messages.append(message)

        return message

    def add_assistant_message(self, chat_id, text):
        if chat_id != self.chat_id:
            return None

        message = {
            "role": "assistant",
            "content": text,
        }

        self.messages.append(message)

        return message

    def generate_title_if_needed(self, chat_id):
        return None

    def prepare_generation(self, chat_id, pending_user_text=None):
        self.prepared_texts.append(
            (chat_id, pending_user_text)
        )


class FakeAssistantService:

    def __init__(self):
        self.tokens = ["Первый фрагмент. ", "Второй фрагмент."]

        self.generation_count = 0
        self.active_generations = 0
        self.max_active_generations = 0

        self.lock = threading.Lock()

        self.first_started = threading.Event()
        self.release_first = threading.Event()

        self.first_generation_blocked = False
        self.cancelled = False

        self.completed = queue.Queue()

    def generate_response(
        self,
        text,
        status_callback=None,
        token_callback=None,
        answer_completed_callback=None,
        thinking=None,
        **kwargs,
    ):
        with self.lock:
            self.generation_count += 1
            generation_number = self.generation_count

            self.active_generations += 1

            self.max_active_generations = max(
                self.max_active_generations,
                self.active_generations,
            )

        try:
            if generation_number == 1:
                self.first_started.set()

                if self.first_generation_blocked:
                    self.release_first.wait(timeout=3)

            if status_callback:
                status_callback("Ассистент думает...")

            parts = []

            for token in self.tokens:
                if self.cancelled:
                    break

                parts.append(token)

                if token_callback:
                    token_callback(token)

            answer = "".join(parts).strip()

            if answer and answer_completed_callback:
                answer_completed_callback(answer)

            self.completed.put(text)

            return answer

        finally:
            with self.lock:
                self.active_generations -= 1

    def cancel_response(self):
        self.cancelled = True
        self.release_first.set()


class FakeTTSStream:

    def __init__(self, service):
        self.service = service

        self.tokens = []

        self.finished = False
        self.stopped = False

    def feed(self, text):
        if self.stopped:
            return False

        self.tokens.append(text)

        return True

    def finish(self):
        self.finished = True

        if self.service.active_session is self:
            self.service.active_session = None

        return True

    def stop(self):
        self.stopped = True
        self.finished = True

        if self.service.active_session is self:
            self.service.active_session = None

        return True


class FakeTTSService:

    def __init__(self, enabled=True):
        self.enabled = enabled

        self.active_session = None
        self.sessions = []

        self.stop_called = False

    def start_stream(self):
        if self.active_session is not None:
            raise RuntimeError("TTS already active")

        session = FakeTTSStream(self)

        self.active_session = session
        self.sessions.append(session)

        return session

    def stop(self):
        if self.active_session is None:
            return False

        self.stop_called = True

        return self.active_session.stop()


class CallConversationServiceTests(unittest.TestCase):

    def setUp(self):
        self.call_session = FakeCallSessionService()
        self.conversation = FakeConversationService()
        self.assistant = FakeAssistantService()
        self.tts = FakeTTSService()

        self.service = CallConversationService(
            call_session_service=self.call_session,
            conversation_service=self.conversation,
            assistant_service=self.assistant,
            tts_service=self.tts,
        )

    def tearDown(self):
        self.assistant.release_first.set()
        self.service.stop()

    def test_start_selects_chat_and_starts_call(self):
        self.service.start("chat-1")

        self.assertTrue(self.service.is_active)

        self.assertEqual(
            self.conversation.selected_chat,
            "chat-1",
        )

        self.assertTrue(self.call_session.active)

    def test_rejects_unknown_chat(self):
        with self.assertRaises(ValueError):
            self.service.start("unknown-chat")

        self.assertFalse(self.service.is_active)

    def test_recognized_phrase_is_saved_and_generated(self):
        answers = []
        completed = threading.Event()

        self.service.start(
            "chat-1",
            on_answer=lambda answer: (
                answers.append(answer),
                completed.set(),
            ),
        )

        self.call_session.emit_transcript(
            "Расскажи о Python."
        )

        self.assertTrue(completed.wait(timeout=2))

        self.assertEqual(
            self.conversation.messages,
            [
                {
                    "role": "user",
                    "content": "Расскажи о Python.",
                },
                {
                    "role": "assistant",
                    "content": "Первый фрагмент. Второй фрагмент.",
                },
            ],
        )

        self.assertEqual(
            answers,
            ["Первый фрагмент. Второй фрагмент."],
        )

        self.assertEqual(
            self.conversation.prepared_texts,
            [
                ("chat-1", "Расскажи о Python."),
            ],
        )

    def test_assistant_tokens_are_streamed_to_tts(self):
        completed = threading.Event()

        self.service.start(
            "chat-1",
            on_answer=lambda answer: completed.set(),
        )

        self.call_session.emit_transcript("Проверка TTS.")

        self.assertTrue(completed.wait(timeout=2))

        self.assertEqual(len(self.tts.sessions), 1)

        session = self.tts.sessions[0]

        self.assertEqual(
            session.tokens,
            [
                "Первый фрагмент. ",
                "Второй фрагмент.",
            ],
        )

        self.assertTrue(session.finished)

    def test_generation_is_sequential(self):
        self.assistant.first_generation_blocked = True

        self.service.start("chat-1")

        self.call_session.emit_transcript("Первый запрос.")
        self.assertTrue(
            self.assistant.first_started.wait(timeout=2)
        )

        self.call_session.emit_transcript("Второй запрос.")

        # Второй запрос ожидает, пока первый не завершится.
        self.assertEqual(
            self.assistant.generation_count,
            1,
        )

        self.assertEqual(
            self.assistant.max_active_generations,
            1,
        )

        self.assistant.release_first.set()

        first = self.assistant.completed.get(timeout=2)
        second = self.assistant.completed.get(timeout=2)

        self.assertEqual(
            [first, second],
            [
                "Первый запрос.",
                "Второй запрос.",
            ],
        )

        self.assertEqual(
            self.assistant.max_active_generations,
            1,
        )

    def test_tts_disabled_does_not_prevent_generation(self):
        self.tts.enabled = False

        completed = threading.Event()

        self.service.start(
            "chat-1",
            on_answer=lambda answer: completed.set(),
        )

        self.call_session.emit_transcript("Обычный запрос.")

        self.assertTrue(completed.wait(timeout=2))

        self.assertEqual(
            len(self.tts.sessions),
            0,
        )

        self.assertEqual(
            len(self.conversation.messages),
            2,
        )

    def test_mute_and_unmute_keep_call_active(self):
        self.service.start("chat-1")

        self.assertTrue(self.service.mute())
        self.assertTrue(self.service.is_muted)
        self.assertTrue(self.service.is_active)

        self.assertTrue(self.service.unmute())
        self.assertFalse(self.service.is_muted)
        self.assertTrue(self.service.is_active)

    def test_stop_terminates_call(self):
        self.service.start("chat-1")

        self.assertTrue(self.service.stop())

        self.assertFalse(self.service.is_active)
        self.assertTrue(self.call_session.stop_called)

    def test_idle_timeout_stops_call_conversation(self):
        self.service.start("chat-1")

        self.call_session.emit_idle_timeout()

        self.assertFalse(self.service.is_active)
        self.assertTrue(self.call_session.stop_called)

    def test_failed_call_start_cleans_up_worker(self):
        self.call_session.fail_start = True

        with self.assertRaises(RuntimeError):
            self.service.start("chat-1")

        self.assertFalse(self.service.is_active)


if __name__ == "__main__":
    unittest.main()