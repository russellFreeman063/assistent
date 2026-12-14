import logging
from dataclasses import dataclass

from application.services.assistant import AssistantService
from application.services.recording import RecordingService
from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService
from application.services.settings_service import SettingsService
from application.services.chat_backup_service import ChatBackupService

from infrastructure.storage.json_chat_repository import JsonChatRepository
from infrastructure.backups.json_chat_backup_codec import JsonChatBackupCodec
from core.llm import LLMEngine
from core.llm.providers.ollama import OllamaProvider
from core.llm.title_generator import LLMTitleGenerator
from core.settings import SettingsStore
from core.speech.engine import SpeechEngine
from core.speech.recognizer import FasterWhisperRecognizer
from core.speech.vad import SileroVAD
from core.tts.engine import TTSEngine
from core.tts.silero import SileroTTS


logger = logging.getLogger("voice_assistant")


@dataclass
class ApplicationContext:
    assistant_service: AssistantService
    recording_service: RecordingService
    chat_service: ChatService
    chat_backup_service: ChatBackupService
    conversation_service: ConversationService
    settings_service: SettingsService


def create_application_context() -> ApplicationContext:
    """Создаёт и связывает основные зависимости приложения."""

    # Настройки и журналирование
    settings_store = SettingsStore()

    settings_service = SettingsService(
        store=settings_store
    )

    settings_service.initialize()

    logger.info("Запуск приложения")

    # Движки
    speech = SpeechEngine(
        recognizer=FasterWhisperRecognizer(),
        vad=SileroVAD(),
    )

    llm = LLMEngine(
        provider=OllamaProvider()
    )

    title_generator = LLMTitleGenerator(
        provider=OllamaProvider()
    )

    tts = TTSEngine(
        synthesizer=SileroTTS()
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
    )