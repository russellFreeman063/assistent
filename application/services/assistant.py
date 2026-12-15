import logging


logger = logging.getLogger("voice_assistant.assistant")


class AssistantService:

    def __init__(self, llm):
        self.llm = llm

    def generate_response(
        self,
        text,
        status_callback=None,
        assistant_started_callback=None,
        token_callback=None,
        answer_completed_callback=None,
        thinking: bool | None = None,
    ):
        """Генерирует текстовый ответ через LLM."""

        if not text:
            return ""

        answer_parts = []

        if status_callback:
            status_callback("Ассистент думает...")

        if assistant_started_callback:
            assistant_started_callback()

        try:
            for part in self.llm.generate(
                text,
                thinking=thinking,
            ):

                if self.llm.cancel_event.is_set():
                    break

                answer_parts.append(part)

                if token_callback:
                    token_callback(part)

        except Exception:
            logger.exception("Ошибка генерации ответа LLM")
            raise

        answer = "".join(answer_parts).strip()

        # Сохраняем в том числе частичный ответ при отмене.
        if answer and answer_completed_callback:
            answer_completed_callback(answer)

        if self.llm.cancel_event.is_set():
            if status_callback:
                status_callback("Ответ остановлен.")

            return answer

        if not answer:
            if status_callback:
                status_callback("Ответ пустой.")

            return ""

        if status_callback:
            status_callback("Готов к работе.")

        return answer

    def cancel_response(self):
        """Останавливает генерацию LLM."""

        self.llm.cancel_generation()