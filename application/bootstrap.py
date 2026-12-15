import logging
from dataclasses import dataclass

from application.factories.asr_factory import ASRFactory
from application.factories.llm_provider_factory import LLMProviderFactory
from application.factories.vad_factory import VADFactory
from application.factories.tts_factory import TTSFactory
from application.services.assistant import AssistantService
from application.services.recording import RecordingService
from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService
from application.services.settings_service import SettingsService
from application.services.chat_backup_service import ChatBackupService
from application.factories.llm_provider_factory import LLMProviderFactory

from infrastructure.storage.json_engine_config_store import JsonEngineConfigStore
from infrastructure.storage.json_chat_repository import JsonChatRepository
from infrastructure.backups.json_chat_backup_codec import JsonChatBackupCodec
from core.llm import LLMEngine
from core.llm.title_generator import LLMTitleGenerator
from core.settings import SettingsStore
from core.speech.engine import SpeechEngine
from core.tts.engine import TTSEngine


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


def create_application_context() -> ApplicationContext:
    """Создаёт и связывает основные зависимости приложения."""

    # Настройки и журналирование
    settings_store = SettingsStore()

    settings_service = SettingsService(
        store=settings_store
    )

    settings_service.initialize()
    
    engine_config_store = JsonEngineConfigStore()
    llm_config = engine_config_store.get_engine("llm")

    asr_config = engine_config_store.get_engine("asr")
    vad_config = engine_config_store.get_engine("vad")
    tts_config = engine_config_store.get_engine("tts")

    logger.info("Запуск приложения")

    # Движки

    speech = SpeechEngine(
        recognizer=ASRFactory.create(asr_config),
        vad=VADFactory.create(vad_config),
    )

    llm = LLMEngine(
        provider=LLMProviderFactory.create(llm_config)
    )

    title_generator = LLMTitleGenerator(
        provider=LLMProviderFactory.create(llm_config)
    )

    tts = TTSEngine(
        synthesizer=TTSFactory.create(tts_config)
    )

    # Прикладные сервисы
    
    recording_service = RecordingService(
        speech=speech
    )

    assistant_service = AssistantService(
        speech=speech,
        llm=llm,
        tts=tts,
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

    logger.info("Зависимости приложения созданы")

    return ApplicationContext(
        assistant_service=assistant_service,
        recording_service=recording_service,
        chat_service=chat_service,
        conversation_service=conversation_service,
        settings_service=settings_service,
        chat_backup_service=chat_backup_service,
        engine_config_store=engine_config_store,
    )