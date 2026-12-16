from PySide6.QtCore import Qt, QEvent, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QColor


class SearchDialog(QWidget):

    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("SearchOverlay")
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        if parent is not None:
            parent.installEventFilter(self)
            self.setGeometry(parent.rect())

        # --------------------------------------------------
        # Основной контейнер overlay
        # --------------------------------------------------

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(32, 32, 32, 32)

        root_layout.addStretch()

        center_layout = QHBoxLayout()
        center_layout.addStretch()

        # --------------------------------------------------
        # Карточка поиска
        # --------------------------------------------------

        self.card = QFrame()
        self.card.setObjectName("SearchDialogCard")
        self.card.setMinimumSize(560, 420)
        self.card.setMaximumSize(760, 560)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(35)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 110))

        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(22, 20, 22, 18)
        card_layout.setSpacing(14)

        # Поиск скрыт при запуске приложения.
        self.hide()

        # --------------------------------------------------
        # Заголовок
        # --------------------------------------------------

        header = QWidget()
        header.setObjectName("SearchHeader")

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        self.title_label = QLabel("Поиск по истории")
        self.title_label.setObjectName("SearchTitle")

        header_layout.addWidget(self.title_label)
        header_layout.addStretch()

        self.close_button = QPushButton("✕")
        self.close_button.setObjectName("SearchCloseButton")
        self.close_button.setFixedSize(36, 36)
        self.close_button.setToolTip("Закрыть окно поиска")
        self.close_button.setFocusPolicy(
            Qt.FocusPolicy.NoFocus
        )

        header_layout.addWidget(self.close_button)

        card_layout.addWidget(header)

        # --------------------------------------------------
        # Поле поиска
        # --------------------------------------------------

        self.query_input = QLineEdit()
        self.query_input.setObjectName("SearchQueryInput")
        self.query_input.setPlaceholderText(
            "Название чата или текст сообщения..."
        )

        self.query_input.setMinimumHeight(44)

        card_layout.addWidget(self.query_input)

        # --------------------------------------------------
        # Результаты
        # --------------------------------------------------

        self.section_label = QLabel("РЕЗУЛЬТАТЫ ПОИСКА")
        self.section_label.setObjectName("SearchSectionLabel")

        card_layout.addWidget(self.section_label)

        self.results_list = QListWidget()
        self.results_list.setObjectName("SearchResults")
        self.results_list.setSpacing(4)

        card_layout.addWidget(self.results_list, 1)

        # --------------------------------------------------
        # Нижняя панель
        # --------------------------------------------------

        footer = QHBoxLayout()
        footer.addStretch()

        self.open_button = QPushButton("Открыть чат")
        self.open_button.setObjectName("SearchOpenButton")
        self.open_button.setEnabled(False)

        footer.addWidget(self.open_button)

        card_layout.addLayout(footer)

        center_layout.addWidget(self.card)
        center_layout.addStretch()

        root_layout.addLayout(center_layout)
        root_layout.addStretch()

        # --------------------------------------------------
        # События
        # --------------------------------------------------

        self.close_button.clicked.connect(
            self.close_dialog
        )

        self.results_list.currentItemChanged.connect(
            lambda current, previous:
                self.open_button.setEnabled(current is not None)
        )

    def open_dialog(self):
        parent = self.parentWidget()

        if parent is not None:
            self.setGeometry(parent.rect())

        self.show()
        self.raise_()

        self.query_input.setFocus(
            Qt.FocusReason.OtherFocusReason
        )

    def close_dialog(self):
        if not self.isVisible():
            return

        self.hide()
        self.closed.emit()

    def mousePressEvent(self, event):
        position = event.position().toPoint()

        # Клик по затемнённой области закрывает поиск.
        if not self.card.geometry().contains(position):
            self.close_dialog()
            event.accept()
            return

        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close_dialog()
            event.accept()
            return

        super().keyPressEvent(event)

    def eventFilter(self, watched, event):
        if (
            watched is self.parentWidget()
            and event.type() == QEvent.Type.Resize
        ):
            self.setGeometry(watched.rect())

        return super().eventFilter(watched, event)
