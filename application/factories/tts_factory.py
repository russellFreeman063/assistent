from copy import deepcopy
from typing import Any, Callable
from dataclasses import dataclass

from core.tts.settings import TTSProviderDescriptor
from core.tts.silero_settings import get_silero_tts_descriptor
from core.tts.base import TTSBase


ProviderFactory = Callable[[dict[str, Any]], TTSBase]

@dataclass(frozen=True)
class TTSProviderRegistration:
    factory: ProviderFactory
    descriptor: (
        TTSProviderDescriptor
        | Callable[[], TTSProviderDescriptor]
        | None
    )

def _create_silero(
    provider_config: dict[str, Any],
) -> TTSBase:
    """Создаёт провайдер Silero TTS."""

    try:
        from core.tts.silero import SileroTTS

    except ModuleNotFoundError as exc:
        missing_module = exc.name or "неизвестный модуль"

        raise RuntimeError(
            "Не удалось загрузить Silero TTS: "
            f"не найден модуль «{missing_module}». "
            "Проверьте установку зависимостей."
        ) from exc

    except (ImportError, OSError) as exc:
        raise RuntimeError(
            "Не удалось подключить Silero TTS. "
            "Проверьте установку пакета и системных библиотек."
        ) from exc

    return SileroTTS(**provider_config)


class TTSFactory:
    """Фабрика взаимозаменяемых TTS-провайдеров."""

    def __init__(self):
        self._providers: dict[str, TTSProviderRegistration] = {}

        self.register_provider(
            name="silero",
            factory=_create_silero,
            descriptor=get_silero_tts_descriptor,
        )

    @property
    def registered_providers(self) -> tuple[str, ...]:
        """Возвращает имена зарегистрированных провайдеров."""

        return tuple(sorted(self._providers))

    def register_provider(
        self,
        name: str,
        factory: ProviderFactory,
        *,
        replace: bool = False,
        descriptor: (
            TTSProviderDescriptor
            | Callable[[], TTSProviderDescriptor]
            | None
        ) = None,
    ):
        """Регистрирует фабрику конкретного TTS-провайдера."""

        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                "Необходимо указать имя TTS-провайдера."
            )

        if not callable(factory):
            raise TypeError(
                "Фабрика провайдера должна быть вызываемым объектом."
            )

        if type(replace) is not bool:
            raise TypeError(
                "Параметр replace должен иметь тип bool."
            )

        name = name.strip()

        if name in self._providers and not replace:
            raise ValueError(
                f"TTS-провайдер уже зарегистрирован: {name}"
            )

        if isinstance(descriptor, TTSProviderDescriptor):

            if descriptor.provider_id != name:
                raise ValueError(
                    "Идентификатор описания не совпадает с именем провайдера."
                )

        elif descriptor is not None and not callable(descriptor):
            raise TypeError(
                "Описание провайдера должно быть TTSProviderDescriptor "
                "или функцией его получения."
            )

        self._providers[name] = TTSProviderRegistration(
            factory=factory,
            descriptor=descriptor,
        )

    def create(
        self,
        engine_config: dict[str, Any],
    ) -> TTSBase | None:
        """Создаёт выбранный TTS-провайдер согласно конфигурации."""

        if not isinstance(engine_config, dict):
            raise TypeError(
                "Конфигурация TTS должна быть словарём."
            )

        if engine_config.get("enabled") is False:
            return None

        if engine_config.get("enabled") is not True:
            raise ValueError(
                "Не задан параметр enabled для TTS."
            )

        provider_name = engine_config.get("provider")
        providers = engine_config.get("providers")

        if not isinstance(provider_name, str) or not provider_name.strip():
            raise ValueError(
                "Не выбран TTS-провайдер."
            )

        provider_name = provider_name.strip()

        if not isinstance(providers, dict):
            raise ValueError(
                "Некорректная конфигурация TTS-провайдеров."
            )

        provider_config = providers.get(provider_name)

        if not isinstance(provider_config, dict):
            raise ValueError(
                f"Нет настроек для TTS-провайдера: {provider_name}"
            )

        registration = self._providers.get(provider_name)

        if registration is None:
            available = ", ".join(self.registered_providers)

            raise ValueError(
                f"Неизвестный TTS-провайдер: {provider_name}. "
                f"Зарегистрированные провайдеры: {available or 'нет'}"
            )

        synthesizer = registration.factory(
            deepcopy(provider_config)
        )

        if not isinstance(synthesizer, TTSBase):
            raise TypeError(
                f"Фабрика провайдера {provider_name} "
                "должна возвращать экземпляр TTSBase."
            )

        return synthesizer

    def get_provider_descriptors(
        self,
    ) -> tuple[TTSProviderDescriptor, ...]:
        """Возвращает описания настроек зарегистрированных провайдеров."""

        descriptors = []

        for provider_name in sorted(self._providers):

            descriptor = self._providers[provider_name].descriptor

            if descriptor is None:
                continue

            if callable(descriptor):
                descriptor = descriptor()

            if not isinstance(descriptor, TTSProviderDescriptor):
                raise TypeError(
                    f"Некорректное описание TTS-провайдера: {provider_name}"
                )

            if descriptor.provider_id != provider_name:
                raise ValueError(
                    f"Идентификатор описания не совпадает: {provider_name}"
                )

            descriptors.append(descriptor)

        return tuple(descriptors)