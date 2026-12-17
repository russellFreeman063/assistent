from dataclasses import dataclass
from typing import Literal


TTSSettingValue = str | int | float | bool | None

TTSControlType = Literal[
    "choice",
    "text",
    "integer",
    "number",
    "boolean",
]


@dataclass(frozen=True, slots=True)
class TTSSettingOption:
    value: TTSSettingValue
    label: str
    enabled: bool = True
    description: str = ""

    def __post_init__(self):

        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Название варианта не может быть пустым.")

        if type(self.enabled) is not bool:
            raise TypeError("enabled должен иметь тип bool.")


@dataclass(frozen=True, slots=True)
class TTSSettingDescriptor:
    key: str
    label: str
    control: TTSControlType
    description: str = ""
    group: str = "Основные"
    advanced: bool = False
    options: tuple[TTSSettingOption, ...] = ()

    def __post_init__(self):

        if not self.key.strip():
            raise ValueError("Ключ настройки не может быть пустым.")

        if not self.label.strip():
            raise ValueError("Название настройки не может быть пустым.")

        supported_controls = {
            "choice",
            "text",
            "integer",
            "number",
            "boolean",
        }

        if self.control not in supported_controls:
            raise ValueError(
                f"Неподдерживаемый тип элемента: {self.control}"
            )

        if type(self.advanced) is not bool:
            raise TypeError("advanced должен иметь тип bool.")

        if self.control == "choice":

            if not self.options:
                raise ValueError(
                    "Для элемента choice необходимо указать варианты."
                )

            values = [option.value for option in self.options]

            if len(values) != len(set(values)):
                raise ValueError(
                    "Варианты выбора должны иметь уникальные значения."
                )

        elif self.options:
            raise ValueError(
                "Варианты options допустимы только для choice."
            )


@dataclass(frozen=True, slots=True)
class TTSProviderDescriptor:
    provider_id: str
    display_name: str
    description: str
    settings: tuple[TTSSettingDescriptor, ...]

    def __post_init__(self):

        if not self.provider_id.strip():
            raise ValueError("Не задан идентификатор провайдера.")

        if not self.display_name.strip():
            raise ValueError("Не задано название провайдера.")

        keys = [setting.key for setting in self.settings]

        if len(keys) != len(set(keys)):
            raise ValueError(
                "Описание провайдера содержит повторяющиеся настройки."
            )