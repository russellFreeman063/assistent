import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from domain.models.engine_config import DEFAULT_ENGINE_CONFIG


ENGINE_NAMES = ("llm", "asr", "vad", "tts")


class JsonEngineConfigStore:

    def __init__(self, file_path: str | Path | None = None):
        project_dir = Path(__file__).resolve().parents[2]

        self.file_path = (
            Path(file_path)
            if file_path is not None
            else project_dir / "config" / "engines.json"
        )

        self.config = deepcopy(DEFAULT_ENGINE_CONFIG)

        self.load()

    def load(self):
        """Загружает конфигурацию или создаёт файл с настройками по умолчанию."""

        if not self.file_path.exists():
            self.save()
            return self.get()

        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                data = json.load(file)

        except (json.JSONDecodeError, OSError) as exc:
            raise RuntimeError(
                f"Не удалось загрузить конфигурацию движков: {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise RuntimeError(
                "Конфигурация движков должна быть объектом JSON."
            )

        merged_config = deepcopy(DEFAULT_ENGINE_CONFIG)
        self._deep_merge(merged_config, data)

        self._validate(merged_config)

        self.config = merged_config

        return self.get()

    def save(self):
        """Атомарно сохраняет конфигурацию."""

        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_path = self.file_path.with_suffix(".tmp")

        try:
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump(
                    self.config,
                    file,
                    ensure_ascii=False,
                    indent=4
                )

            temp_path.replace(self.file_path)

        except OSError:
            if temp_path.exists():
                temp_path.unlink()

            raise

    def get(self):
        """Возвращает копию всей конфигурации."""

        return deepcopy(self.config)

    def get_engine(self, engine_name: str):
        """Возвращает настройки одного движка."""

        if engine_name not in ENGINE_NAMES:
            raise KeyError(
                f"Неизвестный движок: {engine_name}"
            )

        return deepcopy(self.config[engine_name])

    def update(self, values: dict[str, Any]):
        """Частично обновляет конфигурацию с сохранением."""

        if not isinstance(values, dict):
            raise TypeError(
                "Новые настройки должны быть словарём."
            )

        updated_config = deepcopy(self.config)
        self._deep_merge(updated_config, values)

        self._validate(updated_config)

        previous_config = self.config
        self.config = updated_config

        try:
            self.save()

        except Exception:
            self.config = previous_config
            raise

        return self.get()

    def _validate(self, config: dict[str, Any]):
        """Проверяет обязательную структуру конфигурации."""

        if type(config.get("schema_version")) is not int:
            raise ValueError(
                "Некорректная версия схемы конфигурации."
            )

        if config["schema_version"] != DEFAULT_ENGINE_CONFIG["schema_version"]:
            raise ValueError(
                "Неподдерживаемая версия конфигурации движков."
            )

        for engine_name in ENGINE_NAMES:
            engine = config.get(engine_name)

            if not isinstance(engine, dict):
                raise ValueError(
                    f"Отсутствует конфигурация движка: {engine_name}"
                )

            if type(engine.get("enabled")) is not bool:
                raise ValueError(
                    f"Параметр enabled движка {engine_name} должен быть bool."
                )

            provider = engine.get("provider")

            if not isinstance(provider, str) or not provider.strip():
                raise ValueError(
                    f"Не указан провайдер движка {engine_name}."
                )

            providers = engine.get("providers")

            if not isinstance(providers, dict):
                raise ValueError(
                    f"Некорректный список провайдеров: {engine_name}"
                )

            if provider not in providers:
                raise ValueError(
                    f"Провайдер {provider} не настроен для {engine_name}."
                )

            for provider_name, provider_config in providers.items():
                if not isinstance(provider_config, dict):
                    raise ValueError(
                        f"Настройки провайдера {provider_name} "
                        f"движка {engine_name} должны быть словарём."
                    )

    @staticmethod
    def _deep_merge(target: dict, source: dict):
        """Объединяет вложенные словари, не затирая значения по умолчанию."""

        for key, value in source.items():

            if (
                key in target
                and isinstance(target[key], dict)
                and isinstance(value, dict)
            ):
                JsonEngineConfigStore._deep_merge(
                    target[key],
                    value
                )

            else:
                target[key] = deepcopy(value)