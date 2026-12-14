from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QInputDialog,
    QMenu,
    QMessageBox,
)


class ChatDialogs:

    BACKUP_FILTER = "Резервные копии чата (*.chatbackup.json)"

    def __init__(self, parent):
        self.parent = parent

    # --------------------------------------------------
    # Применение текущей темы
    # --------------------------------------------------

    @staticmethod
    def _apply_style(dialog):

        app = QApplication.instance()

        if app is None:
            return

        dialog.setPalette(app.palette())
        dialog.setStyleSheet(app.styleSheet())

        dialog.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

    # --------------------------------------------------
    # Меню чата
    # --------------------------------------------------

    def show_chat_menu(self, position):

        menu = QMenu(self.parent)
        self._apply_style(menu)

        rename_action = menu.addAction(
            "Редактировать название"
        )

        backup_action = menu.addAction(
            "Сделать backup"
        )

        menu.addSeparator()

        delete_action = menu.addAction(
            "Удалить из истории"
        )

        selected_action = menu.exec(position)

        if selected_action == rename_action:
            return "rename"

        if selected_action == backup_action:
            return "backup"

        if selected_action == delete_action:
            return "delete"

        return None

    # --------------------------------------------------
    # Переименование
    # --------------------------------------------------

    def request_chat_title(self, current_title):

        dialog = QInputDialog(self.parent)

        dialog.setWindowTitle("Название чата")
        dialog.setLabelText("Новое название:")

        dialog.setInputMode(
            QInputDialog.InputMode.TextInput
        )

        dialog.setTextValue(current_title)

        self._apply_style(dialog)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        return dialog.textValue()

    # --------------------------------------------------
    # Подтверждение удаления
    # --------------------------------------------------

    def confirm_delete_chat(self, title):

        dialog = QMessageBox(self.parent)

        dialog.setWindowTitle("Удаление чата")
        dialog.setIcon(QMessageBox.Icon.Question)

        dialog.setText(
            f'Удалить чат «{title}» из истории?'
        )

        dialog.setStandardButtons(
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        dialog.setDefaultButton(
            QMessageBox.StandardButton.No
        )

        self._apply_style(dialog)

        return (
            dialog.exec()
            == QMessageBox.StandardButton.Yes
        )

    # --------------------------------------------------
    # Выбор файла для Backup
    # --------------------------------------------------

    def choose_backup_export_path(self, suggested_name):

        dialog = QFileDialog(
            self.parent,
            "Создать резервную копию",
        )

        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptSave
        )

        dialog.setFileMode(
            QFileDialog.FileMode.AnyFile
        )

        dialog.setNameFilter(self.BACKUP_FILTER)
        dialog.setDefaultSuffix("chatbackup.json")

        # Используем окно Qt вместо системного диалога Windows,
        # чтобы сохранить общую тему приложения.
        dialog.setOption(
            QFileDialog.Option.DontUseNativeDialog,
            True,
        )

        dialog.selectFile(suggested_name)

        self._apply_style(dialog)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        selected_files = dialog.selectedFiles()

        if not selected_files:
            return None

        return selected_files[0]

    # --------------------------------------------------
    # Выбор файла для Restore
    # --------------------------------------------------

    def choose_backup_import_path(self):

        dialog = QFileDialog(
            self.parent,
            "Импортировать чат",
        )

        dialog.setAcceptMode(
            QFileDialog.AcceptMode.AcceptOpen
        )

        dialog.setFileMode(
            QFileDialog.FileMode.ExistingFile
        )

        dialog.setNameFilter(self.BACKUP_FILTER)

        dialog.setOption(
            QFileDialog.Option.DontUseNativeDialog,
            True,
        )

        self._apply_style(dialog)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        selected_files = dialog.selectedFiles()

        if not selected_files:
            return None

        return selected_files[0]

    # --------------------------------------------------
    # Информационные окна
    # --------------------------------------------------

    def show_warning(self, title, message):

        dialog = QMessageBox(self.parent)

        dialog.setWindowTitle(title)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setText(message)

        dialog.setStandardButtons(
            QMessageBox.StandardButton.Ok
        )

        self._apply_style(dialog)

        dialog.exec()

    def show_information(self, title, message):

        dialog = QMessageBox(self.parent)

        dialog.setWindowTitle(title)
        dialog.setIcon(QMessageBox.Icon.Information)
        dialog.setText(message)

        dialog.setStandardButtons(
            QMessageBox.StandardButton.Ok
        )

        self._apply_style(dialog)

        dialog.exec()