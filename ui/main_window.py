import logging

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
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
)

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

        # Основной контейнер
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)

        # Левая панель
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)

        sidebar_layout.addWidget(QLabel("История"))

        self.chat_list = QListWidget()
        sidebar_layout.addWidget(self.chat_list)

        self.new_chat_button = QPushButton("Новый диалог")
        sidebar_layout.addWidget(self.new_chat_button)

        self.settings_button = QPushButton("Настройки")
        sidebar_layout.addWidget(self.settings_button)

        sidebar.setMinimumWidth(200)
        sidebar.setMaximumWidth(280)

        # Правая панель
        chat_panel = QWidget()
        chat_layout = QVBoxLayout(chat_panel)

        self.messages = QTextEdit()
        self.messages.setReadOnly(True)
        self.messages.setPlaceholderText(
            "Здесь будет история переписки..."
        )

        chat_layout.addWidget(self.messages)

        # Поле ввода
        input_layout = QHBoxLayout()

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

        self.record_button = QPushButton("🎙 Начать запись")
        self.cancel_button = QPushButton("Отменить запись")
        self.skip_button = QPushButton("Пропустить ответ")

        voice_layout.addWidget(self.record_button)
        voice_layout.addWidget(self.cancel_button)
        voice_layout.addWidget(self.skip_button)

        chat_layout.addLayout(voice_layout)

        # Разделение панелей
        splitter = QSplitter(Qt.Orientation.Horizontal)

        splitter.addWidget(sidebar)
        splitter.addWidget(chat_panel)

        splitter.setStretchFactor(1, 1)

        main_layout.addWidget(splitter)

        # Подключение кнопок
        self.send_button.clicked.connect(self.send_text)
        self.input_field.returnPressed.connect(self.send_text)

        self.record_button.clicked.connect(self.toggle_recording)
        self.cancel_button.clicked.connect(self.cancel_recording)
        self.skip_button.clicked.connect(self.skip_response)

        self.new_chat_button.clicked.connect(self.new_chat)

        self.chat_list.currentItemChanged.connect(
            self.on_chat_selected
        )

        self.settings_button.clicked.connect(self.open_settings)

        # Начальное состояние
        self.cancel_button.setEnabled(False)
        self.skip_button.setEnabled(False)

        self.statusBar().showMessage("Запуск приложения...")

        # Восстанавливаем историю
        self.initialize_history()

        # Загружаем модели в отдельном потоке
        self.start_worker("load")

    # --------------------------------------------------
    # Инициализация истории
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

        self.chat_list.blockSignals(True)
        self.chat_list.clear()

        selected_item = None

        for chat in self.chat_service.get_chats():

            item = QListWidgetItem(chat["title"])
            item.setData(Qt.ItemDataRole.UserRole, chat["id"])

            self.chat_list.addItem(item)

            if chat["id"] == selected_id:
                selected_item = item

        if selected_item is not None:
            self.chat_list.setCurrentItem(selected_item)

        self.chat_list.blockSignals(False)

    def update_chat_title(self, chat_id):

        chat = self.chat_service.get_chat(chat_id)

        if chat is None:
            return

        for index in range(self.chat_list.count()):

            item = self.chat_list.item(index)

            if item.data(Qt.ItemDataRole.UserRole) == chat_id:
                item.setText(chat["title"])
                break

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

    def on_chat_selected(self, current, previous):

        if current is None:
            return

        if self.busy or self.recording:
            return

        chat_id = current.data(Qt.ItemDataRole.UserRole)

        if chat_id:
            self.load_chat(chat_id)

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

        self.record_button.setEnabled(not self.busy)
        self.cancel_button.setEnabled(self.recording)

        if not self.busy:
            self.skip_button.setEnabled(False)


    # --------------------------------------------------
    # Настройки
    # --------------------------------------------------

    def open_settings(self):

        dialog = SettingsDialog(self.settings_service, self)

        if dialog.exec():
            self.save_settings(
                *dialog.get_values(),
                dialog
            )

    def save_settings(
        self,
        hotkey,
        cancel_hotkey,
        sounds_enabled,
        diagnostics_enabled,
        dialog,
    ):

        old_hotkey = self.settings_service.get("hotkey")
        old_cancel_hotkey = self.settings_service.get("cancel_hotkey")

        # Сначала применяем новые горячие клавиши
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

        # Затем сохраняем настройки
        try:
            self.settings_service.update_settings({
                "hotkey": hotkey,
                "cancel_hotkey": cancel_hotkey,
                "sounds_enabled": sounds_enabled,
                "diagnostics_enabled": diagnostics_enabled,
            })

        except Exception as exc:

            logger.exception(
                "Не удалось сохранить настройки"
            )

            # Возвращаем прежние горячие клавиши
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

        logger.info("Настройки успешно сохранены")

        dialog.accept()

        self.statusBar().showMessage(
        "   Настройки сохранены."
        )

    # --------------------------------------------------
    # Новый диалог
    # --------------------------------------------------

    def new_chat(self):

        if self.busy or self.recording:
            return

        chat = self.conversation_service.create_chat()

        self.refresh_chat_list(chat["id"])

        self.load_chat(chat["id"])

        self.messages.clear()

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
