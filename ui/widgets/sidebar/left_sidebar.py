from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LeftSidebar(QWidget):

    collapsed_changed = Signal(bool)

    COLLAPSED_WIDTH = 72
    EXPANDED_MIN_WIDTH = 250
    EXPANDED_MAX_WIDTH = 420

    def __init__(self, parent=None, *, collapsed=False):
        super().__init__(parent)

        self.setObjectName("LeftSidebar")
        self._collapsed = None

        self._button_items = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(8)

        # --------------------------------------------------
        # Верхняя панель
        # --------------------------------------------------

        header = QWidget()
        header.setObjectName("SidebarHeader")

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        self.collapse_button = QPushButton("‹")
        self.collapse_button.setObjectName(
            "SidebarCollapseButton"
        )
        self.collapse_button.setFixedSize(38, 38)

        self.brand_label = QLabel("Помощник")
        self.brand_label.setObjectName("SidebarBrand")

        header_layout.addWidget(self.collapse_button)
        header_layout.addWidget(self.brand_label, 1)

        layout.addWidget(header)

        self.collapse_button.clicked.connect(
            self.toggle_collapsed
        )

        self._add_divider(layout)

        # --------------------------------------------------
        # Навигация
        # --------------------------------------------------

        self.home_button = self._create_button(
            "⌂", "Главная", "NavigationButton"
        )

        self.history_nav_button = self._create_button(
            "▤", "Чаты", "NavigationButton",
            checkable=True,
        )
        self.history_nav_button.setChecked(True)

        self.search_nav_button = self._create_button(
            "⌕", "Поиск", "NavigationButton",
            checkable=True,
        )

        layout.addWidget(self.home_button)
        layout.addWidget(self.history_nav_button)
        layout.addWidget(self.search_nav_button)

        # --------------------------------------------------
        # Новый чат
        # --------------------------------------------------

        self.new_chat_button = self._create_button(
            "＋", "Новый чат", "NewChatButton"
        )

        self.new_chat_button.setToolTip(
            "Создать новый чат"
        )

        layout.addWidget(self.new_chat_button)

        # --------------------------------------------------
        # История
        # --------------------------------------------------

        self.history_title = QLabel("История чатов")
        self.history_title.setObjectName(
            "SidebarSectionTitle"
        )

        layout.addWidget(self.history_title)

        self.chat_list = QListWidget()
        self.chat_list.setObjectName("ChatHistoryList")
        self.chat_list.setSpacing(3)

        layout.addWidget(self.chat_list, 1)

        # --------------------------------------------------
        # Нижняя панель
        # --------------------------------------------------

        self.restore_button = self._create_button(
            "↥",
            "Восстановить чат",
            "RestoreButton",
        )

        self.restore_button.setToolTip(
            "Импортировать резервную копию"
        )

        layout.addWidget(self.restore_button)

        layout.addStretch(1)

        self._add_divider(layout)

        self.settings_button = self._create_button(
            "⚙", "Настройки", "NavigationButton"
        )

        layout.addWidget(self.settings_button)

        # Все кнопки с меняющейся подписью.
        self._button_items = [
            (self.home_button, "⌂", "Главная"),
            (self.history_nav_button, "▤", "Чаты"),
            (self.search_nav_button, "⌕", "Поиск"),
            (self.new_chat_button, "＋", "Новый чат"),
            (self.restore_button, "↥", "Восстановить чат"),
            (self.settings_button, "⚙", "Настройки"),
        ]

        self.set_collapsed(collapsed, emit=False)

    def _create_button(
        self,
        icon,
        label,
        object_name,
        checkable=False,
    ):
        button = QPushButton(f"{icon}  {label}")
        button.setObjectName(object_name)
        button.setCheckable(checkable)
        button.setToolTip(label)

        return button

    @staticmethod
    def _add_divider(layout):
        line = QFrame()
        line.setObjectName("SidebarDivider")
        line.setFrameShape(QFrame.Shape.HLine)

        layout.addWidget(line)

    @property
    def is_collapsed(self):
        return self._collapsed

    def toggle_collapsed(self):
        self.set_collapsed(not self._collapsed)

    def set_collapsed(self, collapsed, *, emit=True):
        collapsed = bool(collapsed)

        if self._collapsed == collapsed:
            return

        self._collapsed = collapsed

        if collapsed:
            self.setMinimumWidth(self.COLLAPSED_WIDTH)
            self.setMaximumWidth(self.COLLAPSED_WIDTH)

            self.collapse_button.setText("›")
            self.collapse_button.setToolTip(
                "Развернуть боковую панель"
            )

        else:
            self.setMaximumWidth(self.EXPANDED_MAX_WIDTH)
            self.setMinimumWidth(self.EXPANDED_MIN_WIDTH)

            self.collapse_button.setText("‹")
            self.collapse_button.setToolTip(
                "Свернуть боковую панель"
            )

        self.brand_label.setVisible(not collapsed)
        self.history_title.setVisible(not collapsed)
        self.chat_list.setVisible(not collapsed)

        for button, icon, label in self._button_items:

            button.setText(
                icon if collapsed else f"{icon}  {label}"
            )

            button.setToolTip(label)
            button.setProperty("collapsed", collapsed)

            # Обновляем стиль после изменения динамического свойства.
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

        if emit:
            self.collapsed_changed.emit(collapsed)
