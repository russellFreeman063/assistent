from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QPushButton,
    QToolButton,
)


class ChatListRow(QWidget):

    def __init__(self, title, on_select, on_menu, parent=None):
        super().__init__(parent)

        self.on_menu = on_menu

        self.setObjectName("ChatListRow")
        
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        
        self.setMouseTracking(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(4)

        self.title_button = QPushButton(title)
        self.title_button.setObjectName("ChatRowTitle")
        self.title_button.setFlat(True)
        self.title_button.setCursor(Qt.CursorShape.PointingHandCursor)

        layout.addWidget(self.title_button, 1)

        self.menu_button = QToolButton()
        self.menu_button.setObjectName("ChatRowMenu")
        self.menu_button.setText("⋯")
        self.menu_button.setToolTip("Настройки чата")
        self.menu_button.setAutoRaise(True)
        self.menu_button.setVisible(False)

        layout.addWidget(self.menu_button)

        self.title_button.clicked.connect(on_select)
        self.menu_button.clicked.connect(self.open_menu)

    def set_title(self, title):
        self.title_button.setText(title)

    def set_selected(self, selected):

        self.setProperty("selected", selected)
        self.title_button.setProperty("selected", selected)

        for widget in (self, self.title_button):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def enterEvent(self, event):
        self.menu_button.setVisible(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.menu_button.setVisible(False)
        super().leaveEvent(event)

    def open_menu(self):
        position = self.menu_button.mapToGlobal(
            QPoint(0, self.menu_button.height())
        )

        self.on_menu(position)