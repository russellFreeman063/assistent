from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LeftSidebar(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("LeftSidebar")
        self.setMinimumWidth(252)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # --------------------------------------------------
        # Узкая панель навигации
        # --------------------------------------------------

        self.nav_rail = QWidget(self)
        self.nav_rail.setObjectName("NavigationRail")
        self.nav_rail.setFixedWidth(72)

        nav_layout = QVBoxLayout(self.nav_rail)
        nav_layout.setContentsMargins(6, 10, 6, 10)
        nav_layout.setSpacing(8)

        self.history_nav_button = QPushButton("▤\nЧаты")
        self.history_nav_button.setObjectName("NavigationButton")
        self.history_nav_button.setCheckable(True)
        self.history_nav_button.setChecked(True)

        self.search_nav_button = QPushButton("⌕\nПоиск")
        self.search_nav_button.setObjectName("NavigationButton")
        self.search_nav_button.setCheckable(True)

        self.settings_button = QPushButton("⚙\nНастройки")
        self.settings_button.setObjectName("NavigationButton")

        nav_layout.addWidget(self.history_nav_button)
        nav_layout.addWidget(self.search_nav_button)
        nav_layout.addStretch()
        nav_layout.addWidget(self.settings_button)

        layout.addWidget(self.nav_rail)

        # --------------------------------------------------
        # Панель истории чатов
        # --------------------------------------------------

        self.history_panel = QWidget(self)
        self.history_panel.setObjectName("HistoryPanel")
        self.history_panel.setMinimumWidth(180)

        sidebar_layout = QVBoxLayout(self.history_panel)
        sidebar_layout.setContentsMargins(12, 12, 12, 12)
        sidebar_layout.setSpacing(9)

        sidebar_title = QLabel("История чатов")
        sidebar_title.setObjectName("SidebarTitle")
        sidebar_layout.addWidget(sidebar_title)

        self.new_chat_button = QPushButton("＋ Новый чат")
        self.new_chat_button.setObjectName("NewChatButton")
        sidebar_layout.addWidget(self.new_chat_button)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText(
            "Поиск по чатам и сообщениям..."
        )
        self.search_input.hide()

        sidebar_layout.addWidget(self.search_input)

        self.chat_list = QListWidget()
        self.chat_list.setSpacing(3)

        sidebar_layout.addWidget(self.chat_list, 1)

        self.restore_button = QPushButton("Restore")
        self.restore_button.setObjectName("RestoreButton")
        self.restore_button.setToolTip(
            "Импортировать резервную копию как новый чат"
        )

        sidebar_layout.addWidget(self.restore_button)

        layout.addWidget(self.history_panel, 1)