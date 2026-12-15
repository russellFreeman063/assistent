import gc
import logging
import threading

from collections.abc import Iterator
from pathlib import Path
from threading import Event

from core.llm.base import LLMBase


logger = logging.getLogger("voice_assistant.llm")


class LlamaCppProvider(LLMBase):

    def __init__(
        self,
        model_path: str,
        n_ctx: int = 4096,
        n_batch: int = 512,
        n_threads: int = 0,
        n_gpu_layers: int = 0,
        use_mmap: bool = True,
        chat_format: str | None = None,
        temperature: float = 0.7,
        top_p: float = 0.9,
        repeat_penalty: float = 1.1,
        max_tokens: int = 2048,
    ):
        self.model_path = model_path

        self.n_ctx = n_ctx
        self.n_batch = n_batch
        self.n_threads = n_threads
        self.n_gpu_layers = n_gpu_layers

        self.use_mmap = use_mmap
        self.chat_format = chat_format

        self.temperature = temperature
        self.top_p = top_p
        self.repeat_penalty = repeat_penalty
        self.max_tokens = max_tokens

        self._model = None

        self._model_lock = threading.RLock()
        self._generation_lock = threading.Lock()
        self._state_lock = threading.Lock()

        self._active_cancel_event = None

        self._default_chat_handler = None
        self._default_chat_format = None
        self._direct_chat_handler = None

    def load_model(self):
        """Загружает GGUF-модель, если она ещё не загружена."""

        with self._model_lock:

            if self._model is not None:
                return

            if not isinstance(self.model_path, str) or not self.model_path.strip():
                raise ValueError(
                    "Не указан путь к GGUF-модели llama.cpp."
                )

            model_path = Path(
                self.model_path
            ).expanduser()

            if not model_path.is_file():
                raise FileNotFoundError(
                    f"Файл модели не найден: {model_path}"
                )

            try:
                from llama_cpp import Llama

            except ModuleNotFoundError as exc:
                raise RuntimeError(
                    "Для использования llama.cpp необходимо "
                    "установить библиотеку llama-cpp-python."
                ) from exc

            model_options = {
                "model_path": str(model_path.resolve()),
                "n_ctx": self.n_ctx,
                "n_batch": self.n_batch,
                "n_threads": (
                    self.n_threads if self.n_threads > 0 else None
                ),
                "n_gpu_layers": self.n_gpu_layers,
                "use_mmap": self.use_mmap,
                "verbose": False,
            }

            if self.chat_format:
                model_options["chat_format"] = self.chat_format

            try:
                self._model = Llama(**model_options)

                self._default_chat_handler = self._model.chat_handler
                self._default_chat_format = self._model.chat_format
                self._direct_chat_handler = self._build_direct_chat_handler()

            except Exception as exc:
                logger.exception(
                    "Ошибка загрузки GGUF-модели: %s",
                    model_path,
                )

                raise RuntimeError(
                    f"Не удалось загрузить GGUF-модель: {model_path}. "
                    "Проверьте файл модели и параметры загрузки."
                ) from exc

            logger.info(
                "Модель llama.cpp загружена: %s. "
                "Контекст: %s, GPU layers: %s",
                model_path,
                self.n_ctx,
                self.n_gpu_layers,
            )

    def unload_model(self):
        """Освобождает модель и связанные с ней ресурсы."""

        # Не выгружаем модель во время генерации.
        with self._generation_lock:

            with self._model_lock:
                model = self._model
                self._model = None

            if model is None:
                return

            del model
            gc.collect()

            logger.info("Модель llama.cpp выгружена")

    def generate(
        self,
        messages: list[dict[str, str]],
        cancel_event: Event,
        *,
        thinking: bool | None = None,
    ) -> Iterator[str]:

        # Один экземпляр llama.cpp не должен одновременно
        # обслуживать несколько генераций.
        acquired = False

        try:
            while not cancel_event.is_set():

                acquired = self._generation_lock.acquire(
                    timeout=0.1
                )

                if acquired:
                    break

            if not acquired or cancel_event.is_set():
                return

            with self._state_lock:
                self._active_cancel_event = cancel_event

            self.load_model()

            if thinking is False:
                if self._direct_chat_handler is not None:
                    self._model.chat_handler = self._direct_chat_handler
                else:
                    logger.warning(
                        "Для этой GGUF-модели не найден шаблон "
                        "отключения Thinking. Используется стандартный."
                    )
                    self._model.chat_handler = self._default_chat_handler
                    self._model.chat_format = self._default_chat_format

            else:
                self._model.chat_handler = self._default_chat_handler
                self._model.chat_format = self._default_chat_format

            if cancel_event.is_set():
                return

            stream = self._model.create_chat_completion(
                messages=messages,
                temperature=self.temperature,
                top_p=self.top_p,
                repeat_penalty=self.repeat_penalty,
                max_tokens=self.max_tokens,
                stream=True,
            )

            try:
                for chunk in stream:

                    if cancel_event.is_set():
                        break

                    choices = chunk.get("choices", [])

                    if not choices:
                        continue

                    delta = choices[0].get("delta", {})
                    content = delta.get("content")

                    if isinstance(content, str) and content:
                        yield content

            finally:
                close_stream = getattr(stream, "close", None)

                if callable(close_stream):
                    close_stream()

        except Exception:
            if not cancel_event.is_set():
                logger.exception(
                    "Ошибка генерации ответа через llama.cpp"
                )
                raise

        finally:
            with self._state_lock:
                if self._active_cancel_event is cancel_event:
                    self._active_cancel_event = None

            if acquired:
                self._generation_lock.release()

    def cancel_generation(self):
        """Просит текущую генерацию остановиться."""

        with self._state_lock:
            cancel_event = self._active_cancel_event

        if cancel_event is not None:
            cancel_event.set()

    def _build_direct_chat_handler(self):
        """Создаёт вариант шаблона LFM2.5 без этапа Thinking."""

        template = self._model.metadata.get(
            "tokenizer.chat_template"
        )

        if not isinstance(template, str):
            return None

        thinking_prompt = (
            r'{{- "<|im_start|>assistant\n<think>" -}}'
        )

        direct_prompt = (
            r'{{- "<|im_start|>assistant\n</think>" -}}'
        )

        if thinking_prompt not in template:
            return None

        direct_template = template.replace(
            thinking_prompt,
            direct_prompt,
            1,
        )

        from llama_cpp import llama_chat_format

        eos_token_id = self._model.token_eos()
        bos_token_id = self._model.token_bos()

        low_level_model = self._model._model

        eos_token = (
            low_level_model.token_get_text(eos_token_id)
            if eos_token_id >= 0 else ""
        )

        bos_token = (
            low_level_model.token_get_text(bos_token_id)
            if bos_token_id >= 0 else ""
        )

        formatter = llama_chat_format.Jinja2ChatFormatter(
            template=direct_template,
            eos_token=eos_token,
            bos_token=bos_token,
            stop_token_ids=(
                [eos_token_id] if eos_token_id >= 0 else None
            ),
        )

        return formatter.to_chat_handler()