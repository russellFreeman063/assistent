from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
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
        on_speak=None,
        speech_enabled=True,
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
        self.on_speak = on_speak

        self.speech_enabled = bool(speech_enabled)
        self.actions_enabled = True
        self.is_speaking = False

        self.setObjectName("MessageCard")
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        self.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Maximum,
        )

        if self.role == "user":
            bubble_name = "MessageBubbleUser"
            alignment = Qt.AlignmentFlag.AlignRight
        else:
            bubble_name = "MessageBubbleAssistant"
            alignment = Qt.AlignmentFlag.AlignLeft

        # Внешний контейнер: пузырь + панель действий.

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(3)

        # --------------------------------------------------
        # Пузырь сообщения
        # --------------------------------------------------

        self.bubble = QFrame(self)
        self.bubble.setObjectName(bubble_name)

        self.bubble.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        self.bubble.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Maximum,
        )

        bubble_layout = QVBoxLayout(self.bubble)
        bubble_layout.setContentsMargins(12, 8, 12, 8)
        bubble_layout.setSpacing(5)

        role_text = (
            "Вы" if self.role == "user" else "Ассистент"
        )

        self.role_label = ClickableLabel(
            role_text,
            self.bubble,
        )
        
        self.role_label.setObjectName("MessageRole")

        self.role_label.setVisible(
            self.role == "assistant"
        )

        self.role_label.clicked.connect(
            lambda: self.activated.emit(self)
        )

        bubble_layout.addWidget(self.role_label)

        self.content_label = ClickableLabel(
            self.content,
            self.bubble,
        )
        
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

        bubble_layout.addWidget(self.content_label)

        root_layout.addWidget(
            self.bubble,
            0,
            alignment,
        )

        # --------------------------------------------------
        # Панель действий под пузырём
        # --------------------------------------------------

        self.actions_widget = QWidget(self)
        self.actions_widget.setObjectName("MessageActions")

        self.actions_widget.setFixedHeight(30)

        actions_layout = QHBoxLayout(self.actions_widget)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(4)

        if self.role == "user":
            actions_alignment = Qt.AlignmentFlag.AlignRight
        else:
            actions_alignment = Qt.AlignmentFlag.AlignLeft

        if not streaming:

            if self.role == "assistant":

                self.speak_button = QPushButton(
                    "Озвучить",
                    self.actions_widget,
                )

                self._configure_action_button(
                    self.speak_button,
                    90,
                )

                self.speak_button.setToolTip(
                    "Озвучить сообщение голосом"
                )

                self.speak_button.clicked.connect(
                    lambda checked=False: (
                        self.on_speak(
                            self.message_id,
                            self.content,
                        )
                        if self.on_speak is not None
                        else None
                    )
                )

                actions_layout.addWidget(
                    self.speak_button
                )

            self.delete_button = QPushButton(
                "Удалить",
                self.actions_widget,
            )
            
            self._configure_action_button(
                self.delete_button,
                68,
            )

            self.delete_button.clicked.connect(
                lambda checked=False: self.on_delete(
                    self.message_id
                )
            )

            actions_layout.addWidget(self.delete_button)

            if is_last:

                self.edit_button = QPushButton(
                    "Изменить",
                    self.actions_widget,
                )
                
                self._configure_action_button(
                    self.edit_button,
                    76,
                )

                self.edit_button.clicked.connect(
                    lambda checked=False: self.on_edit(
                        self.message_id,
                        self.content,
                    )
                )

                actions_layout.addWidget(self.edit_button)

            if can_regenerate:

                self.regenerate_button = QPushButton(
                    "Повторить",
                    self.actions_widget,
                )
                
                self._configure_action_button(
                    self.regenerate_button,
                    76,
                )

                self.regenerate_button.clicked.connect(
                    lambda checked=False: self.on_regenerate(
                        self.message_id
                    )
                )

                actions_layout.addWidget(
                    self.regenerate_button
                )

        self.action_buttons = [
            button
            for button in (
                getattr(self, "speak_button", None),
                getattr(self, "delete_button", None),
                getattr(self, "edit_button", None),
                getattr(self, "regenerate_button", None),
            )
            if button is not None
        ]

        # Ширина панели не зависит от того, видны ли кнопки.
        # Это сохраняет геометрию сообщения.

        if self.action_buttons:

            actions_width = (
                sum(button.width() for button in self.action_buttons)
                + actions_layout.spacing()
                * (len(self.action_buttons) - 1)
            )

            self.actions_widget.setFixedWidth(actions_width)

        else:
            self.actions_widget.setFixedWidth(1)

        for button in self.action_buttons:
            button.setVisible(False)

        root_layout.addWidget(
            self.actions_widget,
            0,
            actions_alignment,
        )

    @staticmethod
    def _configure_action_button(button, width):

        button.setObjectName("MessageAction")
        button.setFixedSize(width, 26)

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

    def _update_speak_button(self):

        if not hasattr(self, "speak_button"):
            return

        self.speak_button.setText(
            "Озвучивается..." if self.is_speaking else "Озвучить"
        )

        self.speak_button.setEnabled(
            self.actions_enabled
            and self.speech_enabled
            and not self.is_speaking
        )

    def set_speech_enabled(self, enabled):

        self.speech_enabled = bool(enabled)
        self._update_speak_button()

    def set_speaking(self, speaking):

        self.is_speaking = bool(speaking)
        self._update_speak_button()

    def set_actions_visible(self, visible):

        if self.streaming:
            visible = False

        # Контейнер остаётся на месте.
        # Меняется только видимость самих кнопок.

        for button in self.action_buttons:
            button.setVisible(visible)

    def set_actions_enabled(self, enabled):

        self.actions_enabled = bool(enabled)

        for button in self.action_buttons:

            if button is getattr(self, "speak_button", None):
                self._update_speak_button()
            else:
                button.setEnabled(self.actions_enabled)

    def set_content(self, content):

        self.content = content
        self.content_label.setText(content)
        self.updateGeometry()
