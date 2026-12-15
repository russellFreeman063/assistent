import logging
import threading

from contextlib import contextmanager
from dataclasses import dataclass, field
from time import monotonic
from typing import Any, Callable, Iterator


logger = logging.getLogger("voice_assistant.engines")


@dataclass
class EngineEntry:
    name: str
    factory: Callable[[], Any]
    loader: Callable[[Any], None]
    unloader: Callable[[Any], None] | None

    enabled: bool
    idle_timeout_seconds: float | None

    state: str = "unloaded"
    resource: Any = None
    active_users: int = 0

    last_used_at: float | None = None
    last_error: str | None = None

    timer: threading.Timer | None = None

    lock: Any = field(default_factory=threading.RLock)


class EngineManager:

    def __init__(self, idle_timeout_seconds: float = 600):
        if idle_timeout_seconds <= 0:
            raise ValueError(
                "Время бездействия должно быть больше нуля."
            )

        self.idle_timeout_seconds = idle_timeout_seconds

        self.engines: dict[str, EngineEntry] = {}

        self.lock = threading.RLock()
        self.closed = False

    def register(
        self,
        name: str,
        factory: Callable[[], Any],
        loader: Callable[[Any], None],
        unloader: Callable[[Any], None] | None = None,
        enabled: bool = True,
        auto_unload: bool = True,
        idle_timeout_seconds: float | None = None,
    ):
        """Регистрирует движок без его создания и загрузки."""

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Не указано имя движка.")

        if not callable(factory) or not callable(loader):
            raise TypeError(
                "Factory и loader должны быть вызываемыми объектами."
            )

        if type(enabled) is not bool:
            raise TypeError("enabled должен иметь тип bool.")

        if auto_unload and not callable(unloader):
            raise ValueError(
                "Для автоматической выгрузки необходим unloader."
            )

        timeout = (
            idle_timeout_seconds
            if idle_timeout_seconds is not None
            else self.idle_timeout_seconds
        ) if auto_unload else None

        if timeout is not None and timeout <= 0:
            raise ValueError(
                "Время бездействия должно быть больше нуля."
            )

        entry = EngineEntry(
            name=name,
            factory=factory,
            loader=loader,
            unloader=unloader,
            enabled=enabled,
            idle_timeout_seconds=timeout,
            state="unloaded" if enabled else "disabled",
        )

        with self.lock:
            if self.closed:
                raise RuntimeError(
                    "EngineManager уже закрыт."
                )

            if name in self.engines:
                raise ValueError(
                    f"Движок уже зарегистрирован: {name}"
                )

            self.engines[name] = entry

        logger.info(
            "Зарегистрирован движок %s. Enabled: %s",
            name,
            enabled,
        )

    def acquire(self, name: str):
        """
        Загружает движок при необходимости и предоставляет
        его вызывающему коду на время использования.
        """

        return _EngineLease(self, name)

    def _acquire(self, name: str):
        entry = self._get_entry(name)

        with entry.lock:
            self._ensure_open()

            if not entry.enabled:
                raise RuntimeError(
                    f"Движок {name} отключён."
                )

            self._cancel_timer_locked(entry)

            if entry.state != "loaded":
                self._load_locked(entry)

            entry.active_users += 1
            entry.last_used_at = monotonic()

            return entry.resource

    def _load_locked(self, entry: EngineEntry):
        """Создаёт и загружает движок."""

        entry.state = "loading"
        entry.last_error = None

        resource = None

        try:
            logger.info(
                "Начинается создание движка %s",
                entry.name,
            )

            resource = entry.factory()

            if resource is None:
                raise RuntimeError(
                    f"Factory не создала движок {entry.name}."
                )

            entry.loader(resource)

            entry.resource = resource
            entry.state = "loaded"
            entry.last_used_at = monotonic()

            logger.info(
                "Движок %s успешно загружен",
                entry.name,
            )

        except Exception as exc:
            if resource is not None and entry.unloader is not None:
                try:
                    entry.unloader(resource)
                except Exception:
                    logger.exception(
                        "Ошибка очистки движка %s после неудачной загрузки",
                        entry.name,
                    )

            entry.resource = None
            entry.state = "error"
            entry.last_error = str(exc)

            logger.exception(
                "Не удалось загрузить движок %s",
                entry.name,
            )

            raise

    def _release(self, name: str):
        entry = self._get_entry(name)

        with entry.lock:
            if entry.active_users <= 0:
                logger.error(
                    "Нарушен учёт использования движка %s",
                    name,
                )
                return

            entry.active_users -= 1
            entry.last_used_at = monotonic()

            if entry.active_users == 0 and not self.closed:
                self._schedule_unload_locked(entry)

    def unload(self, name: str) -> bool:
        """Вручную выгружает неиспользуемый движок."""

        entry = self._get_entry(name)

        with entry.lock:
            self._cancel_timer_locked(entry)

            if entry.state != "loaded":
                return True

            if entry.active_users > 0:
                logger.info(
                    "Нельзя выгрузить %s: движок используется",
                    name,
                )
                return False

            return self._unload_locked(entry)

    def _unload_locked(self, entry: EngineEntry) -> bool:
        """Освобождает ресурсы движка."""

        if entry.unloader is None:
            return False

        entry.state = "unloading"

        try:
            entry.unloader(entry.resource)

        except Exception as exc:
            entry.state = "loaded"
            entry.last_error = str(exc)

            logger.exception(
                "Ошибка выгрузки движка %s",
                entry.name,
            )
            return False

        entry.resource = None
        entry.state = "unloaded"
        entry.last_used_at = None
        entry.last_error = None

        logger.info(
            "Движок %s выгружен",
            entry.name,
        )

        return True

    def _schedule_unload_locked(self, entry: EngineEntry):
        """Запускает таймер бездействия."""

        timeout = entry.idle_timeout_seconds

        if timeout is None or entry.state != "loaded":
            return

        self._cancel_timer_locked(entry)

        last_used = entry.last_used_at or monotonic()
        remaining = max(
            0.0,
            timeout - (monotonic() - last_used),
        )

        timer = threading.Timer(
            remaining,
            self._on_idle_timeout,
            args=(entry.name,),
        )

        timer.daemon = True
        entry.timer = timer
        timer.start()

    def _on_idle_timeout(self, name: str):
        """Проверяет бездействие и при необходимости выгружает движок."""

        try:
            entry = self._get_entry(name)
        except KeyError:
            return

        with entry.lock:
            entry.timer = None

            if self.closed or entry.state != "loaded":
                return

            if entry.active_users > 0:
                return

            timeout = entry.idle_timeout_seconds

            if timeout is None:
                return

            last_used = entry.last_used_at or monotonic()
            elapsed = monotonic() - last_used

            if elapsed < timeout:
                self._schedule_unload_locked(entry)
                return

            self._unload_locked(entry)

    def get_status(self, name: str) -> dict:
        """Возвращает состояние движка без доступа к его ресурсам."""

        entry = self._get_entry(name)

        with entry.lock:
            return {
                "name": entry.name,
                "enabled": entry.enabled,
                "state": entry.state,
                "active_users": entry.active_users,
                "last_used_at": entry.last_used_at,
                "last_error": entry.last_error,
            }

    def get_all_statuses(self) -> dict[str, dict]:
        """Возвращает состояние всех зарегистрированных движков."""

        with self.lock:
            names = list(self.engines)

        return {
            name: self.get_status(name)
            for name in names
        }

    def _get_entry(self, name: str) -> EngineEntry:
        with self.lock:
            if name not in self.engines:
                raise KeyError(
                    f"Неизвестный движок: {name}"
                )

            return self.engines[name]

    def _ensure_open(self):
        with self.lock:
            if self.closed:
                raise RuntimeError(
                    "EngineManager уже закрыт."
                )

    @staticmethod
    def _cancel_timer_locked(entry: EngineEntry):
        if entry.timer is not None:
            entry.timer.cancel()
            entry.timer = None

    def shutdown(self):
        """Останавливает таймеры и выгружает неиспользуемые движки."""

        with self.lock:
            self.closed = True
            entries = list(self.engines.values())

        for entry in entries:
            with entry.lock:
                self._cancel_timer_locked(entry)

                if entry.active_users > 0:
                    logger.warning(
                        "Движок %s ещё используется при закрытии",
                        entry.name,
                    )
                    continue

                if entry.state == "loaded":
                    self._unload_locked(entry)

        logger.info("EngineManager остановлен")


class _EngineLease:

    def __init__(self, manager: EngineManager, name: str):
        self.manager = manager
        self.name = name
        self.resource = None

    def __enter__(self):
        self.resource = self.manager._acquire(self.name)
        return self.resource

    def __exit__(self, exc_type, exc_value, traceback):
        self.manager._release(self.name)
        self.resource = None
        return False
