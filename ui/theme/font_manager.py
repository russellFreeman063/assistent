from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication


class FontManager:

    DEFAULT_FAMILY = "Segoe UI"
    DEFAULT_SIZE = 14

    def __init__(self, family=None):
        self.family = family or self.DEFAULT_FAMILY

    @staticmethod
    def normalize_size(font_size):

        try:
            font_size = int(font_size)
        except (TypeError, ValueError):
            font_size = FontManager.DEFAULT_SIZE

        return max(11, min(font_size, 22))

    def apply(self, font_size, message_view=None):

        app = QApplication.instance()

        if app is None:
            raise RuntimeError(
                "Невозможно применить шрифт: QApplication не создан"
            )

        font_size = self.normalize_size(font_size)

        font = QFont(self.family)
        font.setPointSize(font_size)

        app.setFont(font)

        if message_view is not None:
            message_view.setFont(font)