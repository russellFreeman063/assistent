from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.widgets.message_components import MessageListView


class ChatPage(QWidget):

    def __init__(self, *, thinking_enabled=False, parent=None):
        super().__init__(parent)

        self.setObjectName("ChatPanel")

        chat_layout = QVBoxLayout(self)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(0)

        # --------------------------------------------------
        # Заголовок чата
        # --------------------------------------------------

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

        # --------------------------------------------------
        # Сообщения
        # --------------------------------------------------

        self.messages = MessageListView()
        self.messages.setObjectName("MessagesView")

        chat_layout.addWidget(self.messages, 1)

        # --------------------------------------------------
        # Поле ввода
        # --------------------------------------------------

        input_layout = QHBoxLayout()
        input_layout.setContentsMargins(10, 8, 10, 8)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText(
            "Введите сообщение..."
        )

        input_layout.addWidget(self.input_field)

        self.thinking_checkbox = QCheckBox("Thinking")
        self.thinking_checkbox.setChecked(thinking_enabled)
        self.thinking_checkbox.setToolTip(
            "Включает или отключает режим рассуждений модели."
        )

        input_layout.addWidget(self.thinking_checkbox)

        self.send_button = QPushButton("Отправить")
        input_layout.addWidget(self.send_button)

        chat_layout.addLayout(input_layout)

        # --------------------------------------------------
        # Голосовое управление
        # --------------------------------------------------

        voice_layout = QHBoxLayout()
        voice_layout.setContentsMargins(10, 0, 10, 10)

        self.record_button = QPushButton("🎙 Начать запись")
        self.cancel_button = QPushButton("Отменить запись")
        self.skip_button = QPushButton("Пропустить ответ")

        voice_layout.addWidget(self.record_button)
        voice_layout.addWidget(self.cancel_button)
        voice_layout.addWidget(self.skip_button)

        chat_layout.addLayout(voice_layout)