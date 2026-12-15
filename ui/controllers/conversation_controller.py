import logging

from PySide6.QtCore import Qt


logger = logging.getLogger("voice_assistant.conversation_controller")


class ConversationController:

    def __init__(
        self,
        *,
        chat_service,
        conversation_service,
        history_controller,
        message_view,
        chat_title_button,
        current_chat_id_provider,
        set_current_chat_id,
        busy_provider,
        recording_provider,
        status_callback,
    ):
        self.chat_service = chat_service
        self.conversation_service = conversation_service
        self.history_controller = history_controller

        self.message_view = message_view
        self.chat_title_button = chat_title_button

        self.current_chat_id_provider = current_chat_id_provider
        self.set_current_chat_id = set_current_chat_id

        self.busy_provider = busy_provider
        self.recording_provider = recording_provider

        self.status_callback = status_callback

    # --------------------------------------------------
    # Инициализация истории
    # --------------------------------------------------

    def initialize_history(self):

        self.status_callback("Готов к работе.")

        chats = self.chat_service.get_chats()

        if not chats:
            active_chat = self.conversation_service.create_chat()

        else:
            active_chat = self.chat_service.get_active_chat()

            if active_chat is None:
                active_chat = chats[-1]

        self.history_controller.refresh_chat_list(
            active_chat["id"]
        )

        self.load_chat(active_chat["id"])

    # --------------------------------------------------
    # Загрузка и выбор чата
    # --------------------------------------------------

    def load_chat(self, chat_id):

        chat = self.conversation_service.select_chat(chat_id)

        if chat is None:
            return

        self.set_current_chat_id(chat_id)

        self.chat_title_button.setText(chat["title"])
        self.chat_title_button.setEnabled(True)

        self.message_view.set_messages(chat["messages"])

        self.history_controller.update_selection()

    def on_chat_selected(self, current, previous):

        if current is None:
            return

        if self.busy_provider() or self.recording_provider():
            return

        chat_id = current.data(Qt.ItemDataRole.UserRole)

        if chat_id:
            self.load_chat(chat_id)

    # --------------------------------------------------
    # Обновление названия
    # --------------------------------------------------

    def update_chat_title(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        if chat_id == self.current_chat_id_provider():
            self.chat_title_button.setText(chat["title"])

        self.history_controller.update_chat_title(
            chat_id,
            chat["title"],
        )

    def on_title_generated(self, chat_id, title):

        logger.info(
            "Создано название диалога: %s",
            title,
        )

        self.update_chat_title(chat_id)

    # --------------------------------------------------
    # Новый диалог
    # --------------------------------------------------

    def new_chat(self):

        if self.busy_provider() or self.recording_provider():
            return

        self.history_controller.show_history()

        chat = self.conversation_service.create_chat()

        self.history_controller.refresh_chat_list(
            chat["id"]
        )

        self.load_chat(chat["id"])

        self.status_callback(
            "Начат новый диалог."
        )