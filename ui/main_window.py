import logging


from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QSplitter,
    QWidget,
    QStackedWidget,
)

from ui.controllers.chat_history_controller import ChatHistoryController
from ui.controllers.settings_controller import SettingsController
from ui.controllers.application_controller import ApplicationController
from ui.controllers.hotkey_controller import HotkeyController
from ui.controllers.voice_controller import VoiceController
from ui.controllers.generation_controller import GenerationController
from ui.controllers.conversation_controller import ConversationController
from ui.controllers.chat_management_controller import ChatManagementController
from ui.pages.home_page import HomePage
from ui.pages.chat_page import ChatPage
from ui.pages.settings_page import SettingsPage
from ui.preferences.defaults import DEFAULT_UI_PREFERENCES
from ui.widgets.sidebar.left_sidebar import LeftSidebar
from ui.dialogs.chat_dialogs import ChatDialogs
from ui.controllers.message_controller import MessageController
from ui.controllers.tts_controller import TTSController
from ui.dialogs.message_dialogs import MessageDialogs
from ui.dialogs.search_dialog import SearchDialog
from ui.preferences.preferences_store import UIPreferencesStore


logger = logging.getLogger("voice_assistant.app")


class AssistantWindow(QMainWindow):

    def __init__(self, context):
        super().__init__()

        self.setWindowTitle("Локальный голосовой помощник")
        self.resize(1100, 700)
        self.setMinimumSize(800, 500)

        self.chat_backup_service = context.chat_backup_service
        self.chat_dialogs = ChatDialogs(self)

        # Прикладные сервисы
        self.assistant_service = context.assistant_service
        self.recording_service = context.recording_service
        self.engine_manager = context.engine_manager
        self.chat_service = context.chat_service
        self.conversation_service = context.conversation_service

        # Состояние интерфейса
        self.current_chat_id = None
        self.settings_service = context.settings_service

        self.ui_preferences_store = UIPreferencesStore(
            legacy_store=self.settings_service.store
        )

        self.application_controller = ApplicationController(
            assistant_service=self.assistant_service,
            conversation_service=self.conversation_service,
            recording_service=self.recording_service,
            parent=self,
        )

        self.application_controller.status.connect(
            self.statusBar().showMessage
        )

        self.application_controller.worker_finished.connect(
            self.on_worker_finished
        )

        self.application_controller.busy_changed.connect(
            self.on_busy_changed
)

        logging.getLogger("voice_assistant").info("Запуск приложения")

        self.hotkey_controller = HotkeyController(
            application=QApplication.instance(),
            recording_callback=self.toggle_recording,
            cancel_callback=self.cancel_current_action,
        )

        try:
            self.hotkey_controller.register_from_settings(
                primary_hotkey=self.settings_service.get("hotkey"),
                cancel_hotkey=self.settings_service.get("cancel_hotkey")
            )

        except Exception as exc:

            logger.exception("Ошибка регистрации горячих клавиш")

            self.statusBar().showMessage(
            f"Ошибка горячих клавиш: {exc}"
        )

        # --------------------------------------------------
        # Основной интерфейс
        # --------------------------------------------------

        central = QWidget()
        self.setCentralWidget(central)
        self.search_dialog = SearchDialog(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter = splitter
        self._expanded_sidebar_width = 290
        splitter.setHandleWidth(5)
        splitter.setChildrenCollapsible(False)

        # --------------------------------------------------
        # Боковая панель
        # --------------------------------------------------

        sidebar_collapsed = self.ui_preferences_store.get(
            "sidebar_collapsed"
        )

        self.left_sidebar = LeftSidebar(
            parent=self,
            collapsed=bool(sidebar_collapsed),
        )

        self.history_nav_button = self.left_sidebar.history_nav_button
        self.search_nav_button = self.left_sidebar.search_nav_button
        self.settings_button = self.left_sidebar.settings_button

        self.new_chat_button = self.left_sidebar.new_chat_button
        self.chat_list = self.left_sidebar.chat_list
        self.restore_button = self.left_sidebar.restore_button
        self.home_button = self.left_sidebar.home_button
        # --------------------------------------------------
        # Страница чата
        # --------------------------------------------------

        self.chat_page = ChatPage(
            thinking_enabled=bool(
                self.settings_service.get("thinking_enabled")
            ),
            parent=self,
        )

        # Сохраняем существующие обращения к элементам интерфейса.
        # Благодаря этому контроллеры менять не требуется.

        self.chat_title_button = self.chat_page.chat_title_button
        self.messages = self.chat_page.messages

        self.input_field = self.chat_page.input_field
        self.thinking_checkbox = self.chat_page.thinking_checkbox
        self.send_button = self.chat_page.send_button

        self.record_button = self.chat_page.record_button
        self.cancel_button = self.chat_page.cancel_button
        self.skip_button = self.chat_page.skip_button

        self.thinking_checkbox.toggled.connect(
            self.on_thinking_toggled
        )

        # Голосовой контроллер

        self.voice_controller = VoiceController(
            recording_service=self.recording_service,
            application_controller=self.application_controller,
            record_button=self.record_button,
            chat_id_provider=lambda: self.current_chat_id,
            status_callback=self.statusBar().showMessage,
            update_controls_callback=self.update_controls,
            thinking_provider=lambda: self.thinking_checkbox.isChecked(),
            parent=self,
        )

        # --------------------------------------------------
        # Страницы приложения
        # --------------------------------------------------

        self.home_page = HomePage()

        self.settings_page = SettingsPage(
            settings=self.settings_service,
            llm_configuration=(
                context.engine_configuration_service.get_llm_configuration()
            ),
            llm_default_configurations=(
                context.engine_configuration_service.get_default_llm_configurations()
            ),
            asr_configuration=(
                context.engine_configuration_service.get_asr_configuration()
            ),
            asr_default_configurations=(
                context.engine_configuration_service.get_default_asr_configurations()
            ),
            tts_configuration=(
                context.engine_configuration_service.get_tts_configuration()
            ),
            tts_default_configurations=(
                context.engine_configuration_service.get_default_tts_configuration()
            ),
            tts_provider_descriptors=(
                context.tts_factory.get_provider_descriptors()
            ),
            ui_preferences=self.ui_preferences_store,
            parent=self,
            
        )

        self.page_stack = QStackedWidget()
        self.page_stack.addWidget(self.home_page)
        self.page_stack.addWidget(self.chat_page)
        self.page_stack.addWidget(self.settings_page)

        # При запуске показываем главную страницу.
        self.page_stack.setCurrentWidget(self.home_page)

        # --------------------------------------------------
        # Общий разделитель
        # --------------------------------------------------

        splitter.addWidget(self.left_sidebar)
        splitter.addWidget(self.page_stack)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        initial_sidebar_width = (
            self.left_sidebar.COLLAPSED_WIDTH
            if self.left_sidebar.is_collapsed
            else self._expanded_sidebar_width
        )

        splitter.setSizes([
            initial_sidebar_width,
            1100 - initial_sidebar_width,
        ])

        main_layout.addWidget(splitter)

        self.left_sidebar.collapsed_changed.connect(
            self.on_sidebar_collapsed_changed
        )

        splitter.splitterMoved.connect(
            self.on_sidebar_splitter_moved
        )

        # Контроллер настроек
        self.settings_controller = SettingsController(
            settings_page=self.settings_page,
            page_stack=self.page_stack,
            settings_service=self.settings_service,
            engine_configuration_service=context.engine_configuration_service,
            hotkey_controller=self.hotkey_controller,
            message_view=self.messages,
            ui_preferences_store=self.ui_preferences_store,
            status_bar=self.statusBar(),
        )

        self.history_controller = ChatHistoryController(
            chat_service=self.chat_service,
            chat_list=self.chat_list,
            history_nav_button=self.history_nav_button,
            search_nav_button=self.search_nav_button,
            search_dialog=self.search_dialog,
            current_chat_id_provider=lambda: self.current_chat_id,
            on_chat_selected=lambda current, previous: (
                self.conversation_controller.on_chat_selected(
                    current,
                    previous
                )
            ),
            on_chat_menu=lambda chat_id, position: (
                self.chat_management_controller.show_chat_menu(
                chat_id,
                position,
                )
            ),
            on_search_result_selected=lambda item: (
                self.conversation_controller.on_chat_selected(
                    item,
                    None,
                )
            ),
        )

        self.conversation_controller = ConversationController(
            chat_service=self.chat_service,
            conversation_service=self.conversation_service,
            history_controller=self.history_controller,
            message_view=self.messages,
            chat_title_button=self.chat_title_button,
            current_chat_id_provider=lambda: self.current_chat_id,
            set_current_chat_id=lambda chat_id: setattr(
                self,
                "current_chat_id",
                chat_id,
            ),
            busy_provider=lambda: self.busy,
            recording_provider=lambda: self.recording,
            status_callback=self.statusBar().showMessage,
            on_chat_opened=self.show_chat_page,
        )

        self.home_page.new_chat_button.clicked.connect(
            self.conversation_controller.new_chat
        )

        self.application_controller.title_generated.connect(
            self.conversation_controller.on_title_generated
        )

        self.chat_management_controller = ChatManagementController(
            chat_service=self.chat_service,
            conversation_service=self.conversation_service,
            chat_backup_service=self.chat_backup_service,
            dialogs=self.chat_dialogs,
            history_controller=self.history_controller,
            conversation_controller=self.conversation_controller,
            current_chat_id_provider=lambda: self.current_chat_id,
            status_callback=self.statusBar().showMessage,
        )

        self.generation_controller = GenerationController(
            application_controller=self.application_controller,
            assistant_service=self.assistant_service,
            conversation_service=self.conversation_service,
            chat_service=self.chat_service,
            message_view=self.messages,
            input_field=self.input_field,
            skip_button=self.skip_button,
            current_chat_id_provider=lambda: self.current_chat_id,
            busy_provider=lambda: self.busy,
            recording_provider=lambda: self.recording,
            thinking_provider=lambda: self.thinking_checkbox.isChecked(),
            status_callback=self.statusBar().showMessage,
            on_chat_updated=self.conversation_controller.update_chat_title,
        )

        self.application_controller.transcript.connect(
            self.generation_controller.on_transcript
        )

        self.application_controller.assistant_started.connect(
            self.generation_controller.on_assistant_started
        )

        self.application_controller.token.connect(
            self.generation_controller.on_token
        )

        self.application_controller.answer_completed.connect(
            self.generation_controller.on_answer_completed
        )

        self.application_controller.error.connect(
            self.generation_controller.on_error
        )

        self.message_controller = MessageController(
            chat_service=self.chat_service,
            conversation_service=self.conversation_service,
            message_view=self.messages,
            dialogs=MessageDialogs(self),
            current_chat_id_provider=lambda: self.current_chat_id,
            is_busy_provider=lambda: self.busy or self.recording,
            on_chat_updated=self.conversation_controller.update_chat_title,
            on_regenerate=self.generation_controller.regenerate_answer,
            status_bar=self.statusBar(),
        )

        self.tts_controller = TTSController(
            tts_service=context.tts_service,
            message_view=self.messages,
            status_callback=self.statusBar().showMessage,
            parent=self,
        )

        # --------------------------------------------------
        # Подключение кнопок
        # --------------------------------------------------

        self.send_button.clicked.connect(
            self.generation_controller.send_text
        )

        self.input_field.returnPressed.connect(
            self.generation_controller.send_text
        )

        self.record_button.clicked.connect(
            self.voice_controller.toggle_recording
        )

        self.cancel_button.clicked.connect(
            self.voice_controller.cancel_recording
        )

        self.skip_button.clicked.connect(
            self.generation_controller.skip_response
        )

        self.home_button.clicked.connect(
            self.show_home_page
        )

        self.new_chat_button.clicked.connect(
            self.conversation_controller.new_chat
        )

        self.restore_button.clicked.connect(
            self.chat_management_controller.restore_chat
        )

        self.settings_button.clicked.connect(
            self.settings_controller.open_page
        )

        self.chat_title_button.clicked.connect(
            self.chat_management_controller.rename_current_chat
        )

        self.settings_controller.apply_theme()

        # Начальное состояние
        self.cancel_button.setEnabled(False)
        self.skip_button.setEnabled(False)

        self.statusBar().showMessage("Запуск приложения...")

        # Восстанавливаем историю
        self.conversation_controller.initialize_history()

    @property
    def busy(self):
        return self.application_controller.busy

    # --------------------------------------------------
    # Запуск рабочего потока
    # --------------------------------------------------

    def on_busy_changed(self, busy):
        self.update_controls()

    # --------------------------------------------------
    # Запись с микрофона
    # --------------------------------------------------

    def toggle_recording(self):
        self.voice_controller.toggle_recording()

    def cancel_recording(self):
        self.voice_controller.cancel_recording()

    def cancel_current_action(self):

        logger.info("Получена команда отмены текущего действия")

        if self.recording:
            self.cancel_recording()

        elif self.busy:
            self.generation_controller.skip_response()

    @property
    def recording(self):
        return self.voice_controller.recording

    def on_worker_finished(self):

        logger.info("Рабочий поток завершён")

        self.messages.cancel_streaming_message()

        # Голосовой контроллер обрабатывает завершение
        # подготовки записи и ожидающее аудио.
        if self.voice_controller.on_worker_finished():
            return

        self.update_controls()

    def update_controls(self):

        ready = not self.busy and not self.recording

        self.chat_list.setEnabled(ready)
        self.new_chat_button.setEnabled(ready)
        self.restore_button.setEnabled(ready)
        self.thinking_checkbox.setEnabled(ready)

        self.search_dialog.query_input.setEnabled(ready)
        self.search_dialog.results_list.setEnabled(ready)

        self.search_dialog.open_button.setEnabled(
            ready
            and self.search_dialog.results_list.currentItem() is not None
        )

        self.send_button.setEnabled(ready)
        self.input_field.setEnabled(ready)

        self.chat_title_button.setEnabled(
            ready and self.current_chat_id is not None
        )

        self.record_button.setEnabled(not self.busy)
        self.cancel_button.setEnabled(self.recording)

        if not self.busy:
            self.skip_button.setEnabled(False)

        self.messages.set_actions_enabled(ready)

    def show_home_page(self):
        self.page_stack.setCurrentWidget(self.home_page)

    def show_chat_page(self):
        self.page_stack.setCurrentWidget(self.chat_page)


    # --------------------------------------------------
    # Закрытие приложения
    # --------------------------------------------------

    def closeEvent(self, event):

        logger.info("Начинается закрытие приложения")

        # Отключаем горячие клавиши
        self.hotkey_controller.close()

        # Останавливаем голосовой контроллер.
        self.voice_controller.shutdown()

        # Останавливаем рабочий поток
        try:
            self.application_controller.shutdown()

        except Exception:
            logger.exception(
                "Ошибка завершения рабочего потока"
            )

        # Освобождаем ресурсы записи.
        try:
            self.recording_service.shutdown()

        except Exception:
            logger.exception(
                "Ошибка освобождения ресурсов записи"
            )

        # Останавливаем озвучивание и освобождаем TTS lease.
        try:
            self.tts_controller.shutdown()

        except Exception:
            logger.exception(
                "Ошибка остановки TTS при закрытии приложения"
            )
            
        # Останавливаем EngineManager и выгружаем модели.
        try:
            self.engine_manager.shutdown()

        except Exception:
            logger.exception(
                "Ошибка остановки EngineManager"
            )

        logger.info("Приложение закрывается")

        event.accept()

    def on_thinking_toggled(self, enabled: bool):
        try:
            self.settings_service.update_settings({
                "thinking_enabled": enabled,
            })

        except Exception as exc:
            logger.exception(
                "Не удалось сохранить настройку Thinking"
            )

            self.statusBar().showMessage(
                f"Не удалось сохранить настройку Thinking: {exc}"
            )

            self.thinking_checkbox.blockSignals(True)
            self.thinking_checkbox.setChecked(
                bool(self.settings_service.get("thinking_enabled"))
            )
            self.thinking_checkbox.blockSignals(False)

    def on_sidebar_splitter_moved(self, position, index):

        if not self.left_sidebar.is_collapsed:
            self._expanded_sidebar_width = max(
                position,
                self.left_sidebar.EXPANDED_MIN_WIDTH,
            )


    def on_sidebar_collapsed_changed(self, collapsed):

        sizes = self.main_splitter.sizes()
        total_width = max(sum(sizes), self.width())

        if collapsed:
            sidebar_width = self.left_sidebar.COLLAPSED_WIDTH
        else:
            sidebar_width = max(
                self._expanded_sidebar_width,
                self.left_sidebar.EXPANDED_MIN_WIDTH,
            )

        self.main_splitter.setSizes([
            sidebar_width,
            max(1, total_width - sidebar_width),
        ])

        try:
            self.ui_preferences_store.update_preferences({
                "sidebar_collapsed": collapsed,
            })

        except Exception as exc:
            logger.exception(
                "Не удалось сохранить состояние боковой панели"
            )

            self.statusBar().showMessage(
                f"Не удалось сохранить состояние панели: {exc}"
            )
