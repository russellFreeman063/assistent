
import json
import threading
import urllib.request
import logging

from collections.abc import Iterator

from core.llm.base import LLMBase


logger = logging.getLogger("voice_assistant.llm")


OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "qwen32k:latest"


class OllamaProvider(LLMBase):

    def __init__(self):
        self.cancel_event = threading.Event()
        self.current_response = None
        self.response_lock = threading.Lock()

    def generate(
        self,
        messages: list[dict[str, str]],
    ) -> Iterator[str]:

        self.cancel_event.clear()

        payload = {
            "model": OLLAMA_MODEL,
            "messages": messages,
            "think": False,
            "stream": True,
        }

        request = urllib.request.Request(
            OLLAMA_URL,
            data=json.dumps(
                payload,
                ensure_ascii=False,
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            response = urllib.request.urlopen(
                request,
                timeout=180,
            )

            with self.response_lock:
                if self.cancel_event.is_set():
                    response.close()
                    return

                self.current_response = response

            logger.info("Установлено соединение с Ollama")

            try:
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
                        yield content

                    if data.get("done", False):
                        break

            finally:
                response.close()

        except Exception:
            if not self.cancel_event.is_set():
                logger.exception(
                    "Ошибка генерации ответа через Ollama"
                )
                raise

        finally:
            with self.response_lock:
                self.current_response = None

    def cancel_generation(self):
        self.cancel_event.set()

        with self.response_lock:
            if self.current_response is not None:
                self.current_response.close()
