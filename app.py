
import sys

import logging

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTextEdit,
    QLineEdit,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QDialog,
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QTextCursor

from core.speech import SpeechEngine
from core.llm import LLMEngine
from core.tts import TTSEngine
from core.history import HistoryStore
from PySide6.QtWidgets import QCheckBox
from PySide6.QtGui import QKeySequence
from core.settings import SettingsStore
import ctypes
from ctypes import wintypes
from PySide6.QtCore import QAbstractNativeEventFilter
from core.logging_config import set_logging_enabled

logger = logging.getLogger("voice_assistant.worker")

# --------------------------------------------------
# Рабочий поток
# --------------------------------------------------

class AssistantWorker(QThread):

    status = Signal(str)
    transcript = Signal(str)
    assistant_started = Signal()
    token = Signal(str)
    answer_completed = Signal(str)
    error = Signal(str)

    def __init__(
        self,
        speech,
        llm,
        tts,
        mode,
        audio=None,
        text=None
    ):
        super().__init__()

        self.speech = speech
        self.llm = llm
        self.tts = tts

        self.mode = mode
        self.audio = audio
        self.text = text



    def run(self):

        stream_started = False
        interruption_monitor_started = False

        try:

            # Загрузка моделей
            if self.mode == "load":

                logger.info("Начата загрузка моделей")

                self.status.emit("Загружаю Whisper...")
                self.speech.load_model()

                self.status.emit("Загружаю Silero TTS...")
                self.tts.load_model()

                self.status.emit("Все модели загружены.")

                logger.info("Все модели успешно загружены")
                return

            # Распознавание речи
            if self.mode == "voice":

                logger.info("Начато выполнение голосового запроса")

                self.status.emit("Распознаю речь...")

                self.text = self.speech.recognize_speech(
                    self.audio
                )

                if not self.text:
                    logger.info("Голосовой запрос: речь не распознана")
                    self.status.emit("Речь не распознана.")
                    return

                self.transcript.emit(self.text)
                logger.info("Распознавание голосового запроса завершено")

            if not self.text:
                return

            # Генерация ответа
            logger.info("Начата генерация ответа ассистента")

            self.status.emit("Ассистент думает...")
            self.assistant_started.emit()

            answer_parts = []
            text_buffer = ""
            sentence_buffer = []
            first_batch_sent = False

            self.tts.start_stream()
            stream_started = True

            logger.info("Потоковая озвучка ответа запущена")

            try:

                for part in self.llm.generate(self.text):

                    if self.llm.cancel_event.is_set():
                        self.tts.stop()
                        break

                    answer_parts.append(part)
                    self.token.emit(part)

                    # Накапливаем текст до конца предложения
                    for char in part:

                        text_buffer += char

                        if char in ".!?…":

                            sentence = text_buffer.strip()
                            text_buffer = ""

                            if not sentence:
                                continue

                            if not first_batch_sent:

                                word_count = len(sentence.split())

                                # Длинное первое предложение читаем сразу
                                if not sentence_buffer and word_count > 3:
                                    ready_text = sentence
                                    first_batch_sent = True

                                else:
                                    # Короткое первое предложение ждёт второе
                                    sentence_buffer.append(sentence)

                                    if len(sentence_buffer) < 2:
                                        continue

                                    ready_text = " ".join(sentence_buffer)
                                    sentence_buffer.clear()
                                    first_batch_sent = True

                            else:

                                # Последующие предложения читаем отдельно
                                ready_text = sentence

                            if not interruption_monitor_started:
                                self.speech.start_interruption_monitor()
                                interruption_monitor_started = True

                            self.status.emit("Озвучиваю ответ...")
                            self.tts.add_text(ready_text)

                # Передаём оставшийся текст после завершения генерации
                remaining_text = []

                if sentence_buffer:
                    remaining_text.extend(sentence_buffer)

                if text_buffer.strip():
                    remaining_text.append(text_buffer.strip())

                if (
                    remaining_text
                    and not self.llm.cancel_event.is_set()
                ):

                    if not interruption_monitor_started:
                        self.speech.start_interruption_monitor()
                        interruption_monitor_started = True

                    self.status.emit("Озвучиваю ответ...")
                    self.tts.add_text(" ".join(remaining_text))

            except Exception:
                self.tts.stop()
                raise

            finally:

                if self.llm.cancel_event.is_set():
                    self.tts.stop()

                try:
                    self.tts.finish_stream()
                finally:
                    stream_started = False

                    if interruption_monitor_started:
                        if self.speech.has_interruption():
                            logger.info(
                                "Голосовое прерывание обнаружено: "
                                "сохраняю аудиозапись"
                            )
                        else:
                            self.speech.cancel_recording()

            answer = "".join(answer_parts).strip()

            # Отменённый ответ не сохраняем
            if self.llm.cancel_event.is_set():
                logger.info("Выполнение ответа остановлено пользователем")
                self.status.emit("Ответ остановлен.")
                return

            if not answer:
                self.status.emit("Ответ пустой.")
                return

            # Сохраняем полный ответ после генерации
            self.answer_completed.emit(answer)

            logger.info("Ответ ассистента успешно сгенерирован")

            self.status.emit("Готов к работе.")

        except Exception as exc:

            logger.exception("Критическая ошибка рабочего потока AssistantWorker")

            if stream_started:
                self.tts.stop()

            self.error.emit(str(exc))


