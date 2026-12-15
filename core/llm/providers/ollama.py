
import json
import threading
import urllib.request
import logging

from collections.abc import Iterator
from threading import Event

from core.llm.base import LLMBase


logger = logging.getLogger("voice_assistant.llm")


OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen32k:latest"


class OllamaProvider(LLMBase):

    def __init__(
        self,
        url: str = OLLAMA_URL,
        model: str = OLLAMA_MODEL,
        think: bool = False,
        timeout: float = 180,
    ):
        self.url = url
        self.model = model
        self.think = think
        self.timeout = timeout

        self.current_response = None
        self.response_lock = threading.Lock()

    def generate(
        self,
        messages: list[dict[str, str]],
        cancel_event: Event,
    ) -> Iterator[str]:

        payload = {
            "model": self.model,
            "messages": messages,
            "think": self.think,
            "stream": True,
        }

        request = urllib.request.Request(
            self.url,
            data=json.dumps(
                payload,
                ensure_ascii=False,
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            if cancel_event.is_set():
                return

            response = urllib.request.urlopen(
                request,
                timeout=self.timeout,
            )

            with self.response_lock:
                if cancel_event.is_set():
                    response.close()
                    return

                self.current_response = response

            logger.info(
                "Установлено соединение с Ollama. Модель: %s",
                self.model,
            )

            try:
                for line in response:

                    if cancel_event.is_set():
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
                        yield content

                    if data.get("done", False):
                        break

            finally:
                response.close()

        except Exception:
            if not cancel_event.is_set():
                logger.exception(
                    "Ошибка генерации ответа через Ollama"
                )
                raise

        finally:
            with self.response_lock:
                self.current_response = None

    def cancel_generation(self):
        with self.response_lock:
            if self.current_response is not None:
                self.current_response.close()
