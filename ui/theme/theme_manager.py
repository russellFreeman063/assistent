import json
import re

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


class ThemeManager:

    REQUIRED_COLORS = {
        "window",
        "sidebar",
        "panel",
        "input",
        "button",
        "button_hover",
        "selected",
        "accent",
        "accent_hover",
        "text",
        "muted",
        "border",
        "assistant_bubble",
        "user_bubble",
        "assistant_bubble_border",
        "user_bubble_border",
    }

    STYLE_FILES = (
        "base.qss",
        "widgets.qss",
        "sidebar.qss",
        "home.qss",
        "search.qss",
        "chat.qss",
        "messages.qss",
        "dialogs.qss",
        "settings.qss",
    )

    def __init__(self, resource_dir=None):

        self.resource_dir = (
            Path(resource_dir)
            if resource_dir is not None
            else Path(__file__).resolve().parent
        )

        self.palettes_dir = self.resource_dir / "palettes"
        self.styles_dir = self.resource_dir / "styles"

    @staticmethod
    def normalize_theme(theme):

        if theme not in ("dark", "light"):
            return "dark"

        return theme

    def load_palette(self, theme="dark"):

        theme = self.normalize_theme(theme)

        path = self.palettes_dir / f"{theme}.json"

        with path.open("r", encoding="utf-8") as file:
            colors = json.load(file)

        if not isinstance(colors, dict):
            raise ValueError("Файл палитры должен содержать объект JSON")

        missing = self.REQUIRED_COLORS - set(colors)

        if missing:
            raise ValueError(
                f"В палитре {theme} отсутствуют цвета: "
                f"{', '.join(sorted(missing))}"
            )

        return colors

    @staticmethod
    def normalize_font_size(font_size):

        try:
            font_size = int(font_size)
        except (TypeError, ValueError):
            font_size = 14

        return max(11, min(font_size, 22))

    def build_stylesheet(
        self,
        theme="dark",
        font_size=14,
        font_family="Segoe UI",
    ):

        theme = self.normalize_theme(theme)
        font_size = self.normalize_font_size(font_size)

        colors = self.load_palette(theme)

        stylesheet = "\n\n".join(
            (self.styles_dir / filename).read_text(
                encoding="utf-8"
            )
            for filename in self.STYLE_FILES
        )

        replacements = {
            f"@{key}@": str(value)
            for key, value in colors.items()
        }

        replacements.update({
            "@font_family@": font_family,
            "@font_size_pt@": f"{font_size}pt",
            "@font_size_plus_2_pt@": f"{font_size + 2}pt",
            "@font_size_plus_10_pt@": f"{font_size + 10}pt",
            "@font_size_plus_2_px@": f"{font_size + 2}px",
            "@message_role_font_size_pt@": (
                f"{max(9, font_size - 2)}pt"
            ),
        })

        for token, value in replacements.items():
            stylesheet = stylesheet.replace(token, value)

        unresolved = re.findall(
            r"@[A-Za-z_][A-Za-z0-9_]*@",
            stylesheet,
        )

        if unresolved:
            raise ValueError(
                "Не удалось заменить токены QSS: "
                + ", ".join(sorted(set(unresolved)))
            )

        return stylesheet

    @staticmethod
    def _build_qpalette(colors):

        palette = QPalette()

        palette.setColor(
            QPalette.ColorRole.Window,
            QColor(colors["window"]),
        )

        palette.setColor(
            QPalette.ColorRole.WindowText,
            QColor(colors["text"]),
        )

        palette.setColor(
            QPalette.ColorRole.Base,
            QColor(colors["input"]),
        )

        palette.setColor(
            QPalette.ColorRole.AlternateBase,
            QColor(colors["panel"]),
        )

        palette.setColor(
            QPalette.ColorRole.Text,
            QColor(colors["text"]),
        )

        palette.setColor(
            QPalette.ColorRole.Button,
            QColor(colors["button"]),
        )

        palette.setColor(
            QPalette.ColorRole.ButtonText,
            QColor(colors["text"]),
        )

        palette.setColor(
            QPalette.ColorRole.Highlight,
            QColor(colors["accent"]),
        )

        palette.setColor(
            QPalette.ColorRole.HighlightedText,
            QColor("#ffffff"),
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipBase,
            QColor(colors["panel"]),
        )

        palette.setColor(
            QPalette.ColorRole.ToolTipText,
            QColor(colors["text"]),
        )

        return palette

    def apply(
        self,
        theme="dark",
        font_size=14,
        font_family="Segoe UI",
    ):

        app = QApplication.instance()

        if app is None:
            raise RuntimeError(
                "Невозможно применить тему: QApplication не создан"
            )

        theme = self.normalize_theme(theme)
        font_size = self.normalize_font_size(font_size)

        colors = self.load_palette(theme)

        app.setStyle("Fusion")
        app.setPalette(self._build_qpalette(colors))

        app.setStyleSheet(
            self.build_stylesheet(
                theme=theme,
                font_size=font_size,
                font_family=font_family,
            )
        )