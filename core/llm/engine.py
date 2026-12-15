
import logging
import threading

from core.llm.base import LLMBase


logger = logging.getLogger("voice_assistant.llm")


DEFAULT_SYSTEM_PROMPT = (
    "Ты локальная голосовая помощница. "
    "Общайся на русском языке. "
    "Отвечай естественно, понятно и по существу. "
    "Используй женские грамматические формы, когда говоришь о себе. "
    "Не используй Markdown, таблицы и списки, "
    "если они не нужны для понимания. "
    "Твои ответы будут произноситься голосом."
)


class LLMEngine:

    def __init__(self, provider: LLMBase, system_prompt=None):
        self.provider = provider

        self.system_prompt = (
            system_prompt or DEFAULT_SYSTEM_PROMPT
        )

        self.messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        # Временная совместимость с текущим AssistantWorker.
        self.cancel_event = threading.Event()

    def set_system_prompt(self, prompt):
        self.system_prompt = prompt

        if self.messages:
            self.messages[0] = {
                "role": "system",
                "content": prompt
            }

    def set_history(self, messages):
        self.messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        for message in messages:
            role = message.get("role")
            content = message.get("content")

            if role not in ("user", "assistant"):
                continue

            if not isinstance(content, str) or not content:
                continue

            self.messages.append({
                "role": role,
                "content": content
            })

    def clear_history(self):
        self.set_history([])

    def add_message(self, role, content):
        self.messages.append({
            "role": role,
            "content": content
        })

    def cancel_generation(self):
        self.cancel_event.set()
        self.provider.cancel_generation()

    
    def generate(
        self,
        user_text,
        thinking: bool | None = None,
    ):

        self.cancel_event.clear()
        self.add_message("user", user_text)

        return self._generate_stream(thinking=thinking)

    def _generate_stream(
        self,
        thinking: bool | None = None,
    ):

        answer_parts = []

        logger.info("Начата генерация ответа")

        try:
            for content in self.provider.generate(
                self.messages,
                self.cancel_event,
                thinking=thinking,
            ):
                if self.cancel_event.is_set():
                    break

                if content:
                    answer_parts.append(content)
                    yield content

        except Exception:
            if not self.cancel_event.is_set():
                logger.exception("Ошибка генерации ответа")
                raise

        finally:
            answer = "".join(answer_parts).strip()

            if answer:
                self.add_message("assistant", answer)

                if self.cancel_event.is_set():
                    logger.info(
                        "Частичный ответ сохранён в контекст модели"
                    )
                else:
                    logger.info(
                        "Генерация ответа завершена"
                    )
