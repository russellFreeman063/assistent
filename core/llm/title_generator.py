from threading import Event

from core.llm.base import LLMBase


class LLMTitleGenerator:

    SYSTEM_PROMPT = (
        "Ты создаёшь короткие названия для диалогов. "
        "Определи главную тему по первому сообщению пользователя. "
        "Сформулируй название на языке пользователя. "
        "Используй от 2 до 6 слов. "
        "Не добавляй кавычки, пояснения и префиксы. "
        "Верни только название."
    )

    def __init__(self, provider: LLMBase):
        self.provider = provider
        self.cancel_event = Event()

    def generate_title(self, user_text):

        if not isinstance(user_text, str):
            raise TypeError("Текст запроса должен быть строкой.")

        if not user_text.strip():
            return None

        self.cancel_event.clear()

        messages = [
            {
                "role": "system",
                "content": self.SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": user_text,
            },
        ]

        parts = []

        for part in self.provider.generate(
            messages,
            self.cancel_event,
            thinking=False,
        ):
            if self.cancel_event.is_set():
                return None

            if part:
                parts.append(part)

        if self.cancel_event.is_set():
            return None

        title = "".join(parts).strip()

        if not title:
            return None

        title = title.splitlines()[0].strip()
        title = title.strip("\"'«»“”` ")
        title = " ".join(title.split())

        for prefix in ("Название:", "Заголовок:"):
            if title.lower().startswith(prefix.lower()):
                title = title[len(prefix):].strip()
                break

        if "</think>" in title:
            title = title.rsplit("</think>", 1)[-1].strip()

        elif "<think>" in title:
            return None
                
        return title or None

    def cancel_generation(self):
        self.cancel_event.set()
        self.provider.cancel_generation()