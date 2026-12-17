
from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class TTSSettingsWidget(QWidget):
    """Настройки TTS, построенные по описаниям провайдеров."""

    def __init__(
        self,
        *,
        configuration,
        default_configuration,
        provider_descriptors,
        parent=None,
    ):
        super().__init__(parent)

        self._configuration = deepcopy(configuration)
        self._default_configuration = deepcopy(default_configuration)

        self._providers = configuration.get("providers", {})
        self._defaults = default_configuration.get("providers", {})

        self._descriptors = {
            descriptor.provider_id: descriptor
            for descriptor in provider_descriptors
        }

        self._editors = {}
        self._provider_descriptions = {}

        self._provider_settings = {}
        self._provider_stack = QStackedWidget()
        self._provider_combo = QComboBox()

        self._build_ui()
        self._on_provider_changed(self._provider_combo.currentIndex())

    # --------------------------------------------------
    # Основной интерфейс
    # --------------------------------------------------

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setObjectName("TTSSettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        content.setObjectName("TTSSettingsContent")

        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        # Заголовок

        header = QVBoxLayout()

        title = QLabel("Голосовой вывод")
        title.setObjectName("TTSHeaderTitle")

        subtitle = QLabel(
            "Настройте голос, темп речи и устройство "
            "для озвучивания ответов ассистента."
        )
        subtitle.setObjectName("TTSHeaderDescription")
        subtitle.setWordWrap(True)

        header.addWidget(title)
        header.addWidget(subtitle)

        layout.addLayout(header)

        # Карточка включения TTS

        enabled_card = QFrame()
        enabled_card.setObjectName("TTSSettingsCard")

        enabled_layout = QHBoxLayout(enabled_card)
        enabled_layout.setContentsMargins(16, 12, 16, 12)

        enabled_text = QVBoxLayout()

        enabled_title = QLabel("Синтез речи")
        enabled_title.setObjectName("TTSCardTitle")

        enabled_description = QLabel(
            "Разрешить озвучивание ответов ассистента."
        )
        enabled_description.setObjectName("TTSCardDescription")
        enabled_description.setWordWrap(True)

        enabled_text.addWidget(enabled_title)
        enabled_text.addWidget(enabled_description)

        self.enabled_checkbox = QCheckBox("Включено")
        self.enabled_checkbox.setChecked(
            self._configuration.get("enabled", True)
        )

        enabled_layout.addLayout(enabled_text, 1)
        enabled_layout.addWidget(self.enabled_checkbox)

        layout.addWidget(enabled_card)

        # Карточка выбора движка

        provider_card = QFrame()
        provider_card.setObjectName("TTSSettingsCard")

        provider_layout = QVBoxLayout(provider_card)
        provider_layout.setContentsMargins(16, 12, 16, 12)
        provider_layout.setSpacing(8)

        provider_title = QLabel("Движок синтеза")
        provider_title.setObjectName("TTSCardTitle")

        self._provider_combo.setObjectName("TTSProviderCombo")

        self.provider_description = QLabel()
        self.provider_description.setObjectName(
            "TTSCardDescription"
        )
        self.provider_description.setWordWrap(True)

        provider_layout.addWidget(provider_title)
        provider_layout.addWidget(self._provider_combo)
        provider_layout.addWidget(self.provider_description)

        layout.addWidget(provider_card)

        # Параметры выбранного движка

        self._build_provider_pages()

        self._provider_combo.currentIndexChanged.connect(
            self._on_provider_changed
        )

        layout.addWidget(self._provider_stack)

        # Действия

        actions = QHBoxLayout()
        actions.addStretch()

        self.reset_button = QPushButton("Сбросить параметры")

        self.reset_button.clicked.connect(
            self.reset_current_provider
        )

        actions.addWidget(self.reset_button)

        layout.addLayout(actions)

        note = QLabel(
            "Изменения настроек вступят в силу "
            "после перезапуска приложения."
        )
        note.setObjectName("TTSHeaderDescription")
        note.setWordWrap(True)

        layout.addWidget(note)
        layout.addStretch()

        scroll.setWidget(content)
        root.addWidget(scroll)

    # --------------------------------------------------
    # Страницы провайдеров
    # --------------------------------------------------

    def _build_provider_pages(self):

        for provider_id, descriptor in self._descriptors.items():

            provider_settings = self._providers.get(provider_id)

            if not isinstance(provider_settings, dict):
                continue

            self._add_provider(
                descriptor=descriptor,
                current_settings=provider_settings,
            )

        current_provider = self._configuration.get("provider")

        # Неизвестный или ещё не зарегистрированный провайдер.
        # Не меняем его автоматически, чтобы случайно не затереть
        # существующую конфигурацию.

        if (
            current_provider
            and self._provider_combo.findData(current_provider) < 0
        ):
            model = self._provider_combo.model()

            item = QStandardItem(
                f"{current_provider} — настройки недоступны"
            )
            item.setData(
                current_provider,
                Qt.ItemDataRole.UserRole,
            )
            item.setEnabled(False)

            model.appendRow(item)

            page = QWidget()
            page_layout = QVBoxLayout(page)

            warning = QLabel(
                "Для выбранного провайдера нет зарегистрированного "
                "описания пользовательских настроек. "
                "Его сохранённые параметры останутся без изменений."
            )
            warning.setWordWrap(True)

            page_layout.addWidget(warning)
            self._provider_stack.addWidget(page)

        if self._provider_combo.count() == 0:

            self._provider_combo.setEnabled(False)
            self.reset_button.setEnabled(False)

            page = QWidget()
            page_layout = QVBoxLayout(page)

            page_layout.addWidget(
                QLabel(
                    "Нет зарегистрированных TTS-провайдеров "
                    "с доступными настройками."
                )
            )

            self._provider_stack.addWidget(page)
            return

        index = self._provider_combo.findData(current_provider)

        if index < 0:
            index = 0

        self._provider_combo.setCurrentIndex(index)
        self._provider_stack.setCurrentIndex(index)

    def _add_provider(self, *, descriptor, current_settings):

        provider_id = descriptor.provider_id

        self._provider_combo.addItem(
            descriptor.display_name,
            provider_id,
        )

        self._provider_descriptions[provider_id] = (
            descriptor.description
        )

        default_settings = self._defaults.get(
            provider_id,
            {},
        )

        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 4, 0, 4)
        page_layout.setSpacing(12)

        regular_groups = {}
        advanced_groups = {}

        editors = {}

        for setting in descriptor.settings:

            if setting.key in current_settings:
                value = current_settings[setting.key]

            elif setting.key in default_settings:
                value = default_settings[setting.key]

            elif setting.options:
                value = setting.options[0].value

            elif setting.control == "boolean":
                value = False

            elif setting.control == "integer":
                value = 0

            elif setting.control == "number":
                value = 0.0

            else:
                value = ""

            editor = self._create_editor(
                setting,
                value,
            )

            editors[setting.key] = editor

            group_name = setting.group or "Основные"

            target_groups = (
                advanced_groups
                if setting.advanced
                else regular_groups
            )

            target_groups.setdefault(
                group_name,
                [],
            ).append((setting, editor))

        self._add_groups(
            page_layout,
            regular_groups,
        )

        if advanced_groups:
            self._add_advanced_groups(
                page_layout,
                advanced_groups,
            )

        page_layout.addStretch()

        self._provider_stack.addWidget(page)

        self._editors[provider_id] = editors
        self._provider_settings[provider_id] = current_settings

    # --------------------------------------------------
    # Группировка параметров
    # --------------------------------------------------

    def _add_groups(self, layout, groups):

        for group_name, settings in groups.items():

            group = QGroupBox(group_name)
            group.setObjectName("TTSSettingsGroup")

            form = QFormLayout(group)
            form.setFieldGrowthPolicy(
                QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
            )

            for setting, editor in settings:

                self._add_setting_row(
                    form,
                    setting,
                    editor,
                )

            layout.addWidget(group)

    def _add_advanced_groups(self, layout, groups):

        toggle = QToolButton()
        toggle.setObjectName("TTSAdvancedToggle")
        toggle.setText("Дополнительные параметры")
        toggle.setCheckable(True)
        toggle.setChecked(False)
        toggle.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        toggle.setArrowType(Qt.ArrowType.RightArrow)

        container = QWidget()
        advanced_layout = QVBoxLayout(container)
        advanced_layout.setContentsMargins(0, 0, 0, 0)

        self._add_groups(
            advanced_layout,
            groups,
        )

        container.setVisible(False)

        def on_toggled(expanded):

            container.setVisible(expanded)

            toggle.setArrowType(
                Qt.ArrowType.DownArrow
                if expanded
                else Qt.ArrowType.RightArrow
            )

        toggle.toggled.connect(on_toggled)

        layout.addWidget(toggle)
        layout.addWidget(container)

    @staticmethod
    def _add_setting_row(form, setting, editor):

        label = QLabel(setting.label)
        label.setToolTip(setting.description)

        editor.setToolTip(setting.description)
        editor.setMinimumWidth(220)

        form.addRow(label, editor)

        if setting.description:

            hint = QLabel(setting.description)
            hint.setObjectName("TTSSettingHint")
            hint.setWordWrap(True)

            form.addRow("", hint)

    # --------------------------------------------------
    # Создание редакторов
    # --------------------------------------------------

    @staticmethod
    def _create_editor(setting, value):

        if setting.control == "choice":

            editor = QComboBox()
            editor.setObjectName("TTSSettingCombo")

            model = QStandardItemModel(editor)
            editor.setModel(model)

            selected_index = -1

            for option in setting.options:

                item = QStandardItem(option.label)

                item.setData(
                    option.value,
                    Qt.ItemDataRole.UserRole,
                )

                item.setEnabled(option.enabled)

                if option.description:
                    item.setToolTip(option.description)

                model.appendRow(item)

                if option.value == value:
                    selected_index = model.rowCount() - 1

            # Старое или неизвестное значение не теряем.
            if selected_index < 0:

                item = QStandardItem(
                    f"Сохранённое значение: {value}"
                )
                item.setData(
                    value,
                    Qt.ItemDataRole.UserRole,
                )
                item.setEnabled(False)

                model.appendRow(item)
                selected_index = model.rowCount() - 1

            editor.setCurrentIndex(selected_index)

        elif setting.control == "text":

            editor = QLineEdit(
                "" if value is None else str(value)
            )
            editor.setObjectName("TTSSettingText")

            editor.setProperty(
                "tts_original_none",
                value is None,
            )

        elif setting.control == "integer":

            editor = QSpinBox()
            editor.setObjectName("TTSSettingInteger")
            editor.setRange(-2147483647, 2147483647)
            editor.setValue(int(value))

        elif setting.control == "number":

            editor = QDoubleSpinBox()
            editor.setObjectName("TTSSettingNumber")
            editor.setRange(-1000000000, 1000000000)
            editor.setDecimals(4)
            editor.setValue(float(value))

        elif setting.control == "boolean":

            editor = QCheckBox()
            editor.setChecked(bool(value))

        else:
            raise ValueError(
                f"Неизвестный тип настройки: {setting.control}"
            )

        return editor

    # --------------------------------------------------
    # Переключение провайдера
    # --------------------------------------------------

    def _on_provider_changed(self, index):

        if index < 0:
            return

        provider = self._provider_combo.itemData(index)

        self._provider_stack.setCurrentIndex(index)

        self.provider_description.setText(
            self._provider_descriptions.get(
                provider,
                "Описание настроек провайдера недоступно.",
            )
        )

        self.reset_button.setEnabled(
            provider in self._editors
        )

    # --------------------------------------------------
    # Получение значений
    # --------------------------------------------------

    @staticmethod
    def _read_editor(editor):

        if isinstance(editor, QComboBox):
            return editor.currentData()

        if isinstance(editor, QLineEdit):

            value = editor.text().strip()

            if not value and editor.property("tts_original_none"):
                return None

            return value

        if isinstance(editor, QSpinBox):
            return editor.value()

        if isinstance(editor, QDoubleSpinBox):
            return editor.value()

        if isinstance(editor, QCheckBox):
            return editor.isChecked()

        raise TypeError("Неизвестный редактор настройки TTS.")

    def get_configuration(self):

        provider = self._provider_combo.currentData()

        editors = self._editors.get(
            provider,
            {},
        )

        provider_settings = {
            key: self._read_editor(editor)
            for key, editor in editors.items()
        }

        return {
            "provider": provider,
            "provider_settings": provider_settings,
            "enabled": self.enabled_checkbox.isChecked(),
        }

    # --------------------------------------------------
    # Сброс параметров
    # --------------------------------------------------

    def reset_current_provider(self):

        provider = self._provider_combo.currentData()

        defaults = self._defaults.get(provider)

        if not isinstance(defaults, dict):
            return

        editors = self._editors.get(
            provider,
            {},
        )

        for key, editor in editors.items():

            if key not in defaults:
                continue

            self._set_editor_value(
                editor,
                defaults[key],
            )

    @staticmethod
    def _set_editor_value(editor, value):

        if isinstance(editor, QComboBox):

            index = editor.findData(value)

            if index < 0:

                model = editor.model()

                item = QStandardItem(
                    f"Значение по умолчанию: {value}"
                )
                item.setData(
                    value,
                    Qt.ItemDataRole.UserRole,
                )
                item.setEnabled(False)

                model.appendRow(item)
                index = model.rowCount() - 1

            editor.setCurrentIndex(index)

        elif isinstance(editor, QLineEdit):

            editor.setText(
                "" if value is None else str(value)
            )

            editor.setProperty(
                "tts_original_none",
                value is None,
            )

        elif isinstance(editor, QSpinBox):
            editor.setValue(int(value))

        elif isinstance(editor, QDoubleSpinBox):
            editor.setValue(float(value))

        elif isinstance(editor, QCheckBox):
            editor.setChecked(bool(value))
