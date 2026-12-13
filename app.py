import logging
import sys

from PySide6.QtCore import (
    QTimer,
    Qt,
)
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
from application.services.assistant import AssistantService
from core.history import HistoryStore
from core.llm import LLMEngine
from core.llm.providers.ollama import OllamaProvider
from core.logging_config import set_logging_enabled
from core.settings import SettingsStore
from core.speech.engine import SpeechEngine
from core.speech.vad import SileroVAD
from core.speech.recognizer import FasterWhisperRecognizer
from core.tts.engine import TTSEngine
from core.tts.silero import SileroTTS
from ui.workers.assistant_worker import AssistantWorker
from core.hotkeys import GlobalHotkey
from ui.hotkey_filter import HotkeyEventFilter
from ui.settings_dialog import SettingsDialog
from application.services.recording import RecordingService


logger = logging.getLogger("voice_assistant.app")


class AssistantWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Локальный голосовой помощник")
        self.resize(1100, 700)
        self.setMinimumSize(800, 500)

        # Движки
        self.speech = SpeechEngine(
            recognizer=FasterWhisperRecognizer(),
            vad=SileroVAD(),
        )

        self.llm = LLMEngine(
            provider=OllamaProvider()
        )
        self.tts = TTSEngine(
            synthesizer=SileroTTS()
        )

        # Сервисы
        self.recording_service = RecordingService(
            speech=self.speech
        )

        self.assistant_service = AssistantService(
            speech=self.speech,
            llm=self.llm,
            tts=self.tts,
        )

        self.recording_service = RecordingService(speech=self.speech)

        # Хранилище истории
        self.history = HistoryStore()
        self.current_chat_id = None
        self.settings = SettingsStore()
        set_logging_enabled(self.settings.get("diagnostics_enabled"))
        logging.getLogger("voice_assistant").info("Запуск приложения")

        self.hotkey = GlobalHotkey(
            self.toggle_recording
        )
        self.hotkey.cancel_callback = self.cancel_current_action

        self.hotkey_filter = HotkeyEventFilter(
            self.hotkey
        )

        QApplication.instance().installNativeEventFilter(
            self.hotkey_filter
        )

        try:
            # Основная клавиша записи
            self.hotkey.register_from_settings(
                self.settings.get("hotkey")
            )

            # Клавиша отмены записи и ответа
            self.hotkey.register_cancel(
                self.settings.get("cancel_hotkey")
            )

            print("Обе глобальные горячие клавиши зарегистрированы.")

        except Exception as exc:

            print("ОШИБКА ГОРЯЧИХ КЛАВИШ:", repr(exc))

            self.statusBar().showMessage(
                f"Ошибка горячих клавиш: {exc}"
            )

        self.worker = None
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

        chats = self.history.get_chats()

        if not chats:
            chat = self.history.create_chat()
            self.refresh_chat_list(chat["id"])
            self.load_chat(chat["id"])
            return

        active_id = self.history.data.get("active_chat_id")

        active_chat = self.history.get_chat(active_id)

        if active_chat is None:
            active_chat = chats[-1]

        self.refresh_chat_list(active_chat["id"])
        self.load_chat(active_chat["id"])

    def refresh_chat_list(self, selected_id=None):

        self.chat_list.blockSignals(True)
        self.chat_list.clear()

        selected_item = None

        for chat in self.history.get_chats():

            item = QListWidgetItem(chat["title"])
            item.setData(Qt.ItemDataRole.UserRole, chat["id"])

            self.chat_list.addItem(item)

            if chat["id"] == selected_id:
                selected_item = item

        if selected_item is not None:
            self.chat_list.setCurrentItem(selected_item)

        self.chat_list.blockSignals(False)

    def update_chat_title(self, chat_id):

        chat = self.history.get_chat(chat_id)

        if chat is None:
            return

        for index in range(self.chat_list.count()):

            item = self.chat_list.item(index)

            if item.data(Qt.ItemDataRole.UserRole) == chat_id:
                item.setText(chat["title"])
                break

    def load_chat(self, chat_id):

        chat = self.history.get_chat(chat_id)

        if chat is None:
            return

        self.history.set_active_chat(chat_id)

        self.current_chat_id = chat_id

        self.messages.clear()

        for message in chat["messages"]:

            role = message.get("role")
            content = message.get("content", "")

            if role == "user":
                self.messages.append(f"Вы: {content}")

            elif role == "assistant":
                self.messages.append(f"Ассистент: {content}")

        # Восстанавливаем контекст модели
        self.llm.set_history(chat["messages"])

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

        self.busy = True
        self.update_controls()

        self.worker = AssistantWorker(
            service=self.assistant_service,
            mode=mode,
            audio=audio,
            text=text
        )

        self.worker.status.connect(
            self.statusBar().showMessage
        )

        self.worker.transcript.connect(
            self.on_transcript
        )

        self.worker.assistant_started.connect(
            self.on_assistant_started
        )

        self.worker.token.connect(
            self.on_token
        )

        self.worker.answer_completed.connect(
            self.on_answer_completed
        )

        self.worker.error.connect(
            self.on_error
        )

        self.worker.finished.connect(
            self.on_worker_finished
        )

        self.worker.start()

        logger.info("Запущен рабочий поток. Режим: %s", mode)

    # --------------------------------------------------
    # Сохранение сообщений
    # --------------------------------------------------

    def save_user_message(self, text):

        if self.current_chat_id is None:
            return

        self.history.add_message(
            self.current_chat_id,
            "user",
            text
        )

        self.update_chat_title(self.current_chat_id)

    def on_answer_completed(self, answer):

        if self.current_chat_id is None:
            return

        self.history.add_message(
            self.current_chat_id,
            "assistant",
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

        self.save_user_message(text)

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

        if not self.busy:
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

        self.worker = None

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

        dialog = SettingsDialog(self.settings, self)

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
     dialog
    ):

        old_hotkey = self.settings.get("hotkey")
        old_cancel_hotkey = self.settings.get("cancel_hotkey")
        old_sounds_enabled = self.settings.get("sounds_enabled")
        old_diagnostics_enabled = self.settings.get("diagnostics_enabled")

        # Снимаем обе старые регистрации
        self.hotkey.unregister()

        try:
            # Регистрируем новую основную клавишу
            self.hotkey.register_from_settings(hotkey)

            # Регистрируем новую клавишу отмены
            self.hotkey.register_cancel(cancel_hotkey)

        except Exception as exc:

            logger.exception("Ошибка регистрации новых горячих клавиш")

            # Снимаем частично зарегистрированные новые клавиши
            self.hotkey.unregister()

            # Восстанавливаем обе старые комбинации
            try:
                self.hotkey.register_from_settings(old_hotkey)
                self.hotkey.register_cancel(old_cancel_hotkey)

                logger.info("Старые горячие клавиши успешно восстановлены.")

            except Exception:
                self.hotkey.unregister()
                logger.exception("Не удалось восстановить старые горячие клавиши")

            self.statusBar().showMessage(
                f"Не удалось изменить горячие клавиши: {exc}"
            )

            return

        # Сохраняем настройки после успешной регистрации клавиш
        self.settings.set("hotkey", hotkey)
        self.settings.set("cancel_hotkey", cancel_hotkey)
        self.settings.set("sounds_enabled", sounds_enabled)
        self.settings.set("diagnostics_enabled", diagnostics_enabled)

        # Если диагностику отключают, записываем это до её выключения
        if old_diagnostics_enabled and not diagnostics_enabled:
            logger.info("Диагностическое журналирование отключается")

        # Применяем новое состояние диагностики
        set_logging_enabled(diagnostics_enabled)

        # Записываем изменения настроек
        if old_hotkey != hotkey:
            logger.info(
                "Основная горячая клавиша изменена: %s -> %s",
                old_hotkey,
                hotkey
            )

        if old_cancel_hotkey != cancel_hotkey:
            logger.info(
                "Горячая клавиша отмены изменена: %s -> %s",
                old_cancel_hotkey,
                cancel_hotkey
            )

        if old_sounds_enabled != sounds_enabled:
            logger.info(
                "Звуковые сигналы: %s -> %s",
                old_sounds_enabled,
                sounds_enabled
            )

        if old_diagnostics_enabled != diagnostics_enabled:
            logger.info(
                "Состояние диагностики изменено: %s -> %s",
                old_diagnostics_enabled,
                diagnostics_enabled
            )

        logger.info("Настройки успешно сохранены")

        dialog.accept()

        self.statusBar().showMessage(
            "Настройки сохранены."
        )


    # --------------------------------------------------
    # Новый диалог
    # --------------------------------------------------

    def new_chat(self):

        if self.busy or self.recording:
            return

        chat = self.history.create_chat()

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

        self.hotkey.unregister()

        self.silence_timer.stop()
        self.hotkey.unregister()

        if self.recording:
            self.recording_service.cancel_recording()

        if self.busy and self.worker is not None:

            self.assistant_service.cancel_response()

            self.worker.wait()

        logging.getLogger("voice_assistant").info("Приложение закрывается")
        event.accept()


# --------------------------------------------------
# Запуск
# --------------------------------------------------

if __name__ == "__main__":

    set_logging_enabled(False)

    app_logger = logging.getLogger("voice_assistant")
    app_logger.info("Запуск приложения")

    app = QApplication(sys.argv)

    window = AssistantWindow()
    window.show()

    app_logger.info("Главное окно приложения открыто")

    sys.exit(app.exec())