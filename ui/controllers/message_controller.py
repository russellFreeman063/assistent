import logging


logger = logging.getLogger("voice_assistant.message_controller")


class MessageController:

    def __init__(
        self,
        *,
        chat_service,
        conversation_service,
        message_view,
        dialogs,
        current_chat_id_provider,
        is_busy_provider,
        on_chat_updated,
        on_regenerate,
        status_bar,
    ):
        self.chat_service = chat_service
        self.conversation_service = conversation_service

        self.message_view = message_view
        self.dialogs = dialogs

        self.current_chat_id_provider = current_chat_id_provider
        self.is_busy_provider = is_busy_provider

        self.on_chat_updated = on_chat_updated
        self.on_regenerate = on_regenerate

        self.status_bar = status_bar

        # События карточек сообщений.
        self.message_view.on_delete = self.delete_message
        self.message_view.on_edit = self.edit_message
        self.message_view.on_regenerate = self.regenerate_message

    def _get_chat(self):

        chat_id = self.current_chat_id_provider()

        if chat_id is None:
            return None

        return self.chat_service.get_chat(chat_id)

    def _is_blocked(self):

        if self.is_busy_provider():
            self.status_bar.showMessage(
                "Нельзя изменять сообщения во время выполнения операции."
            )
            return True

        return False

    def _refresh_view(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return None

        self.message_view.set_messages(chat["messages"])

        if self.on_chat_updated is not None:
            self.on_chat_updated(chat_id)

        return chat

    # --------------------------------------------------
    # Удаление сообщения и всех следующих
    # --------------------------------------------------

    def delete_message(self, message_id):

        if self._is_blocked():
            return

        chat = self._get_chat()

        if chat is None:
            return

        messages = chat["messages"]

        message_index = next(
            (
                index
                for index, message in enumerate(messages)
                if message["id"] == message_id
            ),
            None,
        )

        if message_index is None:
            return

        messages_to_delete = len(messages) - message_index

        if not self.dialogs.confirm_delete_message(
            messages_to_delete
        ):
            return

        removed = (
            self.conversation_service.delete_message_and_following(
                chat["id"],
                message_id,
            )
        )

        if removed is None:
            self.dialogs.show_warning(
                "Ошибка",
                "Не удалось удалить сообщение.",
            )
            return

        self._refresh_view(chat["id"])

        self.status_bar.showMessage(
            f"Удалено сообщений: {len(removed)}."
        )

    # --------------------------------------------------
    # Редактирование последнего сообщения
    # --------------------------------------------------

    def edit_message(self, message_id, current_content):

        if self._is_blocked():
            return

        chat = self._get_chat()

        if chat is None:
            return

        if not chat["messages"]:
            return

        last_message = chat["messages"][-1]

        if last_message["id"] != message_id:
            return

        new_content = self.dialogs.request_message_content(
            current_content
        )

        if new_content is None:
            return

        try:
            edited = self.conversation_service.edit_last_message(
                chat["id"],
                message_id,
                new_content,
            )

        except (TypeError, ValueError) as exc:

            self.dialogs.show_warning(
                "Ошибка редактирования",
                str(exc),
            )
            return

        if edited is None:
            self.dialogs.show_warning(
                "Ошибка",
                "Не удалось изменить сообщение.",
            )
            return

        # Загружаем изменённую историю только в интерфейс.
        # Контекст LLM сейчас намеренно не синхронизируем.
        updated_chat = self.chat_service.get_chat(chat["id"])

        if updated_chat is not None:
            self.message_view.set_messages(
                updated_chat["messages"]
            )

        self.status_bar.showMessage(
            "Сообщение изменено."
        )

    # --------------------------------------------------
    # Перегенерация последнего ответа
    # --------------------------------------------------

    def regenerate_message(self, message_id):

        if self._is_blocked():
            return

        chat = self._get_chat()

        if chat is None:
            return

        messages = chat["messages"]

        if len(messages) < 2:
            return

        last_message = messages[-1]
        previous_message = messages[-2]

        if (
            last_message["id"] != message_id
            or last_message["role"] != "assistant"
            or previous_message["role"] != "user"
        ):
            return

        try:
            user_text = (
                self.conversation_service.prepare_regeneration(
                    chat["id"]
                )
            )

        except Exception as exc:

            logger.exception(
                "Не удалось подготовить перегенерацию ответа"
            )

            self.dialogs.show_warning(
                "Ошибка перегенерации",
                str(exc),
            )
            return

        if user_text is None:
            self.status_bar.showMessage(
                "Не удалось подготовить повторную генерацию."
            )
            return

        # Старый ответ уже удалён сервисом.
        self._refresh_view(chat["id"])

        # Главному окну передаём запрос на запуск рабочего потока.
        self.on_regenerate(user_text)