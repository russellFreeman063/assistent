import logging


logger = logging.getLogger("voice_assistant.generation_controller")


class GenerationController:

    def __init__(
        self,
        *,
        application_controller,
        assistant_service,
        conversation_service,
        chat_service,
        message_view,
        input_field,
        skip_button,
        current_chat_id_provider,
        busy_provider,
        recording_provider,
        thinking_provider,
        status_callback,
        on_chat_updated,
    ):
        self.application_controller = application_controller
        self.assistant_service = assistant_service
        self.conversation_service = conversation_service
        self.chat_service = chat_service

        self.message_view = message_view
        self.input_field = input_field
        self.skip_button = skip_button

        self.current_chat_id_provider = current_chat_id_provider
        self.busy_provider = busy_provider
        self.recording_provider = recording_provider
        self.thinking_provider = thinking_provider

        self.status_callback = status_callback
        self.on_chat_updated = on_chat_updated

    # --------------------------------------------------
    # Отправка запроса
    # --------------------------------------------------

    def send_text(self):

        if self.busy_provider() or self.recording_provider():
            return

        text = self.input_field.text().strip()

        if not text:
            return

        self.input_field.clear()

        self.save_user_message(text)
        self.start_generation(text)

    def start_generation(self, text):

        return self.application_controller.start_worker(
            mode="text",
            chat_id=self.current_chat_id_provider(),
            text=text,
            thinking=self.thinking_provider(),
        )

    def save_user_message(self, text):

        chat_id = self.current_chat_id_provider()

        if chat_id is None:
            return None

        message = self.conversation_service.add_user_message(
            chat_id,
            text,
        )

        if message is None:
            self.status_callback(
                "Не удалось сохранить сообщение."
            )
            return None

        self.message_view.add_message(message)
        self.on_chat_updated(chat_id)

        return message

    # --------------------------------------------------
    # Получение ответа
    # --------------------------------------------------

    def on_answer_completed(self, answer):

        chat_id = self.current_chat_id_provider()

        if chat_id is None:
            return

        message = self.conversation_service.add_assistant_message(
            chat_id,
            answer,
        )

        if message is None:
            logger.error(
                "Не удалось сохранить ответ ассистента."
            )
            return

        chat = self.chat_service.get_chat(chat_id)

        if chat is not None:
            self.message_view.set_messages(chat["messages"])

    def on_transcript(self, text):

        chat_id = self.current_chat_id_provider()

        if chat_id is None:
            return

        chat = self.chat_service.get_chat(chat_id)

        if chat is not None:
            self.message_view.set_messages(chat["messages"])

    def on_assistant_started(self):

        self.message_view.begin_streaming_message()
        self.skip_button.setEnabled(True)

    def on_token(self, token):

        self.message_view.append_streaming_text(token)

    # --------------------------------------------------
    # Повторная генерация
    # --------------------------------------------------

    def regenerate_answer(self, user_text):

        if self.busy_provider() or self.recording_provider():
            return

        self.start_generation(user_text)

    # --------------------------------------------------
    # Остановка ответа
    # --------------------------------------------------

    def skip_response(self):

        logger.info("Пользователь запросил остановку ответа")

        if not self.busy_provider() or not self.skip_button.isEnabled():
            return

        self.assistant_service.cancel_response()

        self.skip_button.setEnabled(False)

        self.status_callback(
            "Останавливаю ответ..."
        )

    # --------------------------------------------------
    # Ошибки
    # --------------------------------------------------

    def on_error(self, message):

        logger.error(
            "Рабочий поток сообщил об ошибке: %s",
            message,
        )

        self.message_view.cancel_streaming_message()

        self.status_callback(
            f"Ошибка: {message}"
        )