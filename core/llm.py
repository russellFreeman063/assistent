
import json
import urllib.request
import threading
import logging

logger = logging.getLogger("voice_assistant.llm")


# --------------------------------------------------
# Настройки Ollama
# --------------------------------------------------

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen32k:latest"


DEFAULT_SYSTEM_PROMPT = (
    "Ты локальная голосовая помощница. "
    "Общайся на русском языке. "
    "Отвечай естественно, понятно и по существу. "
    "Используй женские грамматические формы, когда говоришь о себе. "
    "Не используй Markdown, таблицы и списки, "
    "если они не нужны для понимания. "
    "Твои ответы будут произноситься голосом."
)


# --------------------------------------------------
# Класс языковой модели
# --------------------------------------------------

class LLMEngine:

    def __init__(self, system_prompt=None):

        self.system_prompt = (
            system_prompt or DEFAULT_SYSTEM_PROMPT
        )

        self.messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        self.cancel_event = threading.Event()
        self.current_response = None

    def set_system_prompt(self, prompt):
        """Изменить системный промпт."""

        self.system_prompt = prompt

        if self.messages:
            self.messages[0] = {
                "role": "system",
                "content": prompt
            }

    def set_history(self, messages):
        """Загрузить историю выбранного диалога."""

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
        """Очистить историю сообщений."""

        self.set_history([])

    def add_message(self, role, content):
        """Добавить сообщение в историю."""

        self.messages.append({
            "role": role,
            "content": content
        })

    def cancel_generation(self):
        """Запросить остановку генерации."""

        self.cancel_event.set()

        if self.current_response is not None:
            self.current_response.close()

    def generate(self, user_text):
        """Потоковая генерация ответа через Ollama."""

        self.cancel_event.clear()

        self.add_message("user", user_text)

        payload = {
            "model": OLLAMA_MODEL,
            "messages": self.messages,
            "think": False,
            "stream": True
        }

        request = urllib.request.Request(
            OLLAMA_URL,
            data=json.dumps(
                payload,
                ensure_ascii=False
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        answer_parts = []

        logger.info("Начата генерация ответа через Ollama")

        try:
            response = urllib.request.urlopen(
                request,
                timeout=180
            )

            self.current_response = response
            logger.info("Установлено соединение с Ollama")

            with response:

                for line in response:

                    if self.cancel_event.is_set():
                        break

                    if not line.strip():
                        continue

                    data = json.loads(
                        line.decode("utf-8")
                    )

                    content = data.get(
                        "message", {}
                    ).get("content", "")

                    if content:

                        answer_parts.append(content)
                        yield content

                    if data.get("done", False):
                        break

        except Exception:
            if not self.cancel_event.is_set():
                logger.exception("Ошибка генерации ответа через Ollama")
                raise

        finally:
            self.current_response = None

            if self.cancel_event.is_set():
                logger.info("Генерация ответа отменена")

         # Сохраняем ответ, включая частично сгенерированный.
        answer = "".join(answer_parts).strip()

        if answer:
            self.add_message("assistant", answer)

            if self.cancel_event.is_set():
                logger.info(
                    "Частичный ответ сохранён в контекст модели"
                )
            else:
                logger.info(
                    "Генерация ответа успешно завершена"
                )
