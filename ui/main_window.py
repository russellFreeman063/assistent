import logging


from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
    QLineEdit,
)

from ui.controllers.chat_history_controller import ChatHistoryController
from ui.controllers.settings_controller import SettingsController
from ui.controllers.assistant_worker_controller import (
    AssistantWorkerController,
)
from ui.controllers.hotkey_controller import HotkeyController
from ui.dialogs.chat_dialogs import ChatDialogs
from ui.widgets.message_components import MessageListView
from ui.controllers.message_controller import MessageController
from ui.dialogs.message_dialogs import MessageDialogs


logger = logging.getLogger("voice_assistant.app")


class AssistantWindow(QMainWindow):

    def __init__(self, context):
        super().__init__()

        self.setWindowTitle("Локальный голосовой помощник")
        self.resize(1100, 700)
        self.setMinimumSize(800, 500)

        self.chat_backup_service = context.chat_backup_service
        self.chat_dialogs = ChatDialogs(self)

        # Прикладные сервисы
        self.assistant_service = context.assistant_service
        self.recording_service = context.recording_service
        self.engine_manager = context.engine_manager
        self.chat_service = context.chat_service
        self.conversation_service = context.conversation_service

        # Состояние интерфейса
        self.current_chat_id = None
        self.settings_service = context.settings_service

        self.worker_controller = AssistantWorkerController(
            service=self.assistant_service,
            conversation_service=self.conversation_service,
            recording_service=self.recording_service,
            parent=self,
        )
        
        logging.getLogger("voice_assistant").info("Запуск приложения")

        self.hotkey_controller = HotkeyController(
            application=QApplication.instance(),
            recording_callback=self.toggle_recording,
            cancel_callback=self.cancel_current_action,
        )

        try:
            self.hotkey_controller.register_from_settings(
                primary_hotkey=self.settings_service.get("hotkey"),
                cancel_hotkey=self.settings_service.get("cancel_hotkey")
            )

        except Exception as exc:

            logger.exception("Ошибка регистрации горячих клавиш")

            self.statusBar().showMessage(
            f"Ошибка горячих клавиш: {exc}"
        )

        self.recording = False
        self.pending_recording_start = False
        self.recording_prepared = False
        self.busy = False

        self.pending_voice_audio = None

        self.silence_timer = QTimer(self)
        self.silence_timer.setInterval(100)
        self.silence_timer.timeout.connect(
            self.check_recording_silence
        )

        # --------------------------------------------------
        # Основной интерфейс
        # --------------------------------------------------

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(5)
        splitter.setChildrenCollapsible(False)

        # --------------------------------------------------
        # Узкая панель навигации
        # --------------------------------------------------

        self.nav_rail = QWidget()
        self.nav_rail.setObjectName("NavigationRail")
        self.nav_rail.setMinimumWidth(72)
        self.nav_rail.setMaximumWidth(72)

        nav_layout = QVBoxLayout(self.nav_rail)
        nav_layout.setContentsMargins(6, 10, 6, 10)
        nav_layout.setSpacing(8)

        self.history_nav_button = QPushButton("▤\nЧаты")
        self.history_nav_button.setObjectName("NavigationButton")
        self.history_nav_button.setCheckable(True)
        self.history_nav_button.setChecked(True)

        self.search_nav_button = QPushButton("⌕\nПоиск")
        self.search_nav_button.setObjectName("NavigationButton")
        self.search_nav_button.setCheckable(True)

        self.settings_button = QPushButton("⚙\nНастройки")
        self.settings_button.setObjectName("NavigationButton")

        nav_layout.addWidget(self.history_nav_button)
        nav_layout.addWidget(self.search_nav_button)
        nav_layout.addStretch()
        nav_layout.addWidget(self.settings_button)

        # --------------------------------------------------
        # Панель истории чатов
        # --------------------------------------------------

        self.history_panel = QWidget()
        self.history_panel.setObjectName("HistoryPanel")
        self.history_panel.setMinimumWidth(180)

        sidebar_layout = QVBoxLayout(self.history_panel)
        sidebar_layout.setContentsMargins(12, 12, 12, 12)
        sidebar_layout.setSpacing(9)

        sidebar_title = QLabel("История чатов")
        sidebar_title.setObjectName("SidebarTitle")
        sidebar_layout.addWidget(sidebar_title)

        self.new_chat_button = QPushButton("＋ Новый чат")
        self.new_chat_button.setObjectName("NewChatButton")
        sidebar_layout.addWidget(self.new_chat_button)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText(
            "Поиск по чатам и сообщениям..."
        )
        self.search_input.hide()

        sidebar_layout.addWidget(self.search_input)

        self.chat_list = QListWidget()
        self.chat_list.setSpacing(3)

        sidebar_layout.addWidget(self.chat_list, 1)

        self.restore_button = QPushButton("Restore")
        self.restore_button.setObjectName("RestoreButton")
        self.restore_button.setToolTip(
            "Импортировать резервную копию как новый чат"
        )

        sidebar_layout.addWidget(self.restore_button)

        # --------------------------------------------------
        # Основная область чата
        # --------------------------------------------------

        chat_panel = QWidget()
        chat_panel.setObjectName("ChatPanel")

        chat_layout = QVBoxLayout(chat_panel)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(0)

        # Заголовок текущего чата

        chat_header = QWidget()
        chat_header.setObjectName("ChatHeader")

        header_layout = QHBoxLayout(chat_header)
        header_layout.setContentsMargins(10, 4, 10, 4)

        header_layout.addStretch()

        self.chat_title_button = QPushButton("Новый чат")
        self.chat_title_button.setObjectName("ChatTitleButton")
        self.chat_title_button.setFlat(True)
        self.chat_title_button.setToolTip(
            "Нажмите, чтобы изменить название чата"
        )

        header_layout.addWidget(self.chat_title_button)

        header_layout.addStretch()

        chat_layout.addWidget(chat_header)

        # Окно сообщений

        self.messages = MessageListView()
        self.messages.setObjectName("MessagesView")

        chat_layout.addWidget(self.messages, 1)

        # Поле ввода

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(10, 8, 10, 8)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(
            "Введите сообщение..."
        )

        input_layout.addWidget(self.input_field)

        self.thinking_checkbox = QCheckBox("Thinking")
        self.thinking_checkbox.setChecked(
            bool(self.settings_service.get("thinking_enabled"))
        )

        self.thinking_checkbox.toggled.connect(
            self.on_thinking_toggled
        )

        self.thinking_checkbox.setToolTip(
            "Включает или отключает режим рассуждений модели."
        )

        input_layout.addWidget(self.thinking_checkbox)

        self.send_button = QPushButton("Отправить")
        input_layout.addWidget(self.send_button)

        chat_layout.addLayout(input_layout)

        # Голосовое управление

        voice_layout = QHBoxLayout()
        voice_layout.setContentsMargins(10, 0, 10, 10)

        self.record_button = QPushButton("🎙 Начать запись")
        self.cancel_button = QPushButton("Отменить запись")
        self.skip_button = QPushButton("Пропустить ответ")

        voice_layout.addWidget(self.record_button)
        voice_layout.addWidget(self.cancel_button)
        voice_layout.addWidget(self.skip_button)

        chat_layout.addLayout(voice_layout)

        # --------------------------------------------------
        # Общий разделитель
        # --------------------------------------------------

        splitter.addWidget(self.nav_rail)
        splitter.addWidget(self.history_panel)
        splitter.addWidget(chat_panel)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 0)
        splitter.setStretchFactor(2, 1)

        splitter.setSizes([72, 260, 768])

        main_layout.addWidget(splitter)
        
        # Контроллер настроек
        self.settings_controller = SettingsController(
            parent=self,
            settings_service=self.settings_service,
            engine_configuration_service=context.engine_configuration_service,
            hotkey_controller=self.hotkey_controller,
            message_view=self.messages,
            status_bar=self.statusBar(),
        )

        self.history_controller = ChatHistoryController(
            chat_service=self.chat_service,
            chat_list=self.chat_list,
            history_nav_button=self.history_nav_button,
            search_nav_button=self.search_nav_button,
            search_input=self.search_input,
            current_chat_id_provider=lambda: self.current_chat_id,
            on_chat_selected=self.on_chat_selected,
            on_chat_menu=self.show_chat_menu,
        )
        
        self.message_controller = MessageController(
            chat_service=self.chat_service,
            conversation_service=self.conversation_service,
            message_view=self.messages,
            dialogs=MessageDialogs(self),
            current_chat_id_provider=lambda: self.current_chat_id,
            is_busy_provider=lambda: self.busy or self.recording,
            on_chat_updated=self.update_chat_title,
            on_regenerate=self.regenerate_answer,
            status_bar=self.statusBar(),
        )

        # --------------------------------------------------
        # Подключение кнопок
        # --------------------------------------------------

        self.send_button.clicked.connect(self.send_text)
        self.input_field.returnPressed.connect(self.send_text)

        self.record_button.clicked.connect(self.toggle_recording)
        self.cancel_button.clicked.connect(self.cancel_recording)
        self.skip_button.clicked.connect(self.skip_response)

        self.new_chat_button.clicked.connect(self.new_chat)

        self.restore_button.clicked.connect(self.restore_chat)

        self.settings_button.clicked.connect(
            self.settings_controller.open_dialog
        )

        self.chat_title_button.clicked.connect(
            self.rename_current_chat
        )

        self.settings_controller.apply_theme()
        
        # Начальное состояние
        self.cancel_button.setEnabled(False)
        self.skip_button.setEnabled(False)

        self.statusBar().showMessage("Запуск приложения...")

        # Восстанавливаем историю
        self.initialize_history()


    # --------------------------------------------------
