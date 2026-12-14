from shiboken6 import isValid

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QListWidgetItem

from ui.chat_components import ChatListRow


class ChatHistoryController:

    def __init__(
        self,
        *,
        chat_service,
        chat_list,
        history_nav_button,
        search_nav_button,
        search_input,
        current_chat_id_provider,
        on_chat_selected,
        on_chat_menu,
    ):
        self.chat_service = chat_service

        self.chat_list = chat_list
        self.history_nav_button = history_nav_button
        self.search_nav_button = search_nav_button
        self.search_input = search_input

        self.current_chat_id_provider = current_chat_id_provider

        self.on_chat_menu = on_chat_menu

        self.search_mode = False
        self.chat_rows = {}

        # Подключение событий списка и навигации.
        self.chat_list.currentItemChanged.connect(
            on_chat_selected
        )

        self.history_nav_button.clicked.connect(
            self.show_history
        )

        self.search_nav_button.clicked.connect(
            self.toggle_search
        )

        self.search_input.textChanged.connect(
            self.perform_search
        )

    # --------------------------------------------------
    # Обычная история
    # --------------------------------------------------

    def refresh_chat_list(self, selected_id=None):

        if selected_id is None:
            selected_id = self.current_chat_id_provider()

        self.chat_list.blockSignals(True)

        try:
            # Освобождаем ссылки на старые виджеты.
            self.chat_rows.clear()
            self.chat_list.clear()

            selected_item = None

            # Новые чаты отображаются первыми.
            chats = reversed(self.chat_service.get_chats())

            for chat in chats:

                chat_id = chat["id"]

                item = QListWidgetItem()
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    chat_id
                )
                item.setSizeHint(QSize(200, 42))

                self.chat_list.addItem(item)

                row = ChatListRow(
                    title=chat["title"],
                    on_select=lambda checked=False, item=item: (
                        self.chat_list.setCurrentItem(item)
                    ),
                    on_menu=lambda position, chat_id=chat_id: (
                        self.on_chat_menu(chat_id, position)
                    ),
                    parent=self.chat_list.viewport(),
                )

                self.chat_list.setItemWidget(item, row)
                self.chat_rows[chat_id] = row

                if chat_id == selected_id:
                    selected_item = item

            if selected_item is not None:
                self.chat_list.setCurrentItem(selected_item)

        finally:
            self.chat_list.blockSignals(False)

        self.update_selection()

    # --------------------------------------------------
    # Выбор чата
    # --------------------------------------------------

    def update_selection(self):

        current_chat_id = self.current_chat_id_provider()

        for chat_id, row in self.chat_rows.items():

            if not isValid(row):
                continue

            row.set_selected(
                chat_id == current_chat_id
            )

    # --------------------------------------------------
    # Обновление названия
    # --------------------------------------------------

    def update_chat_title(self, chat_id, title):

        row = self.chat_rows.get(chat_id)

        if row is not None and isValid(row):
            row.set_title(title)

        self.refresh_sidebar()

    # --------------------------------------------------
    # Обновление боковой панели
    # --------------------------------------------------

    def refresh_sidebar(self):

        if self.search_mode and self.search_input.text().strip():
            self.perform_search()
        else:
            self.refresh_chat_list()

    # --------------------------------------------------
    # Переключение истории и поиска
    # --------------------------------------------------

    def show_history(self):

        self.search_mode = False

        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.hide()
        self.search_input.blockSignals(False)

        self.history_nav_button.setChecked(True)
        self.search_nav_button.setChecked(False)

        self.refresh_chat_list()

    def toggle_search(self):

        if self.search_mode:
            self.show_history()
            return

        self.search_mode = True

        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.show()
        self.search_input.blockSignals(False)

        self.search_input.setFocus()

        self.history_nav_button.setChecked(False)
        self.search_nav_button.setChecked(True)

        self.refresh_chat_list()

    # --------------------------------------------------
    # Поиск
    # --------------------------------------------------

    def perform_search(self):

        if not self.search_mode:
            return

        query = self.search_input.text().strip()

        if not query:
            self.refresh_chat_list()
            return

        response = self.chat_service.search_chats(
            query,
            search_titles=True,
            search_messages=True,
            limit=50,
            offset=0,
        )

        self.chat_list.blockSignals(True)

        try:
            # Удаляем ссылки на старые ChatListRow.
            self.chat_rows.clear()
            self.chat_list.clear()

            selected_item = None
            current_chat_id = self.current_chat_id_provider()

            # Новые чаты отображаются первыми.
            for result in reversed(response["results"]):

                chat = result["chat"]

                for match in result["matches"]:

                    if match["field"] == "title":
                        match_label = "Название"

                    elif match["role"] == "user":
                        match_label = "Вы"

                    else:
                        match_label = "Ассистент"

                    item = QListWidgetItem(
                        f'{chat["title"]}\n'
                        f'{match_label}: {match["snippet"]}'
                    )

                    item.setSizeHint(QSize(220, 58))

                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        chat["id"]
                    )

                    # Сохраняем информацию о совпадении.
                    # Позже она пригодится для подсветки сообщения.
                    item.setData(
                        Qt.ItemDataRole.UserRole + 1,
                        match["message_id"]
                    )

                    item.setData(
                        Qt.ItemDataRole.UserRole + 2,
                        match["field"]
                    )

                    item.setData(
                        Qt.ItemDataRole.UserRole + 3,
                        match["match_start"]
                    )

                    item.setData(
                        Qt.ItemDataRole.UserRole + 4,
                        match["match_end"]
                    )

                    self.chat_list.addItem(item)

                    if (
                        chat["id"] == current_chat_id
                        and selected_item is None
                    ):
                        selected_item = item

            if selected_item is not None:
                self.chat_list.setCurrentItem(selected_item)

        finally:
            self.chat_list.blockSignals(False)