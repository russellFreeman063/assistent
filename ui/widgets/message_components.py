from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class ClickableLabel(QLabel):

    clicked = Signal()

    def mousePressEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

        super().mousePressEvent(event)


class MessageCard(QFrame):

    activated = Signal(object)

    def __init__(
        self,
        message,
        *,
        is_last=False,
        can_regenerate=False,
        streaming=False,
        on_delete=None,
        on_edit=None,
        on_regenerate=None,
        parent=None,
    ):
        super().__init__(parent)

        self.message_id = message.get("id")
        self.role = message.get("role")
        self.content = message.get("content", "")
        self.streaming = streaming

        self.on_delete = on_delete
        self.on_edit = on_edit
        self.on_regenerate = on_regenerate

        self.setObjectName("MessageCard")
        self.setProperty("role", self.role)

        card_layout = QVBoxLayout(self)
        card_layout.setContentsMargins(14, 10, 14, 10)
        card_layout.setSpacing(7)

        if self.role == "user":
            role_text = "Вы"
        else:
            role_text = "Ассистент"

        self.role_label = ClickableLabel(role_text)
        self.role_label.setObjectName("MessageRole")
        self.role_label.clicked.connect(
            lambda: self.activated.emit(self)
        )

        card_layout.addWidget(self.role_label)

        self.content_label = ClickableLabel(self.content)
        self.content_label.setObjectName("MessageContent")
        self.content_label.setWordWrap(True)
        self.content_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.content_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.content_label.clicked.connect(
            lambda: self.activated.emit(self)
        )

        card_layout.addWidget(self.content_label)

        self.actions_widget = QWidget()
        self.actions_widget.setObjectName("MessageActions")

        actions_layout = QHBoxLayout(self.actions_widget)
        actions_layout.setContentsMargins(0, 5, 0, 0)
        actions_layout.setSpacing(6)

        if not streaming:

            self.delete_button = QPushButton("Удалить")
            self.delete_button.setObjectName("MessageAction")
            self.delete_button.clicked.connect(
                lambda checked=False: self.on_delete(
                    self.message_id
                )
            )

            actions_layout.addWidget(self.delete_button)

            if is_last:

                self.edit_button = QPushButton("Редактировать")
                self.edit_button.setObjectName("MessageAction")
                self.edit_button.clicked.connect(
                    lambda checked=False: self.on_edit(
                        self.message_id,
                        self.content,
                    )
                )

                actions_layout.addWidget(self.edit_button)

            if can_regenerate:

                self.regenerate_button = QPushButton(
                    "Перегенерировать"
                )
                self.regenerate_button.setObjectName("MessageAction")
                self.regenerate_button.clicked.connect(
                    lambda checked=False: self.on_regenerate(
                        self.message_id
                    )
                )

                actions_layout.addWidget(
                    self.regenerate_button
                )

        card_layout.addWidget(self.actions_widget)

        self.actions_widget.setVisible(False)

        self.action_buttons = [
            button
            for button in (
                getattr(self, "delete_button", None),
                getattr(self, "edit_button", None),
                getattr(self, "regenerate_button", None),
            )
            if button is not None
        ]

    def set_actions_visible(self, visible):

        if self.streaming:
            visible = False

        self.actions_widget.setVisible(visible)

    def set_actions_enabled(self, enabled):

        for button in self.action_buttons:
            button.setEnabled(enabled)

    def set_content(self, content):

        self.content = content
        self.content_label.setText(content)


class MessageListView(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.messages = []
        self.cards = {}
        self.active_card = None
        self.streaming_card = None

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("MessageScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        self.content_widget = QWidget()
        self.content_widget.setObjectName("MessageListContent")

        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(18, 14, 18, 14)
        self.content_layout.setSpacing(10)

        self.content_layout.addStretch(1)

        self.scroll_area.setWidget(self.content_widget)

        root_layout.addWidget(self.scroll_area)

    # --------------------------------------------------
    # Внутренние методы
    # --------------------------------------------------

    def _clear_cards(self):

        self.active_card = None
        self.streaming_card = None
        self.cards.clear()

        while self.content_layout.count():

            item = self.content_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.content_layout.addStretch(1)

    def _insert_card(self, card):

        # Последний элемент layout — растягивающий spacer.
        index = max(0, self.content_layout.count() - 1)

        self.content_layout.insertWidget(index, card)

        card.activated.connect(self._activate_card)

    def _activate_card(self, card):

        if self.active_card is card:
            card.set_actions_visible(False)
            self.active_card = None
            return

        if self.active_card is not None:
            self.active_card.set_actions_visible(False)

        self.active_card = card
        card.set_actions_visible(True)

    def _scroll_to_bottom(self):

        self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        )

    # --------------------------------------------------
    # Создание карточки
    # --------------------------------------------------

    def _create_card(
        self,
        message,
        *,
        is_last=False,
        can_regenerate=False,
    ):

        card = MessageCard(
            message,
            is_last=is_last,
            can_regenerate=can_regenerate,
            on_delete=self._request_delete,
            on_edit=self._request_edit,
            on_regenerate=self._request_regenerate,
        )

        self._insert_card(card)

        self.cards[message["id"]] = card

        return card

    def _request_delete(self, message_id):

        if hasattr(self, "on_delete"):
            self.on_delete(message_id)

    def _request_edit(self, message_id, content):

        if hasattr(self, "on_edit"):
            self.on_edit(message_id, content)

    def _request_regenerate(self, message_id):

        if hasattr(self, "on_regenerate"):
            self.on_regenerate(message_id)

    # --------------------------------------------------
    # Отображение истории
    # --------------------------------------------------

    def set_messages(self, messages):

        self._clear_cards()

        self.messages = [
            message.copy()
            for message in messages
        ]

        total = len(self.messages)

        for index, message in enumerate(self.messages):

            is_last = index == total - 1

            can_regenerate = (
                is_last
                and message["role"] == "assistant"
                and total >= 2
                and self.messages[-2]["role"] == "user"
            )

            self._create_card(
                message,
                is_last=is_last,
                can_regenerate=can_regenerate,
            )

        QTimer.singleShot(0, self._scroll_to_bottom)

    def add_message(self, message):

        self.messages.append(message.copy())

        self.set_messages(self.messages)

    # --------------------------------------------------
    # Потоковая генерация
    # --------------------------------------------------

    def begin_streaming_message(self):

        self.cancel_streaming_message()

        message = {
            "id": None,
            "role": "assistant",
            "content": "",
        }

        card = MessageCard(
            message,
            streaming=True,
        )

        self._insert_card(card)
        self.streaming_card = card

        QTimer.singleShot(0, self._scroll_to_bottom)

    def append_streaming_text(self, text):

        if self.streaming_card is None:
            return

        self.streaming_card.set_content(
            self.streaming_card.content + text
        )

        QTimer.singleShot(0, self._scroll_to_bottom)

    def cancel_streaming_message(self):

        card = self.streaming_card

        if card is None:
            return

        self.content_layout.removeWidget(card)
        card.deleteLater()

        if self.active_card is card:
            self.active_card = None

        self.streaming_card = None

    # --------------------------------------------------
    # Управление доступностью действий
    # --------------------------------------------------

    def set_actions_enabled(self, enabled):

        for card in self.cards.values():
            card.set_actions_enabled(enabled)