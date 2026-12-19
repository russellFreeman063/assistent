import re


class SentenceTextBuffer:
    """Накапливает текст, выделяет предложения и формирует фрагменты TTS."""

    _TERMINATORS = frozenset(".!?…")
    _CLOSING = frozenset("\"'”’»)]}")

    _ABBREVIATIONS = (
        "т.д.",
        "т.п.",
        "т.е.",
        "т.к.",
        "и т.д.",
        "и т.п.",
        "г.",
        "ул.",
        "д.",
        "им.",
        "др.",
        "см.",
        "стр.",
        "рис.",
    )

    def __init__(
        self,
        *,
        max_chars=None,
        short_first_sentence_words=3,
    ):
        if (
            max_chars is not None
            and (
                type(max_chars) is not int
                or max_chars <= 0
            )
        ):
            raise ValueError(
                "max_chars должен быть положительным целым числом или None."
            )

        if (
            type(short_first_sentence_words) is not int
            or short_first_sentence_words < 0
        ):
            raise ValueError(
                "short_first_sentence_words должен быть "
                "неотрицательным целым числом."
            )

        self.max_chars = max_chars
        self.short_first_sentence_words = short_first_sentence_words

        self._buffer = ""
        self._pending_first = None
        self._sentence_count = 0
        self._finished = False

    def feed(self, text):
        """Добавляет очередную порцию текста и возвращает готовые фрагменты."""

        if self._finished:
            raise RuntimeError("Буфер уже завершён.")

        if not isinstance(text, str):
            raise TypeError("Фрагмент текста должен быть строкой.")

        self._buffer += text

        chunks = []

        while True:
            boundary = self._find_sentence_boundary(
                self._buffer
            )

            if boundary is None:
                break

            sentence = self._buffer[:boundary].strip()

            self._buffer = self._buffer[boundary:].lstrip()

            if sentence:
                chunks.extend(
                    self._accept_sentence(sentence)
                )

        return chunks

    def finish(self):
        """Завершает обработку и возвращает оставшийся текст."""

        if self._finished:
            return []

        self._finished = True

        chunks = []

        remaining = self._buffer.strip()
        self._buffer = ""

        if remaining:
            chunks.extend(
                self._accept_sentence(remaining)
            )

        if self._pending_first is not None:
            chunks.extend(
                self._split_long_text(self._pending_first)
            )

            self._pending_first = None

        return chunks

    def _find_sentence_boundary(self, text):
        """Ищет завершённое предложение, учитывая многоточия и кавычки."""

        for index, character in enumerate(text):

            if character not in self._TERMINATORS:
                continue

            end = index + 1

            # Объединяем последовательности вроде ?!, !!! и ...
            while (
                end < len(text)
                and text[end] in self._TERMINATORS
            ):
                end += 1

            punctuation = text[index:end]

            # Закрывающие кавычки и скобки относятся к предложению.
            while (
                end < len(text)
                and text[end] in self._CLOSING
            ):
                end += 1

            # Не разделяем текст, пока не увидели следующий символ.
            # Это важно, когда LLM передаёт многоточие частями.
            if end >= len(text):
                return None

            if text[end].isspace():

                if (
                    punctuation == "."
                    and self._is_abbreviation(text[:index + 1])
                ):
                    continue

                return end

        return None

    def _is_abbreviation(self, prefix):
        normalized = prefix.rstrip().casefold()

        return any(
            normalized.endswith(value)
            for value in self._ABBREVIATIONS
        )

    def _accept_sentence(self, sentence):
        self._sentence_count += 1

        # Только первое короткое предложение ждёт следующее.
        if (
            self._sentence_count == 1
            and len(sentence.split())
            <= self.short_first_sentence_words
        ):
            self._pending_first = sentence
            return []

        if self._pending_first is not None:

            sentence = (
                f"{self._pending_first} {sentence}"
            )

            self._pending_first = None

        return self._split_long_text(sentence)

    def _split_long_text(self, text):
        """Разбивает длинный фрагмент по словам, сохраняя пунктуацию."""

        if (
            self.max_chars is None
            or len(text) <= self.max_chars
        ):
            return [text]

        chunks = []
        remaining = text

        while len(remaining) > self.max_chars:

            window = remaining[:self.max_chars + 1]

            # По возможности выбираем естественную паузу.
            punctuation_cuts = [
                match.end()
                for match in re.finditer(
                    r"[,;:—–](?=\s)",
                    window,
                )
                if match.end() <= self.max_chars
            ]

            cut = None

            if (
                punctuation_cuts
                and punctuation_cuts[-1] >= self.max_chars * 0.6
            ):
                cut = punctuation_cuts[-1]

            # В остальных случаях делим по пробелу.
            if cut is None:
                cut = window.rfind(" ")

            if cut <= 0:
                raise ValueError(
                    "Нельзя разделить длинное слово "
                    "по допустимой длине фрагмента."
                )

            chunk = remaining[:cut].strip()

            if not chunk:
                raise ValueError(
                    "Не удалось сформировать непустой фрагмент TTS."
                )

            chunks.append(chunk)

            remaining = remaining[cut:].strip()

        if remaining:
            chunks.append(remaining)

        return chunks