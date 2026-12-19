import logging
from dataclasses import dataclass
from pathlib import Path

from application.factories.asr_factory import ASRFactory
from application.factories.llm_provider_factory import LLMProviderFactory
from application.factories.tts_factory import TTSFactory
from application.factories.vad_factory import VADFactory

from application.services.assistant import AssistantService
from application.services.recording import RecordingService
from application.services.engine_manager import EngineManager
from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService
from application.services.settings_service import SettingsService
from application.services.chat_backup_service import ChatBackupService
from application.services.managed_llm_provider import ManagedLLMProvider
from application.services.engine_configuration_service import (
    EngineConfigurationService,
)
from application.services.tts_service import TTSService
from application.services.call_audio_service import CallAudioService
from application.services.call_session_service import CallSessionService
from application.services.call_conversation_service import (
    CallConversationService,
)

from infrastructure.storage.json_engine_config_store import JsonEngineConfigStore
from infrastructure.storage.json_chat_repository import JsonChatRepository
from infrastructure.backups.json_chat_backup_codec import JsonChatBackupCodec

from core.llm import LLMEngine
from core.llm.title_generator import LLMTitleGenerator
from core.speech.engine import SpeechEngine
from core.tts.engine import TTSEngine
from core.settings import DEFAULT_APPLICATION_SETTINGS
from infrastructure.storage.json_settings_store import JsonSettingsStore


logger = logging.getLogger("voice_assistant")


@dataclass
class ApplicationContext:
    assistant_service: AssistantService
    recording_service: RecordingService
    chat_service: ChatService
    chat_backup_service: ChatBackupService
    conversation_service: ConversationService
    settings_service: SettingsService
    engine_config_store: JsonEngineConfigStore
    engine_manager: EngineManager
    engine_configuration_service: EngineConfigurationService
    tts_factory: TTSFactory
    tts_service: TTSService
    call_audio_service: CallAudioService
    call_session_service: CallSessionService
    call_conversation_service: CallConversationService


def create_application_context() -> ApplicationContext:
    """Создаёт и связывает основные зависимости приложения."""

    # Настройки и журналирование
    project_dir = Path(__file__).resolve().parents[1]

    settings_store = JsonSettingsStore(
        file_path=project_dir / "config" / "settings.json",
        defaults=DEFAULT_APPLICATION_SETTINGS,
    )

    settings_service = SettingsService(
        store=settings_store
    )

    settings_service.initialize()

    engine_config_store = JsonEngineConfigStore()

    engine_configuration_service = EngineConfigurationService(
        config_store=engine_config_store
    )

    tts_factory = TTSFactory()

    llm_config = engine_config_store.get_engine("llm")
    asr_config = engine_config_store.get_engine("asr")
    vad_config = engine_config_store.get_engine("vad")
    tts_config = engine_config_store.get_engine("tts")

    logger.info("Запуск приложения")

    # Менеджер движков.
    # Регистрация не создаёт модель — она будет создана
    # только при первом обращении к микрофону.
    engine_manager = EngineManager(
        idle_timeout_seconds=600
    )

    engine_manager.register(
        name="asr",
        factory=lambda: ASRFactory.create(asr_config),
        loader=lambda recognizer: recognizer.load_model(),
        unloader=lambda recognizer: recognizer.unload_model(),
        enabled=asr_config["enabled"],
    )

    # VAD используется в голосовом режиме.
    # Модель загружается только при запуске звонка.
    engine_manager.register(
        name="vad",
        factory=lambda: VADFactory.create(vad_config),
        loader=lambda vad: vad.load_model(),
        unloader=lambda vad: vad.unload_model(),
        enabled=vad_config["enabled"],
    )

    # LLM регистрируется без создания провайдера.
    # Локальная модель будет загружена при первом запросе.
    engine_manager.register(
        name="llm",
        factory=lambda: LLMProviderFactory.create(llm_config),
        loader=lambda provider: provider.load_model(),
        unloader=lambda provider: provider.unload_model(),
        enabled=llm_config["enabled"],
        auto_unload=llm_config["provider"] == "llama_cpp",
    )

    # TTS создаётся и загружается только при первом озвучивании.
    engine_manager.register(
        name="tts",
        factory=lambda: TTSEngine(
            synthesizer=tts_factory.create(tts_config)
        ),
        loader=lambda engine: engine.load_model(),
        unloader=lambda engine: engine.unload_model(),
        enabled=tts_config["enabled"],
    )

    # SpeechEngine создаётся без конкретных моделей.
    speech = SpeechEngine()

    call_audio_service = CallAudioService(
        speech=speech,
        engine_manager=engine_manager,
        idle_timeout_seconds=600,
    )

    call_session_service = CallSessionService(
    audio_service=call_audio_service,
)

    # Единая управляемая прослойка для всех LLM-сервисов.
    llm_provider = ManagedLLMProvider(
        engine_manager=engine_manager,
        engine_name="llm",
    )

    llm = LLMEngine(
        provider=llm_provider
    )

    title_generator = LLMTitleGenerator(
        provider=llm_provider
    )

    # Прикладные сервисы
    recording_service = RecordingService(
        speech=speech,
        engine_manager=engine_manager,
    )

    tts_service = TTSService(
        engine_manager=engine_manager,
    )

    assistant_service = AssistantService(
        llm=llm,
    )

    # История и управление диалогами
    chat_repository = JsonChatRepository()

    chat_service = ChatService(
        repository=chat_repository
    )

    chat_backup_service = ChatBackupService(
        chat_service=chat_service,
        codec=JsonChatBackupCodec(),
    )

    conversation_service = ConversationService(
        chat_service=chat_service,
        llm=llm,
        title_generator=title_generator,
    )

    call_conversation_service = CallConversationService(
    call_session_service=call_session_service,
    conversation_service=conversation_service,
    assistant_service=assistant_service,
    tts_service=tts_service,
)

    logger.info("Зависимости приложения созданы")

    return ApplicationContext(
        assistant_service=assistant_service,
        recording_service=recording_service,
        chat_service=chat_service,
        conversation_service=conversation_service,
        settings_service=settings_service,
        chat_backup_service=chat_backup_service,
        engine_config_store=engine_config_store,
        engine_manager=engine_manager,
        engine_configuration_service=engine_configuration_service,
        tts_factory=tts_factory,
        tts_service=tts_service,
        call_audio_service=call_audio_service,
        call_session_service=call_session_service,
        call_conversation_service=call_conversation_service,
    )