# История чатов
# --------------------------------------------------

    def initialize_history(self):

        self.statusBar().showMessage("Готов к работе.")

        chats = self.chat_service.get_chats()

        if not chats:
            chat = self.conversation_service.create_chat()
            self.history_controller.refresh_chat_list(chat["id"])
            self.load_chat(chat["id"])
            return

        active_chat = self.chat_service.get_active_chat()

        if active_chat is None:
            active_chat = chats[-1]

        self.history_controller.refresh_chat_list(
            active_chat["id"]
        )
        
        self.load_chat(active_chat["id"])

    def update_chat_title(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
                return

        if chat_id == self.current_chat_id:
            self.chat_title_button.setText(chat["title"])

        self.history_controller.update_chat_title(
            chat_id,
            chat["title"],
        )

    def on_title_generated(self, chat_id, title):

        logger.info(
            "Создано название диалога: %s",
            title
        )

        self.update_chat_title(chat_id)

    def load_chat(self, chat_id):

        chat = self.conversation_service.select_chat(chat_id)

        if chat is None:
            return

        self.current_chat_id = chat_id

        self.chat_title_button.setText(chat["title"])
        self.chat_title_button.setEnabled(True)

        self.messages.set_messages(chat["messages"])

        self.history_controller.update_selection()

    def on_chat_selected(self, current, previous):

        if current is None:
            return

        if self.busy or self.recording:
            return

        chat_id = current.data(Qt.ItemDataRole.UserRole)

        if chat_id:
            self.load_chat(chat_id)

    # --------------------------------------------------
    # Меню чата
    # --------------------------------------------------

    def show_chat_menu(self, chat_id, position):

        action = self.chat_dialogs.show_chat_menu(position)

        if action == "rename":
            self.rename_chat(chat_id)

        elif action == "backup":
            self.export_chat(chat_id)

        elif action == "delete":
            self.delete_chat_from_history(chat_id)


    def rename_current_chat(self):

        if self.current_chat_id is None:
            return

        self.rename_chat(self.current_chat_id)


    def rename_chat(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        title = self.chat_dialogs.request_chat_title(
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
                self.chat_dialogs.show_warning(
                    "Ошибка",
                    "Не удалось изменить название чата.",
                )
                return

        except Exception as exc:

            self.chat_dialogs.show_warning(
                "Ошибка",
                str(exc),
            )
            return

        self.update_chat_title(chat_id)


    # --------------------------------------------------
    # Backup и Restore
    # --------------------------------------------------

    def export_chat(self, chat_id):

        try:
            suggested_name = (
                self.chat_backup_service.get_suggested_filename(
                    chat_id
                )
            )

        except Exception as exc:

            self.chat_dialogs.show_warning(
                "Ошибка экспорта",
                str(exc),
            )
            return

        file_path = self.chat_dialogs.choose_backup_export_path(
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

            self.chat_dialogs.show_warning(
                "Ошибка экспорта",
                str(exc),
            )
            return

        self.statusBar().showMessage(
            "Резервная копия сохранена."
        )


    def restore_chat(self):

        file_path = (
            self.chat_dialogs.choose_backup_import_path()
        )

        if not file_path:
            return

        try:
            imported_chat = self.chat_backup_service.import_chat(
                file_path
            )

        except Exception as exc:

            self.chat_dialogs.show_warning(
                "Ошибка импорта",
                str(exc),
            )
            return

        # Импорт создаёт новый чат с новыми ID.
        # Выбираем его для контекста LLM.
        self.history_controller.show_history()

        self.history_controller.refresh_chat_list(imported_chat["id"])
        self.load_chat(imported_chat["id"])

        self.statusBar().showMessage(
            "Чат импортирован как новый."
        )

        self.chat_dialogs.show_information(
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

        confirmed = self.chat_dialogs.confirm_delete_chat(
            chat["title"]
        )

        if not confirmed:
            return

        deleted = self.conversation_service.delete_chat(chat_id)

        if not deleted:

            self.chat_dialogs.show_warning(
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
        self.load_chat(active_chat["id"])

        self.statusBar().showMessage(
            "Чат удалён из истории."
        )

    # --------------------------------------------------
    # Запуск рабочего потока
    # --------------------------------------------------

    def start_worker(self, mode, audio=None, text=None):

        # Перед любой новой генерацией восстанавливаем контекст
        # из актуальной истории выбранного чата.
        if mode in ("text", "voice"):

            try:
                self.conversation_service.prepare_generation(
                    chat_id=self.current_chat_id,
                    pending_user_text=text if mode == "text" else None,
                )

            except Exception as exc:

                logger.exception(
                    "Не удалось подготовить контекст диалога"
                )

                self.statusBar().showMessage(
                    f"Ошибка подготовки диалога: {exc}"
                )

                return

        self.busy = True
        self.update_controls()

        self.worker_controller.start(
            mode=mode,
            audio=audio,
            text=text,
            status_callback=self.statusBar().showMessage,
            transcript_callback=self.on_transcript,
            assistant_started_callback=self.on_assistant_started,
            token_callback=self.on_token,
            answer_completed_callback=self.on_answer_completed,
            error_callback=self.on_error,
            finished_callback=self.on_worker_finished,
            title_callback=self.on_title_generated,
            recording_prepared_callback=self.on_recording_prepared,
            chat_id=self.current_chat_id,
            thinking=(
                self.thinking_checkbox.isChecked()
                if mode in ("text", "voice")
                else None
            ),
        )

    def on_recording_prepared(self):
        self.recording_prepared = True

    # --------------------------------------------------
    # Сохранение сообщений
    # --------------------------------------------------

    def save_user_message(self, text):

        if self.current_chat_id is None:
            return None

        message = self.conversation_service.add_user_message(
            self.current_chat_id,
            text,
        )

        if message is None:
            self.statusBar().showMessage(
                "Не удалось сохранить сообщение."
            )
            return None

        self.messages.add_message(message)

        self.update_chat_title(self.current_chat_id)

        return message

    def on_answer_completed(self, answer):

        if self.current_chat_id is None:
            return

        message = self.conversation_service.add_assistant_message(
            self.current_chat_id,
            answer,
        )

        if message is None:
            logger.error(
                "Не удалось сохранить ответ ассистента."
            )
            return

        chat = self.chat_service.get_chat(
            self.current_chat_id
        )

        if chat is not None:
            self.messages.set_messages(chat["messages"])

    # --------------------------------------------------
    # Отправка текста
    # --------------------------------------------------

    def send_text(self):

        if self.busy or self.recording:
            return

        text = self.input_field.text().strip()

        if not text:
            return

        self.input_field.clear()

        self.save_user_message(text)

        self.start_worker(
            mode="text",
            text=text
        )

    # --------------------------------------------------
    # Запись с микрофона
    # --------------------------------------------------

    def check_recording_silence(self):

        if not self.recording:
            self.silence_timer.stop()
            return

        silence_duration = self.recording_service.get_silence_duration()

        if silence_duration is not None and silence_duration >= 2.0:

            self.silence_timer.stop()

            self.statusBar().showMessage(
                "Обнаружена тишина. Завершаю запись..."
            )

            self.finish_recording()

    def toggle_recording(self):

        if self.busy:
            return

        if not self.recording:

            self.pending_recording_start = True
            self.recording_prepared = False

            self.statusBar().showMessage(
                "Подготавливаю микрофон..."
            )

            self.start_worker(
                mode="prepare_recording"
            )

        else:
            self.finish_recording()

    def finish_recording(self):

        try:
            self.silence_timer.stop()

            audio = self.recording_service.stop_recording()

            logger.info("Пользователь завершил запись")

            self.recording = False

            self.record_button.setText("🎙 Начать запись")

            if audio is None:

                self.update_controls()

                self.statusBar().showMessage(
                    "Запись слишком короткая или пустая."
                )

                return

            if self.busy:
                self.pending_voice_audio = audio

                self.statusBar().showMessage(
                "Запись принята. Ожидаю завершения предыдущего ответа..."
                )

                return

            self.start_worker(
                mode="voice",
                audio=audio
            )

        except Exception as exc:

            logger.exception("Ошибка обработки записи в интерфейсе")

            self.recording = False

            self.record_button.setText("🎙 Начать запись")

            self.update_controls()

            self.statusBar().showMessage(
                f"Ошибка обработки записи: {exc}"
            )

    def cancel_recording(self):

        logger.info("Пользователь отменил запись")

        if not self.recording:
            return

        self.silence_timer.stop()

        self.recording_service.cancel_recording()

        self.recording = False

        self.record_button.setText("🎙 Начать запись")

        self.update_controls()

        self.statusBar().showMessage(
            "Запись отменена."
        )

    def cancel_current_action(self):

        logger.info("Получена команда отмены текущего действия")

        if self.recording:
            self.cancel_recording()

        elif self.busy:
            self.skip_response()


    # --------------------------------------------------
    # Обработка ответа
    # --------------------------------------------------

    def on_transcript(self, text):

        if self.current_chat_id is None:
            return

        chat = self.chat_service.get_chat(
            self.current_chat_id
        )

        if chat is not None:
            self.messages.set_messages(chat["messages"])

    def on_assistant_started(self):

        self.messages.begin_streaming_message()

        self.skip_button.setEnabled(True)

    def on_token(self, token):

        self.messages.append_streaming_text(token)
        
    def regenerate_answer(self, user_text):

        if self.busy or self.recording:
            return

        self.start_worker(
            mode="text",
            text=user_text,
        )

    def skip_response(self):

        logger.info("Пользователь запросил остановку ответа")

        if not self.busy or not self.skip_button.isEnabled():
            return

        self.assistant_service.cancel_response()

        self.skip_button.setEnabled(False)

        self.statusBar().showMessage(
            "Останавливаю ответ..."
        )

    # --------------------------------------------------
    # Ошибки и завершение
    # --------------------------------------------------

    def on_error(self, message):

        logger.error(
            "Рабочий поток сообщил об ошибке: %s",
            message,
        )

        self.messages.cancel_streaming_message()

        self.statusBar().showMessage(
            f"Ошибка: {message}"
        )

    def on_worker_finished(self):

        logger.info("Рабочий поток завершён")

        self.busy = False

        self.messages.cancel_streaming_message()

        # Запускаем микрофон только после успешной подготовки движков.
        if self.pending_recording_start:

            self.pending_recording_start = False

            if self.recording_prepared:

                self.recording_prepared = False

                try:
                    self.recording_service.start_recording()

                    logger.info("Пользователь начал запись")

                    self.recording = True
                    self.silence_timer.start()

                    self.record_button.setText("Остановить запись")
                    self.update_controls()

                    self.statusBar().showMessage(
                        "Слушаю... Говорите."
                    )

                except Exception as exc:

                    logger.exception("Не удалось начать запись")

                    self.update_controls()

                    self.statusBar().showMessage(
                        f"Ошибка записи: {exc}"
                    )

            else:
                self.recording_prepared = False
                self.update_controls()

            return

        if self.pending_voice_audio is not None:

            audio = self.pending_voice_audio
            self.pending_voice_audio = None

            self.start_worker(
                mode="voice",
                audio=audio
            )

            return

        self.update_controls()

    def update_controls(self):
        
        ready = not self.busy and not self.recording
                
        self.chat_list.setEnabled(ready)
        self.new_chat_button.setEnabled(ready)
        self.restore_button.setEnabled(ready)
        self.search_input.setEnabled(ready)
        self.thinking_checkbox.setEnabled(ready)

        self.send_button.setEnabled(ready)
        self.input_field.setEnabled(ready)
        
        self.chat_title_button.setEnabled(
            ready and self.current_chat_id is not None
        )

        self.record_button.setEnabled(not self.busy)
        self.cancel_button.setEnabled(self.recording)

        if not self.busy:
            self.skip_button.setEnabled(False)
            
        self.messages.set_actions_enabled(ready)

    # --------------------------------------------------
    # Новый диалог
    # --------------------------------------------------

    def new_chat(self):

        if self.busy or self.recording:
            return

        self.history_controller.show_history()

        chat = self.conversation_service.create_chat()

        self.history_controller.refresh_chat_list(chat["id"])
        self.load_chat(chat["id"])

        self.statusBar().showMessage(
            "Начат новый диалог."
        )

    # --------------------------------------------------
    # Закрытие приложения
    # --------------------------------------------------

    def closeEvent(self, event):

        logger.info("Начинается закрытие приложения")

        # Отключаем горячие клавиши
        self.hotkey_controller.close()

        # Останавливаем таймеры
        self.silence_timer.stop()

        # Отменяем активную запись
        if self.recording:
            try:
                self.recording_service.cancel_recording()

            except Exception:
                logger.exception(
                    "Ошибка остановки записи при закрытии приложения"
                )

            self.recording = False

        # Останавливаем рабочий поток
        try:
            self.worker_controller.shutdown()

        except Exception:
            logger.exception(
                "Ошибка завершения рабочего потока"
            )

        # Освобождаем ресурсы записи.
        try:
            self.recording_service.shutdown()

        except Exception:
            logger.exception(
                "Ошибка освобождения ресурсов записи"
            )

        # Останавливаем EngineManager и выгружаем модели.
        try:
            self.engine_manager.shutdown()

        except Exception:
            logger.exception(
                "Ошибка остановки EngineManager"
            )

        logger.info("Приложение закрывается")

        event.accept()

    def on_thinking_toggled(self, enabled: bool):
        try:
            self.settings_service.update_settings({
                "thinking_enabled": enabled,
            })

        except Exception as exc:
            logger.exception(
                "Не удалось сохранить настройку Thinking"
            )

            self.statusBar().showMessage(
                f"Не удалось сохранить настройку Thinking: {exc}"
            )

            self.thinking_checkbox.blockSignals(True)
            self.thinking_checkbox.setChecked(
                bool(self.settings_service.get("thinking_enabled"))
            )
            self.thinking_checkbox.blockSignals(False)
