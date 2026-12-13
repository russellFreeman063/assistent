import logging
from dataclasses import dataclass

from application.services.assistant import AssistantService
from application.services.recording import RecordingService
from application.services.chat_service import ChatService
from application.services.conversation_service import ConversationService

from core.history import HistoryStore
from core.llm import LLMEngine
from core.llm.providers.ollama import OllamaProvider
from core.logging_config import set_logging_enabled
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
    conversation_service: ConversationService
    settings: SettingsStore


def create_application_context() -> ApplicationContext:
    """Создаёт и связывает основные зависимости приложения."""

    # Настройки и журналирование
    settings = SettingsStore()

    set_logging_enabled(
        settings.get("diagnostics_enabled")
    )

    logger.info("Запуск приложения")

    # Движки
    speech = SpeechEngine(
        recognizer=FasterWhisperRecognizer(),
        vad=SileroVAD(),
    )

    llm = LLMEngine(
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
    history = HistoryStore()

    chat_service = ChatService(
        history=history
    )

    conversation_service = ConversationService(
        chat_service=chat_service,
        llm=llm
    )

    logger.info("Зависимости приложения созданы")

    return ApplicationContext(
        assistant_service=assistant_service,
        recording_service=recording_service,
        chat_service=chat_service,
        conversation_service=conversation_service,
        settings=settings,
    )