class MessageListView(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.messages = []
        self.cards = {}
        self.card_rows = {}

        self.active_card = None
        self.streaming_card = None

        self.on_speak = None
        self.speech_enabled = True
        self.speaking_message_id = None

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
        self.content_layout.setSpacing(8)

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
        self.card_rows.clear()

        while self.content_layout.count():

            item = self.content_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        self.content_layout.addStretch(1)

    def _create_card_row(self):

        row = QWidget(self.content_widget)
        row.setObjectName("MessageRow")

        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(0)

        return row, row_layout

    def _insert_card(self, card, row, row_layout):

        if card.role == "user":

            row_layout.addStretch(1)

            row_layout.addWidget(
                card,
                0,
                Qt.AlignmentFlag.AlignRight,
            )

        else:

            row_layout.addWidget(
                card,
                0,
                Qt.AlignmentFlag.AlignLeft,
            )

            row_layout.addStretch(1)

        index = max(0, self.content_layout.count() - 1)

        self.content_layout.insertWidget(index, row)

        self.card_rows[id(card)] = row

        card.activated.connect(self._activate_card)

        self._update_card_width(card)

    def _update_card_width(self, card):

        viewport_width = self.scroll_area.viewport().width()
        available_width = max(1, viewport_width - 24)

        max_width = max(
            1,
            int(available_width * 0.72),
        )

        action_width = card.actions_widget.width()

        min_width = min(
            max_width,
            max(140, action_width),
        )

        card.setMinimumWidth(min_width)
        card.setMaximumWidth(max_width)

    def _update_all_card_widths(self):

        for card in self.cards.values():
            self._update_card_width(card)

        if self.streaming_card is not None:
            self._update_card_width(self.streaming_card)

    def resizeEvent(self, event):

        super().resizeEvent(event)

        QTimer.singleShot(
            0,
            self._update_all_card_widths,
        )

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

        scrollbar = self.scroll_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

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

        row, row_layout = self._create_card_row()

        card = MessageCard(
            message,
            is_last=is_last,
            can_regenerate=can_regenerate,
            on_delete=self._request_delete,
            on_edit=self._request_edit,
            on_regenerate=self._request_regenerate,
            on_speak=self._request_speak,
            speech_enabled=self.speech_enabled,
            parent=row,
        )

        card.set_speaking(
            message.get("id") == self.speaking_message_id
        )

        self._insert_card(card, row, row_layout)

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

    def _request_speak(self, message_id, content):

        if self.on_speak is not None:
            self.on_speak(message_id, content)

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
                and message.get("role") == "assistant"
                and total >= 2
                and self.messages[-2].get("role") == "user"
            )

            self._create_card(
                message,
                is_last=is_last,
                can_regenerate=can_regenerate,
            )

        QTimer.singleShot(0, self._update_all_card_widths)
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

        row, row_layout = self._create_card_row()

        card = MessageCard(
            message,
            streaming=True,
            parent=row,
        )

        self._insert_card(card, row, row_layout)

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

        row = self.card_rows.pop(id(card), None)

        if row is not None:
            self.content_layout.removeWidget(row)
            row.deleteLater()

        if self.active_card is card:
            self.active_card = None

        self.streaming_card = None

    # --------------------------------------------------
    # Управление доступностью действий
    # --------------------------------------------------

    def set_actions_enabled(self, enabled):

        for card in self.cards.values():
            card.set_actions_enabled(enabled)

    def set_speech_enabled(self, enabled):

        self.speech_enabled = bool(enabled)

        for card in self.cards.values():
            card.set_speech_enabled(self.speech_enabled)

    def set_speaking_message(self, message_id):

        self.speaking_message_id = message_id

        for card in self.cards.values():
            card.set_speaking(
                card.message_id == message_id
            )