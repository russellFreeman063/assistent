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
            "assistant_bubble": "#2b3038",
            "user_bubble": "#304d70",
            "assistant_bubble_border": "#454b55",
            "user_bubble_border": "#45678f",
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
            "assistant_bubble": "#ffffff",
            "user_bubble": "#dce9ff",
            "assistant_bubble_border": "#d5d9e0",
            "user_bubble_border": "#bfd5f4",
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

    QWidget#LeftSidebar {{
        background-color: {colors["sidebar"]};
        border-right: 1px solid {colors["border"]};
    }}

    QWidget#SidebarHeader {{
        background-color: transparent;
    }}

    QLabel#SidebarBrand {{
        font-size: {font_size + 2}pt;
        font-weight: 600;
    }}

    QLabel#SidebarSectionTitle {{
        color: {colors["muted"]};
        font-size: 9pt;
        font-weight: 600;
        padding: 5px 3px;
    }}

    QFrame#SidebarDivider {{
        color: {colors["border"]};
        background-color: {colors["border"]};
        max-height: 1px;
        border: none;
    }}

    QPushButton#SidebarCollapseButton {{
        background-color: transparent;
        color: {colors["muted"]};
        border: none;
        border-radius: 7px;
        font-size: 19pt;
        padding: 0;
    }}

    QPushButton#SidebarCollapseButton:hover {{
        background-color: {colors["button"]};
        color: {colors["text"]};
    }}

    QWidget#HomePage {{
        background-color: {colors["window"]};
    }}

    QLabel#HomeTitle {{
        font-size: {font_size + 10}pt;
        font-weight: 600;
    }}

    QLabel#HomeDescription {{
        color: {colors["muted"]};
    }}

    QWidget#SearchOverlay {{
        background-color: rgba(0, 0, 0, 155);
    }}

    QFrame#SearchDialogCard {{
        background-color: COLORS_PANEL;
        border: 1px solid COLORS_BORDER;
        border-radius: 15px;
    }}

    QWidget#SearchHeader {{
        background-color: transparent;
    }}

    QLabel#SearchTitle {{
        font-size: TITLE_SIZE;
        font-weight: 600;
    }}

    QPushButton#SearchCloseButton {{
        background-color: transparent;
        color: {colors["muted"]};
        border: none;
        border-radius: 8px;
        font-size: 19pt;
        font-weight: 400;
        padding: 0px;
        min-width: 36px;
        max-width: 36px;
        min-height: 36px;
        max-height: 36px;
    }}

    QPushButton#SearchCloseButton:hover {{
        background-color: {colors["button"]};
        color: {colors["text"]};
    }}

    QLabel#SearchSectionLabel {{
        color: COLORS_MUTED;
        font-size: 9pt;
        font-weight: 600;
    }}

    QLineEdit#SearchQueryInput {{
        min-height: 24px;
        padding: 10px 12px;
        border-radius: 8px;
    }}

    QListWidget#SearchResults {{
        background-color: COLORS_INPUT;
        border: 1px solid COLORS_BORDER;
        border-radius: 8px;
        padding: 5px;
    }}

    QListWidget#SearchResults::item {{
        padding: 10px 12px;
        border-radius: 6px;
    }}

    QListWidget#SearchResults::item:selected {{
        background-color: COLORS_SELECTED;
        color: COLORS_TEXT;
    }}

    QPushButton#SearchOpenButton {{
        background-color: COLORS_ACCENT;
        color: white;
        font-weight: 600;
        padding: 9px 18px;
    }}

    QPushButton#SearchOpenButton:hover {{
        background-color: #4752c4;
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
        border-left: 3px solid transparent;
        padding: 9px 12px;
        min-height: 38px;
        text-align: left;
    }}

    QPushButton#NavigationButton:hover {{
        background-color: {colors["button"]};
    }}

    QPushButton#NavigationButton:checked {{
        background-color: {colors["selected"]};
        border-left: 3px solid {colors["accent"]};
    }}

    QPushButton#NavigationButton[collapsed="true"] {{
        text-align: center;
        padding: 8px 0;
        min-height: 44px;
    }}

    QPushButton#NewChatButton {{
        background-color: {colors["accent"]};
        color: white;
        font-weight: 600;
        padding: 10px 12px;
        min-height: 40px;
        text-align: left;
    }}

    QPushButton#NewChatButton:hover {{
        background-color: #4752c4;
    }}

    QPushButton#NewChatButton[collapsed="true"] {{
        text-align: center;
        padding: 8px 0;
        min-height: 44px;
    }}

    QPushButton#RestoreButton {{
        text-align: left;
        padding: 9px 12px;
        min-height: 38px;
    }}

    QPushButton#RestoreButton[collapsed="true"] {{
        text-align: center;
        padding: 8px 0;
        min-height: 44px;
    }}

    QListWidget#ChatHistoryList {{
        background-color: transparent;
        border: none;
        outline: none;
        padding: 2px;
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

    QListWidget::item:selected {{
        background-color: {colors["selected"]};
        color: {colors["text"]};
        border-radius: 6px;
    }}

    QWidget#ChatListRow {{
        background-color: transparent;
        border: 1px solid transparent;
        border-left: 4px solid transparent;
        border-radius: 6px;
    }}

    QWidget#ChatListRow[selected="true"] {{
        background-color: {colors["selected"]};
        border-color: {colors["accent"]};
    }}

    QPushButton#ChatRowTitle {{
        background-color: transparent;
        color: {colors["text"]};
        text-align: left;
        padding: 7px;
        border: none;
        border-radius: 4px;
    }}

    QPushButton#ChatRowTitle:hover {{
        background-color: {colors["button_hover"]};
    }}

    QPushButton#ChatRowTitle[selected="true"] {{
        background-color: transparent;
        color: {colors["text"]};
        font-weight: 600;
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
    
    /* Область сообщений */

    QScrollArea#MessageScrollArea {{
        background-color: {colors["window"]};
        border: none;
    }}

    QWidget#MessageListContent,
    QWidget#MessageRow,
    QWidget#MessageHeader,
    QWidget#MessageActions {{
        background-color: transparent;
    }}
    
    QFrame#MessageBubbleAssistant {{
        background-color: {colors["assistant_bubble"]};
        border: 1px solid {colors["assistant_bubble_border"]};
        border-radius: 12px;
    }}

    QFrame#MessageBubbleUser {{
        background-color: {colors["user_bubble"]};
        border: 1px solid {colors["user_bubble_border"]};
        border-radius: 12px;
    }}

    QFrame#MessageBubbleAssistant QLabel,
    QFrame#MessageBubbleUser QLabel {{
        background-color: transparent;
        border: none;
    }}

    QLabel#MessageRole {{
        color: {colors["muted"]};
        font-size: {max(9, font_size - 2)}pt;
        font-weight: 600;
    }}

    QLabel#MessageContent {{
        background-color: transparent;
        padding: 1px 0;
    }}

    QPushButton#MessageAction {{
        background-color: {colors["button"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        border-radius: 5px;
        padding: 3px 5px;
        font-size: 9pt;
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

    /* Диалоговые окна */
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