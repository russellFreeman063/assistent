import logging


from shiboken6 import isValid

from PySide6.QtCore import QTimer, Qt, QSize
from PySide6.QtGui import QTextCursor, QFont, QColor, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QLineEdit,
    QInputDialog,
    QMessageBox,
    QMenu,
    QDialog,
)

from ui.chat_components import ChatListRow
from ui.theme import build_stylesheet
from ui.settings_dialog import SettingsDialog
from ui.assistant_worker_controller import AssistantWorkerController
from ui.hotkey_controller import HotkeyController


logger = logging.getLogger("voice_assistant.app")


class AssistantWindow(QMainWindow):

    def __init__(self, context):
        super().__init__()

        self.setWindowTitle("Локальный голосовой помощник")
        self.resize(1100, 700)
        self.setMinimumSize(800, 500)

        self.chat_backup_service = context.chat_backup_service

        self.search_mode = False
        self.chat_rows = {}

        # Прикладные сервисы
        self.assistant_service = context.assistant_service
        self.recording_service = context.recording_service
        self.chat_service = context.chat_service
        self.conversation_service = context.conversation_service

        # Состояние интерфейса
        self.current_chat_id = None
        self.settings_service = context.settings_service

        self.worker_controller = AssistantWorkerController(
            service=self.assistant_service,
            conversation_service=self.conversation_service,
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
        self.busy = False

        self.pending_voice_audio = None

        self.silence_timer = QTimer(self)
        self.silence_timer.setInterval(100)
        self.silence_timer.timeout.connect(
            self.check_recording_silence
        )

        self.interruption_timer = QTimer(self)
        self.interruption_timer.setInterval(100)
        self.interruption_timer.timeout.connect(
        self.check_interruption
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

        self.messages = QTextEdit()
        self.messages.setObjectName("MessagesView")
        self.messages.setReadOnly(True)
        self.messages.setPlaceholderText(
            "Здесь будет история переписки..."
        )

        chat_layout.addWidget(self.messages, 1)

        # Поле ввода

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(10, 8, 10, 8)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(
            "Введите сообщение..."
        )

        input_layout.addWidget(self.input_field)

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

        # --------------------------------------------------
        # Подключение кнопок
        # --------------------------------------------------

        self.send_button.clicked.connect(self.send_text)
        self.input_field.returnPressed.connect(self.send_text)

        self.record_button.clicked.connect(self.toggle_recording)
        self.cancel_button.clicked.connect(self.cancel_recording)
        self.skip_button.clicked.connect(self.skip_response)

        self.new_chat_button.clicked.connect(self.new_chat)

        self.chat_list.currentItemChanged.connect(
            self.on_chat_selected
        )

        self.history_nav_button.clicked.connect(self.show_history)
        self.search_nav_button.clicked.connect(self.toggle_search)

        self.search_input.textChanged.connect(
            self.perform_search
        )

        self.restore_button.clicked.connect(self.restore_chat)

        self.settings_button.clicked.connect(self.open_settings)

        self.chat_title_button.clicked.connect(
            self.rename_current_chat
        )

        self.apply_theme()
        
        # Начальное состояние
        self.cancel_button.setEnabled(False)
        self.skip_button.setEnabled(False)

        self.statusBar().showMessage("Запуск приложения...")

        # Восстанавливаем историю
        self.initialize_history()

        # Загружаем модели в отдельном потоке
        self.start_worker("load")

    # --------------------------------------------------
# История чатов
# --------------------------------------------------

    def initialize_history(self):

        chats = self.chat_service.get_chats()

        if not chats:
            chat = self.conversation_service.create_chat()
            self.refresh_chat_list(chat["id"])
            self.load_chat(chat["id"])
            return

        active_chat = self.chat_service.get_active_chat()

        if active_chat is None:
            active_chat = chats[-1]

        self.refresh_chat_list(active_chat["id"])
        self.load_chat(active_chat["id"])


    def refresh_chat_list(self, selected_id=None):

        if selected_id is None:
            selected_id = self.current_chat_id

        self.chat_list.blockSignals(True)

        # Сначала освобождаем ссылки на старые виджеты.
        self.chat_rows.clear()

        # Затем удаляем старые элементы списка.
        self.chat_list.clear()

        selected_item = None

        # В интерфейсе новые чаты находятся сверху.
        chats = reversed(self.chat_service.get_chats())

        for chat in chats:

            chat_id = chat["id"]

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, chat_id)
            item.setSizeHint(QSize(200, 42))

            self.chat_list.addItem(item)

            row = ChatListRow(
                title=chat["title"],
                on_select=lambda checked=False, item=item: (
                self.chat_list.setCurrentItem(item)
            ),
                on_menu=lambda position, chat_id=chat_id: (
                    self.show_chat_menu(chat_id, position)
                ),
            )

            self.chat_list.setItemWidget(item, row)
            self.chat_rows[chat_id] = row

            if chat_id == selected_id:
                selected_item = item

        if selected_item is not None:
            self.chat_list.setCurrentItem(selected_item)

        self.chat_list.blockSignals(False)

        self.update_chat_row_selection()


    def update_chat_row_selection(self):

        for chat_id, row in self.chat_rows.items():

            # Проверяем, существует ли ещё C++-объект Qt.
            if not isValid(row):
                continue

            row.set_selected(
                chat_id == self.current_chat_id
            )


    def refresh_sidebar(self):

        if self.search_mode and self.search_input.text().strip():
            self.perform_search()
        else:
            self.refresh_chat_list(self.current_chat_id)


    def update_chat_title(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        row = self.chat_rows.get(chat_id)

        if row is not None:
            row.set_title(chat["title"])

        if chat_id == self.current_chat_id:
            self.chat_title_button.setText(chat["title"])

        self.refresh_sidebar()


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

        self.messages.clear()

        for message in chat["messages"]:

            role = message.get("role")
            content = message.get("content", "")

            if role == "user":
                self.messages.append(f"Вы: {content}")

            elif role == "assistant":
                self.messages.append(f"Ассистент: {content}")

        cursor = self.messages.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.messages.setTextCursor(cursor)

        self.update_chat_row_selection()


    def on_chat_selected(self, current, previous):

        if current is None:
            return

        if self.busy or self.recording:
            return

        chat_id = current.data(Qt.ItemDataRole.UserRole)

        if chat_id:
            self.load_chat(chat_id)

    # --------------------------------------------------
    # Поиск
    # --------------------------------------------------

    def show_history(self):

        self.search_mode = False

        self.search_input.clear()
        self.search_input.hide()

        self.history_nav_button.setChecked(True)
        self.search_nav_button.setChecked(False)

        self.refresh_chat_list(self.current_chat_id)


    def toggle_search(self):

        if self.search_mode:
            self.show_history()
            return

        self.search_mode = True

        self.search_input.show()
        self.search_input.clear()
        self.search_input.setFocus()

        self.history_nav_button.setChecked(False)
        self.search_nav_button.setChecked(True)

        self.refresh_chat_list(self.current_chat_id)


    def perform_search(self):

        if not self.search_mode:
            return

        query = self.search_input.text().strip()

        if not query:
            self.refresh_chat_list(self.current_chat_id)
            return

        response = self.chat_service.search_chats(
            query,
            search_titles=True,
            search_messages=True,
            limit=50,
            offset=0,
        )

        self.chat_list.blockSignals(True)

        # В режиме поиска используются обычные элементы списка,
        # а не ChatListRow. Старые ссылки нужно удалить.
        self.chat_rows.clear()
        self.chat_list.clear()

        selected_item = None

        # Новые чаты отображаем первыми.
        for result in reversed(response["results"]):

            chat = result["chat"]

            for match in result["matches"]:

                if match["field"] == "title":
                    match_label = "Название"

                elif match["role"] == "user":
                    match_label = "Вы"

                else:
                    match_label = "Ассистент"

                item = QListWidgetItem(
                    f'{chat["title"]}\n'
                    f'{match_label}: {match["snippet"]}'
                )

                item.setSizeHint(QSize(220, 58))
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    chat["id"]
                )

                item.setData(
                    Qt.ItemDataRole.UserRole + 1,
                    match["message_id"]
                )

                self.chat_list.addItem(item)

                if chat["id"] == self.current_chat_id:
                    if selected_item is None:
                        selected_item = item

        if selected_item is not None:
            self.chat_list.setCurrentItem(selected_item)

        self.chat_list.blockSignals(False)

    # --------------------------------------------------
    # Меню чата
    # --------------------------------------------------

    def show_chat_menu(self, chat_id, position):

        menu = QMenu(self)

        app = QApplication.instance()
        menu.setPalette(app.palette())
        menu.setStyleSheet(app.styleSheet())

        rename_action = menu.addAction("Редактировать название")
        backup_action = menu.addAction("Сделать backup")

        menu.addSeparator()

        delete_action = menu.addAction("Удалить из истории")

        selected_action = menu.exec(position)

        if selected_action == rename_action:
            self.rename_chat(chat_id)

        elif selected_action == backup_action:
            self.export_chat(chat_id)

        elif selected_action == delete_action:
            self.delete_chat_from_history(chat_id)


    def rename_current_chat(self):

        if self.current_chat_id is None:
            return

        self.rename_chat(self.current_chat_id)


    def rename_chat(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        dialog = QInputDialog(self)
        dialog.setWindowTitle("Название чата")
        dialog.setLabelText("Новое название:")
        dialog.setInputMode(
            QInputDialog.InputMode.TextInput
        )
        dialog.setTextValue(chat["title"])

        app = QApplication.instance()

        dialog.setPalette(app.palette())
        dialog.setStyleSheet(app.styleSheet())

        dialog.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        title = dialog.textValue()

        try:
            renamed = self.chat_service.rename_chat(
                chat_id,
                title,
            )

            if not renamed:
                QMessageBox.warning(
                    self,
                    "Ошибка",
                    "Не удалось изменить название чата.",
                )
                return

        except Exception as exc:
            QMessageBox.warning(
                self,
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
            QMessageBox.warning(
                self,
                "Ошибка",
                str(exc),
            )
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Создать резервную копию",
            suggested_name,
            "Резервные копии чата (*.chatbackup.json)",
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
            QMessageBox.warning(
                self,
                "Ошибка экспорта",
                str(exc),
            )
            return

        self.statusBar().showMessage(
            "Резервная копия сохранена."
        )


    def restore_chat(self):

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Импортировать чат",
            "",
            "Резервные копии чата (*.chatbackup.json)",
        )

        if not file_path:
            return

        try:
            imported_chat = self.chat_backup_service.import_chat(
                file_path
            )

        except Exception as exc:
            QMessageBox.warning(
                self,
                "Ошибка импорта",
                str(exc),
            )
            return

        # Импортированный чат имеет новые ID.
        # ChatBackupService уже создал его как отдельную запись.
        # Теперь выбираем его для контекста LLM.
        self.show_history()

        self.refresh_chat_list(imported_chat["id"])
        self.load_chat(imported_chat["id"])

        self.statusBar().showMessage(
            "Чат импортирован как новый."
        )

        QMessageBox.information(
            self,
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

        answer = QMessageBox.question(
            self,
            "Удаление чата",
            f'Удалить чат «{chat["title"]}» из истории?',
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        deleted = self.conversation_service.delete_chat(chat_id)

        if not deleted:
            QMessageBox.warning(
                self,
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

        if self.search_mode:
            self.show_history()

        self.refresh_chat_list(active_chat["id"])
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
            chat_id=self.current_chat_id,
        )

    # --------------------------------------------------
    # Сохранение сообщений
    # --------------------------------------------------

    def save_user_message(self, text):

        if self.current_chat_id is None:
            return

        self.conversation_service.add_user_message(
            self.current_chat_id,
            text
        )

        self.update_chat_title(self.current_chat_id)

    def on_answer_completed(self, answer):

        if self.current_chat_id is None:
            return

        self.conversation_service.add_assistant_message(
            self.current_chat_id,
            answer
        )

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

        self.messages.append(f"Вы: {text}")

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

    def check_interruption(self):

        if not self.busy:
            self.interruption_timer.stop()
            return

        if not self.recording_service.has_interruption():
            return

        self.interruption_timer.stop()

        self.assistant_service.cancel_response()

        # Микрофонный поток оставляем открытым.
        self.recording = True

        self.record_button.setText("🎙 Запись...")

        self.update_controls()

        self.silence_timer.start()

        self.statusBar().showMessage(
            "Голос обнаружен. Слушаю..."
        )

    def toggle_recording(self):

        if self.busy:
            return

        if not self.recording:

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

                self.statusBar().showMessage(
                    f"Ошибка записи: {exc}"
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

        self.messages.append(f"Вы: {text}")

    def on_assistant_started(self):

        self.messages.append("Ассистент:")

        cursor = self.messages.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        self.messages.setTextCursor(cursor)

        self.skip_button.setEnabled(True)

        self.interruption_timer.start()

    def on_token(self, token):

        cursor = self.messages.textCursor()

        cursor.movePosition(
            QTextCursor.MoveOperation.End
        )

        cursor.insertText(token)

        self.messages.setTextCursor(cursor)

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

        logger.error("Рабочий поток сообщил об ошибке: %s", message)

        self.messages.append(
            f"Ошибка: {message}"
        )

        self.statusBar().showMessage(
            "Произошла ошибка."
        )

    def on_worker_finished(self):

        logger.info("Рабочий поток завершён")

        self.interruption_timer.stop()

        self.busy = False
        self.skip_button.setEnabled(False)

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

        self.send_button.setEnabled(ready)
        self.input_field.setEnabled(ready)

        self.chat_list.setEnabled(ready)
        self.new_chat_button.setEnabled(ready)
        self.restore_button.setEnabled(ready)
        self.search_input.setEnabled(ready)

        self.chat_title_button.setEnabled(
            ready and self.current_chat_id is not None
        )

        self.record_button.setEnabled(not self.busy)
        self.cancel_button.setEnabled(self.recording)

        if not self.busy:
            self.skip_button.setEnabled(False)


    # --------------------------------------------------
    # Настройки
    # --------------------------------------------------

    def open_settings(self):

        logger.info("Открытие окна настроек")

        dialog = SettingsDialog(
            self.settings_service,
            self,
        )

        app = QApplication.instance()

        dialog.setPalette(app.palette())
        dialog.setStyleSheet(app.styleSheet())
        dialog.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True
        )

        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            self.save_settings(
                *dialog.get_values(),
                dialog,
            )

    def save_settings(
        self,
        hotkey,
        cancel_hotkey,
        sounds_enabled,
        diagnostics_enabled,
        theme,
        font_size,
        dialog,
    ):

        old_hotkey = self.settings_service.get("hotkey")
        old_cancel_hotkey = self.settings_service.get("cancel_hotkey")

        # Сначала применяем новые горячие клавиши.
        try:
            self.hotkey_controller.update_hotkeys(
                primary_hotkey=hotkey,
                cancel_hotkey=cancel_hotkey,
            )

        except Exception as exc:

            logger.exception(
                "Не удалось изменить горячие клавиши"
            )

            self.statusBar().showMessage(
                f"Не удалось изменить горячие клавиши: {exc}"
            )

            return

        # Сохраняем все настройки.
        try:
            self.settings_service.update_settings({
                "hotkey": hotkey,
                "cancel_hotkey": cancel_hotkey,
                "sounds_enabled": sounds_enabled,
                "diagnostics_enabled": diagnostics_enabled,
                "theme": theme,
                "font_size": font_size,
            })

        except Exception as exc:

            logger.exception(
                "Не удалось сохранить настройки"
            )

            # Возвращаем прежние горячие клавиши.
            try:
                self.hotkey_controller.update_hotkeys(
                    primary_hotkey=old_hotkey,
                    cancel_hotkey=old_cancel_hotkey,
                )

            except Exception:
                logger.exception(
                    "Не удалось восстановить прежние горячие клавиши"
                )

            self.statusBar().showMessage(
                f"Не удалось сохранить настройки: {exc}"
            )

            return

        self.apply_theme(theme, font_size)

        logger.info("Настройки успешно сохранены")

        dialog.accept()

        self.statusBar().showMessage(
            "Настройки сохранены."
        )


    def apply_theme(self, theme=None, font_size=None):

        app = QApplication.instance()

        if theme is None:
            theme = self.settings_service.get("theme")

        if font_size is None:
            font_size = self.settings_service.get("font_size")

        if theme not in ("dark", "light"):
            theme = "dark"

        try:
            font_size = int(font_size)
        except (TypeError, ValueError):
            font_size = 14

        font_size = max(11, min(font_size, 22))

        if theme == "dark":
            colors = {
                "window": "#1e1f22",
                "panel": "#313338",
                "input": "#383a40",
                "button": "#404249",
                "text": "#f2f3f5",
                "muted": "#b5bac1",
                "accent": "#5865f2",
            }
        else:
            colors = {
                "window": "#f5f6f8",
                "panel": "#ffffff",
                "input": "#ffffff",
                "button": "#e3e5e8",
                "text": "#25272c",
                "muted": "#626a73",
                "accent": "#5865f2",
            }

        # Общая палитра Qt для всех окон и диалогов.
        palette = QPalette()

        palette.setColor(
            QPalette.ColorRole.Window,
            QColor(colors["window"])
        )

        palette.setColor(
            QPalette.ColorRole.WindowText,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Base,
            QColor(colors["input"])
        )

        palette.setColor(
            QPalette.ColorRole.AlternateBase,
            QColor(colors["panel"])
        )

        palette.setColor(
            QPalette.ColorRole.Text,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Button,
            QColor(colors["button"])
        )

        palette.setColor(
            QPalette.ColorRole.ButtonText,
            QColor(colors["text"])
        )

        palette.setColor(
            QPalette.ColorRole.Highlight,
            QColor(colors["accent"])
        )

        palette.setColor(
            QPalette.ColorRole.HighlightedText,
            QColor("#ffffff")
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipBase,
            QColor(colors["panel"])
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipText,
            QColor(colors["text"])
        )

        app.setStyle("Fusion")
        app.setPalette(palette)

        # Дополнительно применяем QSS.
        stylesheet = build_stylesheet(
            theme=theme,
            font_size=font_size,
        )

        app.setStyleSheet(stylesheet)

        # Общий размер шрифта.
        font = QFont("Segoe UI")
        font.setPointSize(font_size)

        app.setFont(font)
        self.messages.setFont(font)

    # --------------------------------------------------
    # Новый диалог
    # --------------------------------------------------

    def new_chat(self):

        if self.busy or self.recording:
            return

        self.show_history()

        chat = self.conversation_service.create_chat()

        self.refresh_chat_list(chat["id"])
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
        self.interruption_timer.stop()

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

        logger.info("Приложение закрывается")

        event.accept()
