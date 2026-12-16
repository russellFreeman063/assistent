from pathlib import Path

from infrastructure.storage.json_settings_store import (
    JsonSettingsStore,
)
from ui.preferences.defaults import DEFAULT_UI_PREFERENCES


class UIPreferencesStore:

    LEGACY_KEYS = tuple(DEFAULT_UI_PREFERENCES)

    def __init__(self, legacy_store, file_path=None):

        if file_path is None:
            project_dir = Path(__file__).resolve().parents[2]
            file_path = (
                project_dir
                / "config"
                / "ui_preferences.json"
            )

        file_path = Path(file_path)

        # Проверяем наличие нового файла до его создания.
        preferences_existed = file_path.exists()

        # Сначала считываем прежние визуальные настройки.
        legacy_values = {
            key: legacy_store.get(key)
            for key in self.LEGACY_KEYS
        }

        self.store = JsonSettingsStore(
            file_path=file_path,
            defaults=DEFAULT_UI_PREFERENCES,
        )

        # Мигрируем только при первом создании нового файла.
        # Если пользователь уже настроил новый файл,
        # его значения имеют приоритет.
        if not preferences_existed:

            migrated_values = {
                key: value
                for key, value in legacy_values.items()
                if value is not None
            }

            if migrated_values:
                self.store.update(migrated_values)

        # Удаляем устаревшие ключи из старого хранилища.
        legacy_store.remove(self.LEGACY_KEYS)

    def get(self, key):
        return self.store.get(key)

    def update_preferences(self, values):
        self.store.update(values)