# --------------------------------------------------
# Главное окно
# --------------------------------------------------

class HotkeyInput(QLineEdit):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setReadOnly(True)
        self.setPlaceholderText("Нажмите сочетание клавиш...")

    def keyPressEvent(self, event):

        key = event.key()
        modifiers = event.modifiers()

        if key in (
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta
        ):
            return

        sequence = QKeySequence(
            int(modifiers.value) | key
        )

        self.setText(sequence.toString())


class HotkeyEventFilter(QAbstractNativeEventFilter):

    def __init__(self, hotkey, parent=None):
        super().__init__()
        self.hotkey = hotkey

    def nativeEventFilter(self, event_type, message):

        msg = wintypes.MSG.from_address(int(message))

        if msg.message == self.hotkey.WM_HOTKEY:
            self.hotkey.handle_hotkey(msg.wParam)
            return True, 0

        return False, 0

class GlobalHotkey:

    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    MOD_WIN = 0x0008

    WM_HOTKEY = 0x0312

    def __init__(self, callback):
        self.callback = callback
        self.cancel_callback = None
        self.user32 = ctypes.WinDLL(
            "user32",
            use_last_error=True
        )
        self.hotkey_id = 1
        self.cancel_hotkey_id = 2
        self.registered = set()

        self.user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT
        ]
        self.user32.RegisterHotKey.restype = wintypes.BOOL

        self.user32.UnregisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int
        ]
        self.user32.UnregisterHotKey.restype = wintypes.BOOL

    def parse_hotkey(self, hotkey):

        parts = hotkey.lower().split("+")

        modifiers = 0
        key = None

        for part in parts:

            part = part.strip()

            if part == "ctrl":
                modifiers |= self.MOD_CONTROL

            elif part == "shift":
                modifiers |= self.MOD_SHIFT

            elif part == "alt":
                modifiers |= self.MOD_ALT

            elif part in ("win", "meta"):
                modifiers |= self.MOD_WIN

            elif part == "space":
                key = 0x20

            elif len(part) == 1:
                key = ord(part.upper())

            elif part.startswith("f") and part[1:].isdigit():
                number = int(part[1:])

                if 1 <= number <= 24:
                    key = 0x70 + number - 1

        if key is None:
            raise ValueError("Не удалось определить клавишу.")

        if modifiers == 0:
            raise ValueError(
                "Нужно использовать Ctrl, Shift, Alt или Win."
            )

        return modifiers, key

    def register_from_settings(self, hotkey):

        modifiers, key = self.parse_hotkey(hotkey)

        result = self.register(modifiers, key)

        if not result:
            error_code = ctypes.get_last_error()

            raise RuntimeError(
                f"Не удалось зарегистрировать горячую клавишу. "
                f"Код ошибки Windows: {error_code}"
            )

        return True

    def register(self, modifiers, key, hotkey_id=1):

        result = self.user32.RegisterHotKey(
            None,
            hotkey_id,
            modifiers,
            key
        )

        if result:
            self.registered.add(hotkey_id)

        return result

    def unregister(self):

        for hotkey_id in list(self.registered):
            self.user32.UnregisterHotKey(None, hotkey_id)

        self.registered.clear()

    def handle_hotkey(self, hotkey_id):

        if hotkey_id == self.hotkey_id:
            self.callback()

        elif hotkey_id == self.cancel_hotkey_id:
            self.cancel_callback()


    def register_cancel(self, hotkey):

        modifiers, key = self.parse_hotkey(hotkey)

        result = self.register(
            modifiers,
            key,
            self.cancel_hotkey_id
        )

        if not result:
            raise RuntimeError(
                f"Не удалось зарегистрировать клавишу отмены. "
                f"Код Windows: {ctypes.get_last_error()}"
            )

        return True

class AssistantWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Локальный голосовой помощник")
        self.resize(1100, 700)
        self.setMinimumSize(800, 500)

        # Движки
        self.speech = SpeechEngine()
        self.llm = LLMEngine()
        self.tts = TTSEngine()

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
            self.speech,
            self.llm,
            self.tts,
            mode,
            audio,
            text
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

        silence_duration = self.speech.get_silence_duration()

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

        if not self.speech.has_interruption():
            return

        self.interruption_timer.stop()

        # Останавливаем генерацию Qwen и озвучивание Silero.
        self.llm.cancel_generation()
        self.tts.stop()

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

                self.speech.start_recording()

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

            audio = self.speech.stop_recording()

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

        self.speech.cancel_recording()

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

        self.llm.cancel_generation()
        self.tts.stop()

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

        dialog = QDialog(self)
        dialog.setWindowTitle("Настройки")
        dialog.setMinimumWidth(420)
        dialog.setMinimumHeight(320)

        layout = QVBoxLayout(dialog)

        # Основная горячая клавиша
        layout.addWidget(QLabel("Начать / завершить запись"))

        hotkey_input = HotkeyInput()
        hotkey_input.setText(
            self.settings.get("hotkey")
        )

        layout.addWidget(hotkey_input)

        # Горячая клавиша отмены
        layout.addWidget(
            QLabel("Отмена записи / остановка ответа")
        )

        cancel_hotkey_input = HotkeyInput()
        cancel_hotkey_input.setText(
            self.settings.get("cancel_hotkey")
        )

        layout.addWidget(cancel_hotkey_input)

        # Звуковые сигналы
        layout.addWidget(QLabel("Звуковые сигналы"))

        sound_checkbox = QCheckBox(
            "Проигрывать сигналы начала и окончания записи"
        )

        sound_checkbox.setChecked(
            self.settings.get("sounds_enabled")
        )

        layout.addWidget(sound_checkbox)

        # Диагностическое журналирование
        diagnostics_checkbox = QCheckBox(
            "Вести журнал диагностики (для разработки и тестирования)"
        )

        diagnostics_checkbox.setChecked(
            self.settings.get("diagnostics_enabled")
        )

        layout.addWidget(diagnostics_checkbox)
        layout.addStretch()

        buttons = QHBoxLayout()

        save_button = QPushButton("Сохранить")
        close_button = QPushButton("Отмена")

        buttons.addWidget(save_button)
        buttons.addWidget(close_button)

        layout.addLayout(buttons)

        close_button.clicked.connect(dialog.reject)

        save_button.clicked.connect(
            lambda: self.save_settings(
                hotkey_input.text(),
                cancel_hotkey_input.text(),
                sound_checkbox.isChecked(),
                diagnostics_checkbox.isChecked(),
                dialog
            )
        )

        dialog.exec()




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

        # Снимаем обе старые регистрации
        self.hotkey.unregister()

        try:
            # Регистрируем новую основную клавишу
            self.hotkey.register_from_settings(hotkey)

            # Регистрируем новую клавишу отмены
            self.hotkey.register_cancel(cancel_hotkey)

        except Exception as exc:

            # Снимаем частично зарегистрированные новые клавиши
            self.hotkey.unregister()

            print("Ошибка регистрации горячих клавиш:", exc)

            # Восстанавливаем обе старые комбинации
            try:
                self.hotkey.register_from_settings(old_hotkey)
                self.hotkey.register_cancel(old_cancel_hotkey)

                print("Старые горячие клавиши восстановлены.")

            except Exception as restore_error:

                self.hotkey.unregister()

                print(
                    "Не удалось восстановить старые клавиши:",
                    restore_error
                )

            self.statusBar().showMessage(
                f"Не удалось изменить горячие клавиши: {exc}"
            )

            return

    # Сохраняем настройки только после успешной регистрации обеих клавиш
        self.settings.set("hotkey", hotkey)
        self.settings.set("cancel_hotkey", cancel_hotkey)
        self.settings.set("sounds_enabled", sounds_enabled)
        self.settings.set("diagnostics_enabled", diagnostics_enabled)

        set_logging_enabled(diagnostics_enabled)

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
            self.speech.cancel_recording()

        if self.busy and self.worker is not None:

            self.llm.cancel_generation()
            self.tts.stop()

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