import logging


logger = logging.getLogger("voice_assistant.chat_management_controller")


class ChatManagementController:

    def __init__(
        self,
        *,
        chat_service,
        conversation_service,
        chat_backup_service,
        dialogs,
        history_controller,
        conversation_controller,
        current_chat_id_provider,
        status_callback,
    ):
        self.chat_service = chat_service
        self.conversation_service = conversation_service
        self.chat_backup_service = chat_backup_service

        self.dialogs = dialogs
        self.history_controller = history_controller
        self.conversation_controller = conversation_controller

        self.current_chat_id_provider = current_chat_id_provider
        self.status_callback = status_callback

    # --------------------------------------------------
    # Контекстное меню чата
    # --------------------------------------------------

    def show_chat_menu(self, chat_id, position):

        action = self.dialogs.show_chat_menu(position)

        if action == "rename":
            self.rename_chat(chat_id)

        elif action == "backup":
            self.export_chat(chat_id)

        elif action == "delete":
            self.delete_chat_from_history(chat_id)

    # --------------------------------------------------
    # Переименование
    # --------------------------------------------------

    def rename_current_chat(self):

        chat_id = self.current_chat_id_provider()

        if chat_id is None:
            return

        self.rename_chat(chat_id)

    def rename_chat(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        title = self.dialogs.request_chat_title(
            chat["title"]
        )

        if title is None:
            return

        try:
            renamed = self.chat_service.rename_chat(
                chat_id,
                title,
            )

            if not renamed:
                self.dialogs.show_warning(
                    "Ошибка",
                    "Не удалось изменить название чата.",
                )
                return

        except Exception as exc:

            logger.exception(
                "Не удалось переименовать чат"
            )

            self.dialogs.show_warning(
                "Ошибка",
                str(exc),
            )
            return

        self.conversation_controller.update_chat_title(chat_id)

    # --------------------------------------------------
    # Backup
    # --------------------------------------------------

    def export_chat(self, chat_id):

        try:
            suggested_name = (
                self.chat_backup_service.get_suggested_filename(
                    chat_id
                )
            )

        except Exception as exc:

            self.dialogs.show_warning(
                "Ошибка экспорта",
                str(exc),
            )
            return

        file_path = self.dialogs.choose_backup_export_path(
            suggested_name
        )

        if not file_path:
            return

        if not file_path.lower().endswith(".chatbackup.json"):
            file_path += ".chatbackup.json"

        try:
            self.chat_backup_service.export_chat(
                chat_id,
                file_path,
            )

        except Exception as exc:

            self.dialogs.show_warning(
                "Ошибка экспорта",
                str(exc),
            )
            return

        self.status_callback(
            "Резервная копия сохранена."
        )

    # --------------------------------------------------
    # Restore
    # --------------------------------------------------

    def restore_chat(self):

        file_path = self.dialogs.choose_backup_import_path()

        if not file_path:
            return

        try:
            imported_chat = self.chat_backup_service.import_chat(
                file_path
            )

        except Exception as exc:

            self.dialogs.show_warning(
                "Ошибка импорта",
                str(exc),
            )
            return

        # Импорт создаёт новый чат с новыми ID.
        self.history_controller.show_history()

        self.history_controller.refresh_chat_list(
            imported_chat["id"]
        )

        self.conversation_controller.load_chat(
            imported_chat["id"]
        )

        self.status_callback(
            "Чат импортирован как новый."
        )

        self.dialogs.show_information(
            "Импорт завершён",
            "Чат добавлен в историю как новый диалог.",
        )

    # --------------------------------------------------
    # Удаление чата
    # --------------------------------------------------

    def delete_chat_from_history(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        confirmed = self.dialogs.confirm_delete_chat(
            chat["title"]
        )

        if not confirmed:
            return

        deleted = self.conversation_service.delete_chat(chat_id)

        if not deleted:

            self.dialogs.show_warning(
                "Ошибка",
                "Не удалось удалить чат.",
            )
            return

        remaining_chats = self.chat_service.get_chats()
        active_chat = self.chat_service.get_active_chat()

        if active_chat is None and remaining_chats:
            active_chat = remaining_chats[-1]

        if active_chat is None:
            active_chat = self.conversation_service.create_chat()

        if self.history_controller.search_mode:
            self.history_controller.show_history()

        self.history_controller.refresh_chat_list(
            active_chat["id"]
        )

        self.conversation_controller.load_chat(
            active_chat["id"]
        )

        self.status_callback(
            "Чат удалён из истории."
        )