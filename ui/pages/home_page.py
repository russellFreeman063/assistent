from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class HomePage(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("HomePage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)

        layout.addStretch(1)

        self.title_label = QLabel("Добро пожаловать")
        self.title_label.setObjectName("HomeTitle")
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(self.title_label)

        self.description_label = QLabel(
            "Выберите диалог в истории слева\n"
            "или начните новый разговор."
        )
        self.description_label.setObjectName("HomeDescription")
        self.description_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.description_label.setWordWrap(True)

        layout.addWidget(self.description_label)

        self.new_chat_button = QPushButton("＋ Новый чат")
        self.new_chat_button.setObjectName("NewChatButton")
        self.new_chat_button.setFixedWidth(220)

        layout.addWidget(
            self.new_chat_button,
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )

        layout.addStretch(1)