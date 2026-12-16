import json
from pathlib import Path


DEFAULT_SETTINGS = {
    "hotkey": "Ctrl+Shift+Space",
    "cancel_hotkey": "Ctrl+Shift+X",
    "sounds_enabled": True,
    "diagnostics_enabled": False,
    "theme": "dark",
    "thinking_enabled": True,
    "font_size": 14,
    "sidebar_collapsed": False,
}


class SettingsStore:

    def __init__(self):

        project_dir = Path(__file__).resolve().parent.parent

        self.config_dir = project_dir / "config"
        self.file_path = self.config_dir / "settings.json"

        self.config_dir.mkdir(parents=True, exist_ok=True)

        self.settings = DEFAULT_SETTINGS.copy()

        self.load()

    def load(self):
        if not self.file_path.exists():
            self.save()
            return

        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError("Неверный формат настроек.")

            self.settings = DEFAULT_SETTINGS.copy()
            self.settings.update(data)

        except (json.JSONDecodeError, ValueError) as exc:
            raise RuntimeError(
                f"Не удалось прочитать настройки: {exc}"
            ) from exc

    def save(self):
        self.config_dir.mkdir(parents=True, exist_ok=True)

        temp_path = self.file_path.with_suffix(".tmp")

        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(
                self.settings,
                file,
                ensure_ascii=False,
                indent=4
            )

        temp_path.replace(self.file_path)

    def get(self, key):
        return self.settings.get(key)

    def update(self, values):
        """Пакетное обновление настроек с сохранением."""

        previous_settings = self.settings.copy()

        self.settings.update(values)

        try:
            self.save()

        except Exception:
            self.settings = previous_settings
            raise


    def set(self, key, value):
        """Изменение одного параметра."""

        self.update({
            key: value
        })