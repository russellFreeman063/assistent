from core.tts.settings import (
    TTSProviderDescriptor,
    TTSSettingDescriptor,
    TTSSettingOption,
)

DEFAULT_SPEECH_RATE = "medium"

SUPPORTED_SPEECH_RATES = (
    "x-slow",
    "slow",
    "medium",
    "fast",
    "x-fast",
)

SPEECH_RATE_LABELS = {
    "x-slow": "Очень медленно",
    "slow": "Медленно",
    "medium": "Обычная",
    "fast": "Быстро",
    "x-fast": "Очень быстро",
}


def _cuda_available() -> bool:
    """Проверяет доступность CUDA в установленном PyTorch."""

    try:
        import torch

        return bool(torch.cuda.is_available())

    except Exception:
        return False


def get_silero_tts_descriptor() -> TTSProviderDescriptor:
    """Возвращает описание пользовательских настроек Silero."""

    device_options = [
        TTSSettingOption(
            value="cpu",
            label="Процессор (CPU)",
            description="Выполнение синтеза на процессоре.",
        ),
    ]

    if _cuda_available():

        device_options.append(
            TTSSettingOption(
                value="cuda",
                label="Видеокарта (GPU / CUDA)",
                description="Выполнение синтеза на видеокарте.",
            )
        )

    else:

        device_options.append(
            TTSSettingOption(
                value="cuda",
                label="GPU / CUDA — недоступно",
                enabled=False,
                description=(
                    "CUDA не обнаружена установленной версией PyTorch."
                ),
            )
        )

    return TTSProviderDescriptor(
        provider_id="silero",
        display_name="Silero TTS",
        description="Локальный синтез речи.",
        settings=(

            TTSSettingDescriptor(
                key="device",
                label="Устройство",
                control="choice",
                description="Выбор устройства для синтеза.",
                group="Производительность",
                options=tuple(device_options),
            ),

            TTSSettingDescriptor(
                key="speaker",
                label="Голос",
                control="choice",
                description="Голос синтезатора.",
                group="Голос",
                options=(
                    TTSSettingOption("aidar", "Айдар"),
                    TTSSettingOption("baya", "Бая"),
                    TTSSettingOption("kseniya", "Ксения (kseniya)"),
                    TTSSettingOption("xenia", "Ксения (xenia)"),
                    TTSSettingOption("eugene", "Евгений"),
                    TTSSettingOption("random", "Случайный голос"),
                ),
            ),

             TTSSettingDescriptor(
                key="speech_rate",
                label="Темп речи",
                control="choice",
                description=(
                    "Управление скоростью произношения "
                    "без изменения высоты голоса."
                ),
                group="Речь",
                options=tuple(
                    TTSSettingOption(
                        value=rate,
                        label=label,
                    )
                    for rate, label in SPEECH_RATE_LABELS.items()
                ),
            ),

            TTSSettingDescriptor(
                key="sample_rate",
                label="Частота дискретизации",
                control="choice",
                description="Частота выходного аудиосигнала.",
                group="Дополнительно",
                advanced=True,
                options=(
                    TTSSettingOption(8000, "8 кГц"),
                    TTSSettingOption(24000, "24 кГц"),
                    TTSSettingOption(48000, "48 кГц"),
                ),
            ),
        ),
    )