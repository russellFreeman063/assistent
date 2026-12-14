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

    def generate_title(self, user_text):

        if not isinstance(user_text, str):
            raise TypeError("Текст запроса должен быть строкой.")

        if not user_text.strip():
            return None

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

        cancel_event = Event()

        for part in self.provider.generate(
            messages,
            cancel_event,
        ):
            if part:
                parts.append(part)

        title = "".join(parts).strip()

        if not title:
            return None

        # Берём только первую строку.
        title = title.splitlines()[0].strip()

        # Убираем возможные кавычки и лишние пробелы.
        title = title.strip("\"'«»“”` ")
        title = " ".join(title.split())

        for prefix in ("Название:", "Заголовок:"):
            if title.lower().startswith(prefix.lower()):
                title = title[len(prefix):].strip()
                break

        return title or None