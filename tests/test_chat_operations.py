
import tempfile
import unittest

from pathlib import Path

from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService
from infrastructure.storage.json_chat_repository import JsonChatRepository


class FakeLLM:

    def __init__(self):
        self.history = []

    def set_history(self, messages):
        self.history = [
            message.copy()
            for message in messages
        ]

    def clear_history(self):
        self.history = []


class ChatOperationTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "history.json"

        self.repository = JsonChatRepository(self.path)
        self.chat_service = ChatService(self.repository)

        self.llm = FakeLLM()
        self.title_generator = FakeTitleGenerator()

        self.conversation = ConversationService(
            chat_service=self.chat_service,
            llm=self.llm,
            title_generator=self.title_generator,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_chat_with_messages(self):

        chat = self.chat_service.create_chat()

        messages = [
            self.chat_service.add_message(
                chat["id"], "user", "Первый запрос"
            ),
            self.chat_service.add_message(
                chat["id"], "assistant", "Первый ответ"
            ),
            self.chat_service.add_message(
                chat["id"], "user", "Второй запрос"
            ),
            self.chat_service.add_message(
                chat["id"], "assistant", "Второй ответ"
            ),
        ]

        return self.chat_service.get_chat(chat["id"]), messages

    def test_rename_chat(self):

        chat = self.chat_service.create_chat()

        result = self.chat_service.rename_chat(
            chat["id"],
            "  Мой   новый чат  "
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertTrue(result)
        self.assertEqual(chat["title"], "Мой новый чат")
        self.assertEqual(chat["title_source"], "manual")

        loaded = self.repository.load()

        self.assertEqual(
            loaded["chats"][0]["title"],
            "Мой новый чат"
        )

    def test_delete_message_and_all_following(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        removed = self.conversation.delete_message_and_following(
            chat["id"],
            messages[2]["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertEqual(
            [message["id"] for message in removed],
            [
                messages[2]["id"],
                messages[3]["id"],
            ]
        )

        self.assertEqual(
            [message["id"] for message in chat["messages"]],
            [
                messages[0]["id"],
                messages[1]["id"],
            ]
        )

        self.assertEqual(
            self.llm.history,
            chat["messages"]
        )

        loaded = self.repository.load()

        self.assertEqual(
            len(loaded["chats"][0]["messages"]),
            2
        )

    def test_delete_first_request_resets_generated_title(self):

        chat = self.chat_service.create_chat()

        first_message = self.chat_service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        self.chat_service.add_message(
            chat["id"],
            "assistant",
            "Первый ответ"
        )

        self.chat_service.set_generated_title(
            chat["id"],
            "Автоматическое название"
        )

        removed = self.chat_service.delete_message_and_following(
            chat["id"],
            first_message["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertEqual(len(removed), 2)
        self.assertEqual(chat["title"], "Новый чат")
        self.assertEqual(chat["title_source"], "default")
        self.assertEqual(chat["messages"], [])

    def test_delete_first_request_keeps_manual_title(self):

        chat, messages = self.create_chat_with_messages()

        self.chat_service.rename_chat(
            chat["id"],
            "Моё название"
        )

        self.chat_service.delete_message_and_following(
            chat["id"],
            messages[0]["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertEqual(chat["title"], "Моё название")
        self.assertEqual(chat["title_source"], "manual")

    def test_delete_active_chat_selects_next_chat(self):

        first = self.chat_service.create_chat()
        second = self.chat_service.create_chat()
        third = self.chat_service.create_chat()

        self.conversation.select_chat(second["id"])

        result = self.conversation.delete_chat(second["id"])

        self.assertTrue(result)

        self.assertEqual(
            self.chat_service.get_active_chat()["id"],
            third["id"]
        )

        self.assertEqual(
            len(self.chat_service.get_chats()),
            2
        )

    def test_delete_last_chat_clears_active_context(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        self.assertTrue(self.llm.history)

        result = self.conversation.delete_chat(chat["id"])

        self.assertTrue(result)
        self.assertIsNone(self.chat_service.get_active_chat())
        self.assertIsNone(
            self.repository.get_active_chat_id()
        )
        self.assertEqual(self.llm.history, [])

    def test_delete_inactive_chat_preserves_active_chat(self):

        first = self.chat_service.create_chat()
        second = self.chat_service.create_chat()

        message = self.chat_service.add_message(
            second["id"],
            "user",
            "Активный запрос"
        )

        self.conversation.select_chat(second["id"])

        result = self.conversation.delete_chat(first["id"])

        self.assertTrue(result)

        self.assertEqual(
            self.chat_service.get_active_chat()["id"],
            second["id"]
        )

        self.assertEqual(
            self.llm.history[0]["id"],
            message["id"]
        )

    def test_unknown_message_does_not_change_history(self):

        chat, messages = self.create_chat_with_messages()

        original_messages = [
            message.copy()
            for message in chat["messages"]
        ]

        result = self.chat_service.delete_message_and_following(
            chat["id"],
            "unknown-message-id"
        )

        self.assertIsNone(result)
        self.assertEqual(chat["messages"], original_messages)

    def test_unknown_chat_does_not_change_history(self):

        chat, _ = self.create_chat_with_messages()

        original_chats = [
            item.copy()
            for item in self.chat_service.get_chats()
        ]

        result = self.conversation.delete_chat(
            "unknown-chat-id"
        )

        self.assertFalse(result)

        self.assertEqual(
            self.chat_service.get_chats(),
            original_chats
        )

    def test_edit_last_user_message(self):

        chat = self.chat_service.create_chat()

        message = self.chat_service.add_message(
            chat["id"],
            "user",
            "Старый запрос"
        )

        self.conversation.select_chat(chat["id"])

        old_context = [
            item.copy()
            for item in self.llm.history
        ]

        edited = self.conversation.edit_last_message(
            chat["id"],
            message["id"],
            "Исправленный запрос"
        )

        self.assertEqual(edited["id"], message["id"])
        self.assertEqual(edited["role"], "user")
        self.assertEqual(edited["content"], "Исправленный запрос")

        # Редактирование не меняет контекст LLM.
        self.assertEqual(self.llm.history, old_context)

        # После подготовки следующей генерации изменения видны.
        self.conversation.prepare_generation(chat["id"])

        self.assertEqual(
            self.llm.history[-1]["content"],
            "Исправленный запрос"
        )


    def test_edit_last_assistant_message(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        old_context = [
            item.copy()
            for item in self.llm.history
        ]

        edited = self.conversation.edit_last_message(
            chat["id"],
            messages[-1]["id"],
            "Исправленный ответ"
        )

        self.assertEqual(edited["id"], messages[-1]["id"])
        self.assertEqual(edited["role"], "assistant")
        self.assertEqual(edited["content"], "Исправленный ответ")

        self.assertEqual(self.llm.history, old_context)

        self.conversation.prepare_generation(chat["id"])

        self.assertEqual(
            self.llm.history[-1]["content"],
            "Исправленный ответ"
        )


    def test_cannot_edit_non_last_message(self):

        chat, messages = self.create_chat_with_messages()

        original_messages = [
            message.copy()
            for message in chat["messages"]
        ]

        result = self.chat_service.edit_last_message(
            chat["id"],
            messages[0]["id"],
            "Попытка изменить первое сообщение"
        )

        self.assertIsNone(result)
        self.assertEqual(chat["messages"], original_messages)


    def test_edit_preserves_message_id_after_reload(self):

        chat = self.chat_service.create_chat()

        message = self.chat_service.add_message(
            chat["id"],
            "user",
            "Исходный текст"
        )

        self.chat_service.edit_last_message(
            chat["id"],
            message["id"],
            "Новый текст"
        )

        loaded = self.repository.load()
        loaded_message = loaded["chats"][0]["messages"][0]

        self.assertEqual(loaded_message["id"], message["id"])
        self.assertEqual(loaded_message["content"], "Новый текст")


    def test_prepare_generation_excludes_pending_user_message(self):

        chat, messages = self.create_chat_with_messages()

        self.chat_service.rename_chat(
            chat["id"],
            "Тестовый диалог"
        )

        self.conversation.select_chat(chat["id"])

        self.conversation.edit_last_message(
            chat["id"],
            messages[-1]["id"],
            "Исправленный предыдущий ответ"
        )

        pending_text = "Следующий запрос"

        self.conversation.add_user_message(
            chat["id"],
            pending_text
        )

        self.conversation.prepare_generation(
            chat["id"],
            pending_user_text=pending_text
        )

        self.assertEqual(
            self.llm.history[-1]["content"],
            "Исправленный предыдущий ответ"
        )

        self.assertNotEqual(
            self.llm.history[-1]["content"],
            pending_text
        )

    def test_prepare_regeneration_removes_last_answer(self):

        chat, messages = self.create_chat_with_messages()

        self.conversation.select_chat(chat["id"])

        result = self.conversation.prepare_regeneration(
            chat["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertEqual(result, "Второй запрос")

        # Последний ответ удалён, запрос пользователя сохранён.
        self.assertEqual(
            [message["id"] for message in chat["messages"]],
            [
                messages[0]["id"],
                messages[1]["id"],
                messages[2]["id"],
            ]
        )

        # Контекст подготовлен без последнего запроса.
        # Его добавит LLMEngine.generate().
        self.assertEqual(
            self.llm.history,
            chat["messages"][:-1]
        )

        # Удаление сохранено в хранилище.
        loaded = self.repository.load()

        self.assertEqual(
            len(loaded["chats"][0]["messages"]),
            3
        )


    def test_prepare_regeneration_requires_last_assistant_message(self):

        chat, messages = self.create_chat_with_messages()

        self.chat_service.add_message(
            chat["id"],
            "user",
            "Ещё один запрос"
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.conversation.select_chat(chat["id"])

        original_messages = [
            message.copy()
            for message in chat["messages"]
        ]

        original_context = [
            message.copy()
            for message in self.llm.history
        ]

        result = self.conversation.prepare_regeneration(
            chat["id"]
        )

        self.assertIsNone(result)

        self.assertEqual(
            chat["messages"],
            original_messages
        )

        self.assertEqual(
            self.llm.history,
            original_context
        )


    def test_prepare_regeneration_rejects_inactive_chat(self):

        chat, messages = self.create_chat_with_messages()

        another_chat = self.chat_service.create_chat()

        self.conversation.select_chat(another_chat["id"])

        original_messages = [
            message.copy()
            for message in chat["messages"]
        ]

        with self.assertRaises(RuntimeError):
            self.conversation.prepare_regeneration(
                chat["id"]
            )

        self.assertEqual(
            chat["messages"],
            original_messages
        )

    def test_generate_title_from_first_user_message(self):

        chat = self.chat_service.create_chat()

        self.chat_service.add_message(
            chat["id"],
            "user",
            "Расскажи о создании локального голосового помощника"
        )

        self.chat_service.add_message(
            chat["id"],
            "assistant",
            "Для этого потребуются несколько независимых модулей."
        )

        result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertEqual(result, "Автоматическое название")
        self.assertEqual(chat["title_source"], "generated")

        self.assertEqual(
            self.title_generator.calls,
            [
                "Расскажи о создании локального голосового помощника"
            ]
        )


    def test_generate_title_uses_first_request(self):

        chat, messages = self.create_chat_with_messages()

        result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        self.assertEqual(result, "Автоматическое название")

        self.assertEqual(
            self.title_generator.calls,
            ["Первый запрос"]
        )


    def test_generate_title_does_not_override_manual_title(self):

        chat = self.chat_service.create_chat()

        self.chat_service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        self.chat_service.rename_chat(
            chat["id"],
            "Моё название"
        )

        result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.assertIsNone(result)
        self.assertEqual(chat["title"], "Моё название")
        self.assertEqual(chat["title_source"], "manual")
        self.assertEqual(self.title_generator.calls, [])


    def test_generate_title_only_once(self):

        chat, messages = self.create_chat_with_messages()

        first_result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        second_result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        self.assertEqual(first_result, "Автоматическое название")
        self.assertIsNone(second_result)

        self.assertEqual(len(self.title_generator.calls), 1)


    def test_generate_title_ignores_empty_result(self):

        chat = self.chat_service.create_chat()

        self.chat_service.add_message(
            chat["id"],
            "user",
            "Первый запрос"
        )

        chat = self.chat_service.get_chat(chat["id"])

        self.title_generator.title = "   "

        result = self.conversation.generate_title_if_needed(
            chat["id"]
        )

        self.assertIsNone(result)
        self.assertEqual(chat["title"], "Новый чат")
        self.assertEqual(chat["title_source"], "default")

    def test_cancel_title_generation(self):

        self.conversation.cancel_title_generation()

        self.assertTrue(
            self.title_generator.cancelled
        )   


class FakeTitleGenerator:

    def __init__(self, title="Автоматическое название"):
        self.title = title
        self.calls = []

    def generate_title(self, user_text):
        self.calls.append(user_text)
        return self.title

    def __init__(self, title="Автоматическое название"):
        self.title = title
        self.calls = []
        self.cancelled = False

    def generate_title(self, user_text):
        self.calls.append(user_text)
        return self.title

    def cancel_generation(self):
        self.cancelled = True
    

if __name__ == "__main__":
    unittest.main()
