import copy
import json

from pathlib import Path


class JsonSettingsStore:

    def __init__(self, file_path, defaults):

        if not isinstance(defaults, dict):
            raise TypeError("defaults должен быть словарём.")

        self.file_path = Path(file_path)
        self.defaults = copy.deepcopy(defaults)
        self.settings = copy.deepcopy(self.defaults)

        self.load()

    def load(self):

        if not self.file_path.exists():
            self.save()
            return

        try:
            with open(
                self.file_path,
                "r",
                encoding="utf-8",
            ) as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError(
                    "Неверный формат настроек."
                )

            self.settings = copy.deepcopy(self.defaults)
            self.settings.update(data)

        except (json.JSONDecodeError, ValueError, TypeError) as exc:
            raise RuntimeError(
                f"Не удалось прочитать настройки: {exc}"
            ) from exc

    def save(self):

        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        temp_path = self.file_path.with_suffix(".tmp")

        with open(
            temp_path,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                self.settings,
                file,
                ensure_ascii=False,
                indent=4,
            )

        temp_path.replace(self.file_path)

    def get(self, key):
        return self.settings.get(key)

    def update(self, values):

        if not isinstance(values, dict):
            raise TypeError(
                "values должен быть словарём."
            )

        previous_settings = copy.deepcopy(self.settings)
        self.settings.update(values)

        try:
            self.save()

        except Exception:
            self.settings = previous_settings
            raise

    def set(self, key, value):
        self.update({key: value})

    def remove(self, keys):

        if isinstance(keys, str):
            keys = (keys,)

        previous_settings = copy.deepcopy(self.settings)

        removed = {
            key: self.settings[key]
            for key in keys
            if key in self.settings
        }

        if not removed:
            return {}

        for key in removed:
            self.settings.pop(key)

        try:
            self.save()

        except Exception:
            self.settings = previous_settings
            raise

        return removed
