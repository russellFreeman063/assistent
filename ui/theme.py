def build_stylesheet(theme="dark", font_size=14):

    if theme not in ("dark", "light"):
        theme = "dark"

    if theme == "dark":
        colors = {
            "window": "#1e1f22",
            "sidebar": "#2b2d31",
            "panel": "#313338",
            "input": "#383a40",
            "button": "#404249",
            "button_hover": "#4b4d55",
            "selected": "#404b78",
            "accent": "#5865f2",
            "text": "#f2f3f5",
            "muted": "#b5bac1",
            "border": "#3f4147",
        }

    else:
        colors = {
            "window": "#f5f6f8",
            "sidebar": "#e7e9ed",
            "panel": "#ffffff",
            "input": "#ffffff",
            "button": "#e3e5e8",
            "button_hover": "#d5d8de",
            "selected": "#dce3ff",
            "accent": "#5865f2",
            "text": "#25272c",
            "muted": "#626a73",
            "border": "#d5d8de",
        }

    return f"""
    QWidget {{
        color: {colors["text"]};
        font-family: "Segoe UI";
        font-size: {font_size}pt;
    }}

    QMainWindow {{
        background-color: {colors["window"]};
    }}

    QWidget#NavigationRail {{
        background-color: {colors["window"]};
        border-right: 1px solid {colors["border"]};
    }}

    QWidget#HistoryPanel {{
        background-color: {colors["sidebar"]};
        border-right: 1px solid {colors["border"]};
    }}

    QWidget#ChatPanel {{
        background-color: {colors["window"]};
    }}

    QWidget#ChatHeader {{
        background-color: {colors["window"]};
        border-bottom: 1px solid {colors["border"]};
    }}

    QLabel#SidebarTitle {{
        font-size: {font_size + 2}pt;
        font-weight: 600;
    }}

    QPushButton {{
        background-color: {colors["button"]};
        border: none;
        border-radius: 5px;
        padding: 7px 10px;
    }}

    QPushButton:hover {{
        background-color: {colors["button_hover"]};
    }}

    QPushButton:disabled {{
        color: {colors["muted"]};
    }}

    QPushButton#NavigationButton {{
        background-color: transparent;
        border-radius: 7px;
        padding: 7px 2px;
        min-height: 48px;
    }}

    QPushButton#NavigationButton:hover {{
        background-color: {colors["button"]};
    }}

    QPushButton#NavigationButton:checked {{
        background-color: {colors["selected"]};
        border-left: 3px solid {colors["accent"]};
    }}

    QPushButton#NewChatButton {{
        background-color: {colors["accent"]};
        color: white;
        font-weight: 600;
        padding: 9px;
    }}

    QPushButton#NewChatButton:hover {{
        background-color: #4752c4;
    }}

    QPushButton#RestoreButton {{
        padding: 9px;
    }}

    QPushButton#ChatTitleButton {{
        background-color: transparent;
        font-size: {font_size + 2}px;
        font-weight: 600;
        padding: 8px 20px;
    }}

    QPushButton#ChatTitleButton:hover {{
        background-color: {colors["button"]};
    }}

    QLineEdit {{
        background-color: {colors["input"]};
        border: 1px solid {colors["border"]};
        border-radius: 5px;
        padding: 8px;
        selection-background-color: {colors["accent"]};
    }}

    QListWidget {{
        background-color: {colors["sidebar"]};
        border: none;
        outline: none;
    }}

    QListWidget::item {{
        border: none;
        padding: 2px;
    }}

    QWidget#ChatListRow {{
        background-color: transparent;
        border-radius: 5px;
    }}

    QWidget#ChatListRow[selected="true"] {{
        background-color: {colors["selected"]};
    }}

    QPushButton#ChatRowTitle {{
        background-color: transparent;
        text-align: left;
        padding: 7px;
        border: none;
    }}

    QPushButton#ChatRowTitle:hover {{
        background-color: transparent;
    }}

    QToolButton#ChatRowMenu {{
        background-color: transparent;
        border: none;
        padding: 3px 7px;
        font-weight: bold;
    }}

    QToolButton#ChatRowMenu:hover {{
        background-color: {colors["button_hover"]};
        border-radius: 4px;
    }}

    QTextEdit {{
        background-color: {colors["window"]};
        border: none;
        padding: 10px;
        selection-background-color: {colors["accent"]};
    }}
    
    # Область сообщений

    QScrollArea#MessageScrollArea {{
        background-color: {colors["window"]};
        border: none;
    }}

    QWidget#MessageListContent {{
        background-color: {colors["window"]};
    }}

    QFrame#MessageCard {{
        background-color: {colors["panel"]};
        border: 1px solid {colors["border"]};
        border-left: 4px solid {colors["accent"]};
        border-radius: 8px;
    }}

    QFrame#MessageCard[role="assistant"] {{
        border-left-color: {colors["accent"]};
    }}

    QFrame#MessageCard[role="user"] {{
        border-left-color: {colors["muted"]};
    }}

    QLabel#MessageRole {{
        color: {colors["muted"]};
        font-weight: 600;
    }}

    QLabel#MessageContent {{
        background-color: transparent;
        padding: 3px 0;
    }}

    QWidget#MessageActions {{
        background-color: transparent;
    }}

    QPushButton#MessageAction {{
        background-color: {colors["button"]};
        border: 1px solid {colors["border"]};
        padding: 6px 10px;
        border-radius: 5px;
    }}

    QPushButton#MessageAction:hover {{
        background-color: {colors["button_hover"]};
    }}

    QPushButton#MessageAction:disabled {{
        color: {colors["muted"]};
    }}

    QPlainTextEdit {{
        background-color: {colors["input"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        border-radius: 5px;
        padding: 8px;
    }}

    QSplitter::handle:horizontal {{
        width: 5px;
        background-color: {colors["border"]};
    }}

    QSplitter::handle:horizontal:hover {{
        background-color: {colors["accent"]};
    }}

    # Диалоговые окна
    QDialog,
    QMessageBox,
    QFileDialog,
    QInputDialog {{
        background-color: {colors["panel"]};
        color: {colors["text"]};
    }}

    QDialog QLabel,
    QMessageBox QLabel,
    QFileDialog QLabel,
    QInputDialog QLabel {{
        color: {colors["text"]};
    }}

    QDialog QLineEdit,
    QDialog QComboBox,
    QDialog QSpinBox {{
        background-color: {colors["input"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        border-radius: 5px;
        padding: 5px;
    }}

    QDialog QCheckBox {{
        color: {colors["text"]};
    }}

    QComboBox QAbstractItemView {{
        background-color: {colors["panel"]};
        color: {colors["text"]};
        selection-background-color: {colors["selected"]};
    }}

    QMenu {{
        background-color: {colors["panel"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        padding: 4px;
    }}

    QMenu::item {{
        padding: 7px 24px;
        border-radius: 4px;
    }}

    QMenu::item:selected {{
        background-color: {colors["selected"]};
    }}

    QStatusBar {{
        background-color: {colors["sidebar"]};
        color: {colors["muted"]};
    }}

    QScrollBar:vertical {{
        background-color: transparent;
        width: 9px;
        margin: 2px;
    }}

    QScrollBar::handle:vertical {{
        background-color: {colors["button_hover"]};
        border-radius: 4px;
        min-height: 25px;
    }}

    QScrollBar::add-line:vertical,
    QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    """