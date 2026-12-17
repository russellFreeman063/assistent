from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


from ui.preferences.defaults import DEFAULT_UI_PREFERENCES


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


class SettingsPage(QWidget):
    save_requested = Signal()

    def __init__(
        self,
        settings,
        ui_preferences,
        llm_configuration,
        llm_default_configurations,
        asr_configuration,
        asr_default_configurations,
        tts_configuration,
        tts_default_configurations,
        parent=None,
    ):
        super().__init__(parent)

        self.setObjectName("SettingsPage")

        self.llm_default_configurations = llm_default_configurations
        self._reset_llm_providers = set()

        self.asr_default_configurations = asr_default_configurations

        self.asr_provider = asr_configuration.get(
            "provider",
            "faster_whisper",
        )

        self.tts_default_configurations = tts_default_configurations

        layout = QVBoxLayout(self)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self._build_general_tab(
            settings,
            ui_preferences,
        )
        self._build_llm_tab(llm_configuration)
        self._build_asr_tab(asr_configuration)

        self._build_tts_tab(tts_configuration)

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Сохранить")

        buttons.addStretch()
        buttons.addWidget(self.save_button)

        layout.addLayout(buttons)

        self.save_button.clicked.connect(
            self.save_requested.emit
        )

    @staticmethod
    def _to_int(value, default):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _to_float(value, default):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    # --------------------------------------------------
    # Общие настройки
    # --------------------------------------------------

    def _build_general_tab(self, settings, ui_preferences):

        page = QWidget()
        layout = QVBoxLayout(page)

        # Внешний вид

        layout.addWidget(QLabel("Внешний вид"))
        layout.addWidget(QLabel("Тема"))

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Тёмная", "dark")
        self.theme_combo.addItem("Светлая", "light")

        theme = (
            ui_preferences.get("theme")
            or DEFAULT_UI_PREFERENCES["theme"]
        )

        theme_index = self.theme_combo.findData(theme)

        if theme_index >= 0:
            self.theme_combo.setCurrentIndex(theme_index)

        layout.addWidget(self.theme_combo)

        layout.addWidget(QLabel("Размер шрифта"))

        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(11, 22)

        font_size = ui_preferences.get("font_size")

        self.font_size_spin.setValue(
            self._to_int(
                font_size,
                DEFAULT_UI_PREFERENCES["font_size"],
            )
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

        self.tabs.addTab(page, "Общие")

    # --------------------------------------------------
    # Настройки LLM
    # --------------------------------------------------

    def _build_llm_tab(self, configuration):

        page = QWidget()
        layout = QVBoxLayout(page)

        providers = configuration.get("providers", {})

        # Выбор провайдера

        provider_form = QFormLayout()

        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Ollama", "ollama")
        self.provider_combo.addItem(
            "llama.cpp (GGUF)",
            "llama_cpp"
        )

        selected_provider = configuration.get(
            "provider",
            "ollama"
        )

        provider_index = self.provider_combo.findData(
            selected_provider
        )

        if provider_index >= 0:
            self.provider_combo.setCurrentIndex(provider_index)

        provider_form.addRow(
            "Провайдер:",
            self.provider_combo
        )

        layout.addLayout(provider_form)

        self.provider_stack = QStackedWidget()

        self._build_ollama_page(
            providers.get("ollama", {})
        )

        self._build_llama_cpp_page(
            providers.get("llama_cpp", {})
        )

        layout.addWidget(self.provider_stack)

        self.provider_combo.currentIndexChanged.connect(
            self.provider_stack.setCurrentIndex
        )

        self.provider_stack.setCurrentIndex(
            self.provider_combo.currentIndex()
        )

        layout.addStretch()

        # Сброс параметров выбранного провайдера.

        reset_layout = QHBoxLayout()

        reset_layout.addWidget(
            QLabel("Восстановить исходные параметры провайдера:")
        )

        reset_layout.addStretch()

        self.llm_defaults_button = QPushButton("По умолчанию")

        self.llm_defaults_button.clicked.connect(
            self.reset_llm_provider_defaults
        )

        reset_layout.addWidget(self.llm_defaults_button)

        layout.addLayout(reset_layout)

        layout.addWidget(
            QLabel(
                "Изменения параметров LLM вступят в силу "
                "после перезапуска приложения."
            )
        )

        self.tabs.addTab(page, "Языковая модель")

        # --------------------------------------------------
    # Настройки распознавания речи
    # --------------------------------------------------

    def _build_asr_tab(self, configuration):

        page = QWidget()
        layout = QVBoxLayout(page)

        providers = configuration.get("providers", {})

        provider_settings = providers.get(
            self.asr_provider,
            {},
        )

        form = QFormLayout()

        # Включение ASR

        self.asr_enabled_checkbox = QCheckBox(
            "Использовать распознавание речи"
        )

        self.asr_enabled_checkbox.setChecked(
            configuration.get("enabled", True)
        )

        form.addRow(
            "",
            self.asr_enabled_checkbox,
        )

        # Модель

        self.asr_model_combo = QComboBox()
        self.asr_model_combo.setEditable(True)

        self.asr_model_combo.addItems([
            "tiny",
            "base",
            "small",
            "medium",
            "large-v1",
            "large-v2",
            "large-v3",
            "large-v3-turbo",
        ])

        self.asr_model_combo.setCurrentText(
            str(provider_settings.get("model_size", "small"))
        )

        self.asr_model_combo.setToolTip(
            "Можно выбрать стандартную модель или ввести "
            "собственный путь к модели."
        )

        form.addRow(
            "Модель:",
            self.asr_model_combo,
        )

        # Устройство

        self.asr_device_combo = QComboBox()

        self.asr_device_combo.addItem(
            "Автоматически",
            "auto",
        )

        self.asr_device_combo.addItem(
            "Процессор (CPU)",
            "cpu",
        )

        self.asr_device_combo.addItem(
            "Видеокарта (CUDA)",
            "cuda",
        )

        device_index = self.asr_device_combo.findData(
            provider_settings.get("device", "cuda")
        )

        if device_index >= 0:
            self.asr_device_combo.setCurrentIndex(device_index)

        self.asr_device_combo.setToolTip(
            "Автоматический выбор устройства либо "
            "принудительное использование CPU или CUDA."
        )

        form.addRow(
            "Устройство:",
            self.asr_device_combo,
        )

        # Тип вычислений

        self.asr_compute_combo = QComboBox()

        compute_options = [
            ("По умолчанию", "default"),
            ("Автоматически", "auto"),
            ("float32", "float32"),
            ("float16", "float16"),
            ("bfloat16", "bfloat16"),
            ("int16", "int16"),
            ("int8", "int8"),
            ("int8_float32", "int8_float32"),
            ("int8_float16", "int8_float16"),
            ("int8_bfloat16", "int8_bfloat16"),
        ]

        for label, value in compute_options:
            self.asr_compute_combo.addItem(label, value)

        compute_index = self.asr_compute_combo.findData(
            provider_settings.get("compute_type", "int8")
        )

        if compute_index >= 0:
            self.asr_compute_combo.setCurrentIndex(compute_index)

        self.asr_compute_combo.setToolTip(
            "Тип вычислений CTranslate2. Некоторые типы "
            "поддерживаются не всеми устройствами."
        )

        form.addRow(
            "Тип вычислений:",
            self.asr_compute_combo,
        )

        # Язык

        self.asr_language_input = QLineEdit(
            str(provider_settings.get("language") or "auto")
        )

        self.asr_language_input.setPlaceholderText(
            "ru, en или auto"
        )

        self.asr_language_input.setToolTip(
            "Код языка, например ru или en. "
            "auto — автоматическое определение языка."
        )

        form.addRow(
            "Язык:",
            self.asr_language_input,
        )

        # Beam size

        self.asr_beam_size_spin = QSpinBox()
        self.asr_beam_size_spin.setRange(1, 20)
        self.asr_beam_size_spin.setValue(
            self._to_int(
                provider_settings.get("beam_size"),
                5,
            )
        )

        self.asr_beam_size_spin.setToolTip(
            "Количество вариантов, рассматриваемых при поиске. "
            "Большее значение может повысить качество, "
            "но увеличить время распознавания."
        )

        form.addRow(
            "Beam size:",
            self.asr_beam_size_spin,
        )

        # Только локальные файлы

        self.asr_local_files_checkbox = QCheckBox(
            "Использовать только локально доступные модели"
        )

        self.asr_local_files_checkbox.setChecked(
            provider_settings.get("local_files_only", True)
        )

        self.asr_local_files_checkbox.setToolTip(
            "Если отключено, Faster Whisper сможет загрузить "
            "модель при первом использовании."
        )

        form.addRow(
            "",
            self.asr_local_files_checkbox,
        )

        layout.addLayout(form)

        # Сброс настроек

        reset_layout = QHBoxLayout()

        reset_layout.addStretch()

        self.asr_defaults_button = QPushButton(
            "По умолчанию"
        )

        self.asr_defaults_button.clicked.connect(
            self.reset_asr_defaults
        )

        reset_layout.addWidget(
            self.asr_defaults_button
        )

        layout.addLayout(reset_layout)

        layout.addWidget(
            QLabel(
                "Изменения настроек Whisper вступят в силу "
                "после следующего запуска приложения."
            )
        )

        layout.addStretch()

        self.tabs.addTab(
            page,
            "Распознавание речи",
        )

    # --------------------------------------------------
    # Настройки синтеза речи
    # --------------------------------------------------

    def _build_tts_tab(self, configuration):

        page = QWidget()
        layout = QVBoxLayout(page)

        form = QFormLayout()

        self.tts_enabled_checkbox = QCheckBox(
            "Использовать синтез речи"
        )
        self.tts_enabled_checkbox.setChecked(
            configuration.get("enabled", True)
        )

        form.addRow(
            "",
            self.tts_enabled_checkbox,
        )

        # Выбор провайдера

        providers = configuration.get("providers", {})

        self.tts_provider_combo = QComboBox()
        self.tts_provider_stack = QStackedWidget()
        self.tts_provider_widgets = {}

        for provider, settings in providers.items():

            if not isinstance(settings, dict):
                continue

            self.tts_provider_combo.addItem(
                provider.replace("_", " ").title(),
                provider,
            )

            self._build_tts_provider_page(
                provider,
                settings,
            )

        provider_index = self.tts_provider_combo.findData(
            configuration.get("provider")
        )

        if self.tts_provider_combo.count():

            if provider_index < 0:
                provider_index = 0

            self.tts_provider_combo.setCurrentIndex(
                provider_index
            )

            self.tts_provider_stack.setCurrentIndex(
                provider_index
            )

        else:
            self.tts_provider_combo.setEnabled(False)

            self.tts_provider_stack.addWidget(
                QLabel("Нет доступных конфигураций TTS-провайдеров.")
            )

        self.tts_provider_combo.currentIndexChanged.connect(
            self.tts_provider_stack.setCurrentIndex
        )

        form.addRow(
            "Провайдер:",
            self.tts_provider_combo,
        )

        layout.addLayout(form)
        layout.addWidget(self.tts_provider_stack)

        # Сброс параметров

        reset_layout = QHBoxLayout()
        reset_layout.addStretch()

        self.tts_defaults_button = QPushButton(
            "Параметры по умолчанию"
        )

        self.tts_defaults_button.clicked.connect(
            self.reset_tts_provider_defaults
        )

        reset_layout.addWidget(
            self.tts_defaults_button
        )

        layout.addLayout(reset_layout)

        layout.addWidget(
            QLabel(
                "Изменения настроек TTS вступят в силу "
                "после перезапуска приложения."
            )
        )

        layout.addStretch()

        self.tabs.addTab(
            page,
            "Синтез речи",
        )

    def _build_tts_provider_page(self, provider, settings):

        page = QWidget()
        form = QFormLayout(page)

        editors = {}

        for key, value in settings.items():

            editor = self._create_tts_setting_editor(
                key,
                value,
            )

            form.addRow(
                self._tts_setting_label(key),
                editor,
            )

            editors[key] = editor

        self.tts_provider_widgets[provider] = editors

        self.tts_provider_stack.addWidget(page)

    @staticmethod
    def _tts_setting_label(key):

        labels = {
            "repo_or_dir": "Репозиторий / каталог:",
            "model": "Модель:",
            "model_version": "Версия модели:",
            "language": "Язык:",
            "speaker": "Голос:",
            "sample_rate": "Частота дискретизации:",
            "device": "Устройство:",
        }

        return labels.get(
            key,
            key.replace("_", " ").capitalize() + ":",
        )

    @staticmethod
    def _create_tts_setting_editor(key, value):

        if isinstance(value, bool):

            editor = QCheckBox()
            editor.setChecked(value)

        elif type(value) is int:

            editor = QSpinBox()

            minimum = (
                1 if key == "sample_rate"
                else -2147483648
            )

            editor.setRange(
                minimum,
                2147483647,
            )

            editor.setValue(value)

        elif type(value) is float:

            editor = QDoubleSpinBox()
            editor.setRange(-1000000000, 1000000000)
            editor.setDecimals(6)
            editor.setValue(value)

        elif isinstance(value, str) or value is None:

            editor = QLineEdit(
                "" if value is None else value
            )

            editor.setProperty(
                "tts_original_none",
                value is None,
            )

        else:
            raise TypeError(
                f"Неподдерживаемый тип параметра TTS: {key}"
            )

        return editor

    @staticmethod
    def _read_tts_setting_value(editor):

        if isinstance(editor, QCheckBox):
            return editor.isChecked()

        if isinstance(editor, QDoubleSpinBox):
            return editor.value()

        if isinstance(editor, QSpinBox):
            return editor.value()

        if isinstance(editor, QLineEdit):

            value = editor.text().strip()

            if not value and editor.property("tts_original_none"):
                return None

            return value

        raise TypeError("Неизвестный редактор параметра TTS.")

    @staticmethod
    def _set_tts_setting_value(editor, value):

        if isinstance(editor, QCheckBox):
            editor.setChecked(value)

        elif isinstance(editor, QDoubleSpinBox):
            editor.setValue(value)

        elif isinstance(editor, QSpinBox):
            editor.setValue(value)

        elif isinstance(editor, QLineEdit):

            editor.setText(
                "" if value is None else str(value)
            )

            editor.setProperty(
                "tts_original_none",
                value is None,
            )

    def get_tts_configuration(self):

        provider = self.tts_provider_combo.currentData()

        editors = self.tts_provider_widgets.get(
            provider,
            {},
        )

        provider_settings = {
            key: self._read_tts_setting_value(editor)
            for key, editor in editors.items()
        }

        return {
            "provider": provider,
            "provider_settings": provider_settings,
            "enabled": self.tts_enabled_checkbox.isChecked(),
        }

    def reset_tts_provider_defaults(self):

        provider = self.tts_provider_combo.currentData()

        defaults = self.tts_default_configurations.get(
            "providers",
            {},
        ).get(provider)

        if not isinstance(defaults, dict):
            return

        editors = self.tts_provider_widgets.get(
            provider,
            {},
        )

        for key, editor in editors.items():

            if key in defaults:
                self._set_tts_setting_value(
                    editor,
                    defaults[key],
                )

    def _build_ollama_page(self, configuration):

        page = QWidget()
        form = QFormLayout(page)

        self.ollama_url_input = QLineEdit(
            str(configuration.get("url", "http://127.0.0.1:11434/api/chat"))
        )

        self.ollama_model_input = QLineEdit(
            str(configuration.get("model", "qwen32k:latest"))
        )

        self.ollama_timeout_spin = QSpinBox()
        self.ollama_timeout_spin.setRange(1, 600)
        self.ollama_timeout_spin.setValue(
            self._to_int(configuration.get("timeout"), 180)
        )

        form.addRow("Адрес API:", self.ollama_url_input)
        form.addRow("Модель:", self.ollama_model_input)
        form.addRow("Таймаут, секунд:", self.ollama_timeout_spin)

        self.provider_stack.addWidget(page)

    def _build_llama_cpp_page(self, configuration):

        page = QWidget()
        form = QFormLayout(page)

        # Путь к GGUF

        self.llama_model_path_input = QLineEdit(
            str(configuration.get("model_path", ""))
        )

        self.llama_browse_button = QPushButton("Обзор...")

        model_path_layout = QHBoxLayout()
        model_path_layout.addWidget(
            self.llama_model_path_input,
            1
        )
        model_path_layout.addWidget(
            self.llama_browse_button
        )

        model_path_widget = QWidget()
        model_path_widget.setLayout(model_path_layout)

        self.llama_browse_button.clicked.connect(
            self._browse_gguf_model
        )

        form.addRow("Файл GGUF:", model_path_widget)

        # Контекст и обработка

        self.llama_n_ctx_spin = QSpinBox()
        self.llama_n_ctx_spin.setRange(512, 131072)
        self.llama_n_ctx_spin.setSingleStep(512)
        self.llama_n_ctx_spin.setValue(
            self._to_int(configuration.get("n_ctx"), 4096)
        )
        self.llama_n_ctx_spin.setToolTip(
            "Размер контекста модели в токенах."
        )

        self.llama_n_batch_spin = QSpinBox()
        self.llama_n_batch_spin.setRange(32, 8192)
        self.llama_n_batch_spin.setValue(
            self._to_int(configuration.get("n_batch"), 512)
        )

        self.llama_n_threads_spin = QSpinBox()
        self.llama_n_threads_spin.setRange(0, 256)
        self.llama_n_threads_spin.setValue(
            self._to_int(configuration.get("n_threads"), 0)
        )
        self.llama_n_threads_spin.setToolTip(
            "0 — автоматический выбор количества потоков."
        )

        self.llama_n_gpu_layers_spin = QSpinBox()
        self.llama_n_gpu_layers_spin.setRange(-1, 999)
        self.llama_n_gpu_layers_spin.setValue(
            self._to_int(configuration.get("n_gpu_layers"), 0)
        )
        self.llama_n_gpu_layers_spin.setToolTip(
            "0 — CPU, -1 — все слои на GPU, "
            "положительное число — указанное количество слоёв."
        )

        form.addRow("Размер контекста:", self.llama_n_ctx_spin)
        form.addRow("Размер batch:", self.llama_n_batch_spin)
        form.addRow("Потоки CPU:", self.llama_n_threads_spin)
        form.addRow("Слои GPU:", self.llama_n_gpu_layers_spin)

        self.llama_use_mmap_checkbox = QCheckBox(
            "Использовать mmap"
        )
        self.llama_use_mmap_checkbox.setChecked(
            configuration.get("use_mmap", True)
        )

        form.addRow("", self.llama_use_mmap_checkbox)

        self.llama_chat_format_input = QLineEdit(
            str(configuration.get("chat_format") or "")
        )
        self.llama_chat_format_input.setPlaceholderText(
            "Автоматически"
        )
        self.llama_chat_format_input.setToolTip(
            "Необязательный формат чата. "
            "Пустое значение — автоматический выбор."
        )

        form.addRow(
            "Формат чата:",
            self.llama_chat_format_input
        )

        # Параметры генерации

        self.llama_temperature_spin = QDoubleSpinBox()
        self.llama_temperature_spin.setRange(0.0, 2.0)
        self.llama_temperature_spin.setSingleStep(0.05)
        self.llama_temperature_spin.setDecimals(2)
        self.llama_temperature_spin.setValue(
            self._to_float(configuration.get("temperature"), 0.7)
        )

        self.llama_top_p_spin = QDoubleSpinBox()
        self.llama_top_p_spin.setRange(0.01, 1.0)
        self.llama_top_p_spin.setSingleStep(0.05)
        self.llama_top_p_spin.setDecimals(2)
        self.llama_top_p_spin.setValue(
            self._to_float(configuration.get("top_p"), 0.9)
        )

        self.llama_repeat_penalty_spin = QDoubleSpinBox()
        self.llama_repeat_penalty_spin.setRange(0.5, 2.0)
        self.llama_repeat_penalty_spin.setSingleStep(0.05)
        self.llama_repeat_penalty_spin.setDecimals(2)
        self.llama_repeat_penalty_spin.setValue(
            self._to_float(
                configuration.get("repeat_penalty"),
                1.1
            )
        )

        self.llama_max_tokens_spin = QSpinBox()
        self.llama_max_tokens_spin.setRange(1, 131072)
        self.llama_max_tokens_spin.setValue(
            self._to_int(configuration.get("max_tokens"), 2048)
        )

        form.addRow("Temperature:", self.llama_temperature_spin)
        form.addRow("Top P:", self.llama_top_p_spin)
        form.addRow("Repeat penalty:", self.llama_repeat_penalty_spin)
        form.addRow("Максимум токенов:", self.llama_max_tokens_spin)

        self.provider_stack.addWidget(page)

    def _browse_gguf_model(self):

        current_path = self.llama_model_path_input.text().strip()

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите GGUF-модель",
            current_path,
            "Модели GGUF (*.gguf);;Все файлы (*)"
        )

        if path:
            self.llama_model_path_input.setText(path)

    # --------------------------------------------------
    # Получение настроек
    # --------------------------------------------------

    def get_values(self):
        return (
            self.hotkey_input.text(),
            self.cancel_hotkey_input.text(),
            self.sound_checkbox.isChecked(),
            self.diagnostics_checkbox.isChecked(),
        )


    def get_ui_preferences(self):
        return {
            "theme": self.theme_combo.currentData(),
            "font_size": self.font_size_spin.value(),
        }

    def get_asr_configuration(self):

        return {
            "provider": self.asr_provider,

            "enabled": self.asr_enabled_checkbox.isChecked(),

            "provider_settings": {
                "model_size": (
                    self.asr_model_combo.currentText().strip()
                ),

                "device": (
                    self.asr_device_combo.currentData()
                ),

                "compute_type": (
                    self.asr_compute_combo.currentData()
                ),

                "language": (
                    self.asr_language_input.text().strip() or "auto"
                ),

                "beam_size": (
                    self.asr_beam_size_spin.value()
                ),

                "local_files_only": (
                    self.asr_local_files_checkbox.isChecked()
                ),
            },
        }

    def reset_asr_defaults(self):

        defaults = self.asr_default_configurations.get(
            self.asr_provider
        )

        if not isinstance(defaults, dict):
            return

        self.asr_model_combo.setCurrentText(
            str(defaults.get("model_size", "small"))
        )

        device_index = self.asr_device_combo.findData(
            defaults.get("device", "cuda")
        )

        if device_index >= 0:
            self.asr_device_combo.setCurrentIndex(device_index)

        compute_index = self.asr_compute_combo.findData(
            defaults.get("compute_type", "int8")
        )

        if compute_index >= 0:
            self.asr_compute_combo.setCurrentIndex(compute_index)

        self.asr_language_input.setText(
            str(defaults.get("language") or "auto")
        )

        self.asr_beam_size_spin.setValue(
            self._to_int(
                defaults.get("beam_size"),
                5,
            )
        )

        self.asr_local_files_checkbox.setChecked(
            defaults.get("local_files_only", True)
        )

    def get_llm_configuration(self):

        provider = self.provider_combo.currentData()

        provider_settings = {}

        # При сбросе включаем также параметры,
        # которые пока не отображаются в интерфейсе.
        if provider in self._reset_llm_providers:
            provider_settings.update(
                self.llm_default_configurations[provider]
            )

        if provider == "ollama":

            provider_settings.update({
                "url": self.ollama_url_input.text().strip(),
                "model": self.ollama_model_input.text().strip(),
                "timeout": self.ollama_timeout_spin.value(),
            })

        elif provider == "llama_cpp":

            provider_settings.update({
                "model_path": self.llama_model_path_input.text().strip(),
                "n_ctx": self.llama_n_ctx_spin.value(),
                "n_batch": self.llama_n_batch_spin.value(),
                "n_threads": self.llama_n_threads_spin.value(),
                "n_gpu_layers": self.llama_n_gpu_layers_spin.value(),
                "use_mmap": self.llama_use_mmap_checkbox.isChecked(),
                "chat_format": (
                    self.llama_chat_format_input.text().strip() or None
                ),
                "temperature": self.llama_temperature_spin.value(),
                "top_p": self.llama_top_p_spin.value(),
                "repeat_penalty": self.llama_repeat_penalty_spin.value(),
                "max_tokens": self.llama_max_tokens_spin.value(),
            })

        return {
            "provider": provider,
            "provider_settings": provider_settings,
        }

    def reset_llm_provider_defaults(self):
        """Сбрасывает настройки выбранного провайдера."""

        provider = self.provider_combo.currentData()

        defaults = self.llm_default_configurations.get(provider)

        if not isinstance(defaults, dict):
            return

        if provider == "ollama":

            self.ollama_url_input.setText(
                defaults.get("url", "")
            )

            self.ollama_model_input.setText(
                defaults.get("model", "")
            )

            self.ollama_timeout_spin.setValue(
                self._to_int(defaults.get("timeout"), 180)
            )

        elif provider == "llama_cpp":

            self.llama_model_path_input.setText(
                defaults.get("model_path", "")
            )

            self.llama_n_ctx_spin.setValue(
                self._to_int(defaults.get("n_ctx"), 4096)
            )

            self.llama_n_batch_spin.setValue(
                self._to_int(defaults.get("n_batch"), 512)
            )

            self.llama_n_threads_spin.setValue(
                self._to_int(defaults.get("n_threads"), 0)
            )

            self.llama_n_gpu_layers_spin.setValue(
                self._to_int(defaults.get("n_gpu_layers"), 0)
            )

            self.llama_use_mmap_checkbox.setChecked(
                defaults.get("use_mmap", True)
            )

            self.llama_chat_format_input.setText(
                defaults.get("chat_format") or ""
            )

            self.llama_temperature_spin.setValue(
                self._to_float(defaults.get("temperature"), 0.7)
            )

            self.llama_top_p_spin.setValue(
                self._to_float(defaults.get("top_p"), 0.9)
            )

            self.llama_repeat_penalty_spin.setValue(
                self._to_float(defaults.get("repeat_penalty"), 1.1)
            )

            self.llama_max_tokens_spin.setValue(
                self._to_int(defaults.get("max_tokens"), 2048)
            )

        self._reset_llm_providers.add(provider)
