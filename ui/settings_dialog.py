from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QLineEdit,
    QSpinBox,
)


class HotkeyInput(QLineEdit):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setReadOnly(True)
        self.setPlaceholderText("Нажмите сочетание клавиш...")

    def keyPressEvent(self, event):

        key = event.key()
        modifiers = event.modifiers()

        if key in (
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta
        ):
            return

        sequence = QKeySequence(
            int(modifiers.value) | key
        )

        self.setText(sequence.toString())


class SettingsDialog(QDialog):

    def __init__(self, settings, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Настройки")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)

        # Внешний вид

        layout.addWidget(QLabel("Внешний вид"))

        layout.addWidget(QLabel("Тема"))

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Тёмная", "dark")
        self.theme_combo.addItem("Светлая", "light")

        theme = settings.get("theme") or "dark"

        theme_index = self.theme_combo.findData(theme)

        if theme_index >= 0:
            self.theme_combo.setCurrentIndex(theme_index)

        layout.addWidget(self.theme_combo)

        layout.addWidget(QLabel("Размер шрифта"))

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(11, 22)
        font_size = settings.get("font_size")

        self.font_size_spin.setValue(
            int(font_size) if font_size is not None else 14
        )

        layout.addWidget(self.font_size_spin)

        layout.addSpacing(12)

        # Горячие клавиши

        layout.addWidget(QLabel("Начать / завершить запись"))

        self.hotkey_input = HotkeyInput()
        self.hotkey_input.setText(settings.get("hotkey"))
        layout.addWidget(self.hotkey_input)

        layout.addWidget(
            QLabel("Отмена записи / остановка ответа")
        )

        self.cancel_hotkey_input = HotkeyInput()
        self.cancel_hotkey_input.setText(
            settings.get("cancel_hotkey")
        )
        layout.addWidget(self.cancel_hotkey_input)

        # Звуки и диагностика

        self.sound_checkbox = QCheckBox(
            "Проигрывать сигналы начала и окончания записи"
        )
        self.sound_checkbox.setChecked(
            settings.get("sounds_enabled")
        )
        layout.addWidget(self.sound_checkbox)

        self.diagnostics_checkbox = QCheckBox(
            "Вести журнал диагностики (для разработки и тестирования)"
        )
        self.diagnostics_checkbox.setChecked(
            settings.get("diagnostics_enabled")
        )
        layout.addWidget(self.diagnostics_checkbox)

        layout.addStretch()

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Сохранить")
        self.close_button = QPushButton("Отмена")

        buttons.addWidget(self.save_button)
        buttons.addWidget(self.close_button)

        layout.addLayout(buttons)

        self.save_button.clicked.connect(self.accept)
        self.close_button.clicked.connect(self.reject)

    def get_values(self):
        return (
            self.hotkey_input.text(),
            self.cancel_hotkey_input.text(),
            self.sound_checkbox.isChecked(),
            self.diagnostics_checkbox.isChecked(),
            self.theme_combo.currentData(),
            self.font_size_spin.value(),
        )
