from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
)


class MessageEditDialog(QDialog):

    def __init__(self, content, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Редактирование сообщения")
        self.setMinimumSize(520, 300)

        layout = QVBoxLayout(self)

        layout.addWidget(
            QLabel("Изменить содержимое сообщения:")
        )

        self.editor = QPlainTextEdit()
        self.editor.setPlainText(content)

        layout.addWidget(self.editor, 1)

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Сохранить")
        self.cancel_button = QPushButton("Отмена")

        buttons.addStretch()
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.cancel_button)

        layout.addLayout(buttons)

        self.save_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

        app = QApplication.instance()

        if app is not None:
            self.setPalette(app.palette())
            self.setStyleSheet(app.styleSheet())

            self.setAttribute(
                Qt.WidgetAttribute.WA_StyledBackground,
                True,
            )

        self.editor.setFocus()

    def get_content(self):
        return self.editor.toPlainText()


class MessageDialogs:

    def __init__(self, parent=None):
        self.parent = parent

    def request_message_content(self, current_content):

        dialog = MessageEditDialog(
            current_content,
            self.parent,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        return dialog.get_content()

    def show_warning(self, title, message):

        from PySide6.QtWidgets import QMessageBox

        dialog = QMessageBox(self.parent)

        dialog.setWindowTitle(title)
        dialog.setText(message)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setStandardButtons(
            QMessageBox.StandardButton.Ok
        )

        app = QApplication.instance()

        if app is not None:
            dialog.setPalette(app.palette())
            dialog.setStyleSheet(app.styleSheet())

        dialog.exec()
        
    def confirm_delete_message(self, count):

        dialog = QMessageBox(self.parent)

        dialog.setWindowTitle("Удаление сообщений")
        dialog.setIcon(QMessageBox.Icon.Question)

        dialog.setText(
            "Удалить выбранное сообщение и все последующие сообщения?"
        )

        dialog.setInformativeText(
            f"Будет удалено сообщений: {count}."
        )

        dialog.setStandardButtons(
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        dialog.setDefaultButton(
            QMessageBox.StandardButton.No
        )

        app = QApplication.instance()

        if app is not None:
            dialog.setPalette(app.palette())
            dialog.setStyleSheet(app.styleSheet())

        return (
            dialog.exec()
            == QMessageBox.StandardButton.Yes
        )      