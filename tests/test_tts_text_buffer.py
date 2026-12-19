import unittest

from core.tts.text_buffer import SentenceTextBuffer


def process_text(text, max_chars=None):
    buffer = SentenceTextBuffer(max_chars=max_chars)

    return (
        buffer.feed(text)
        + buffer.finish()
    )


class SentenceTextBufferTests(unittest.TestCase):

    def test_splits_normal_sentences(self):
        result = process_text(
            "Первое длинное предложение здесь. "
            "Второе тоже достаточно длинное! "
            "Третье тоже достаточно длинное?"
        )

        self.assertEqual(
            result,
            [
                "Первое длинное предложение здесь.",
                "Второе тоже достаточно длинное!",
                "Третье тоже достаточно длинное?",
            ],
        )

    def test_merges_only_short_first_sentence(self):
        result = process_text(
            "Да. Продолжаем работу. Следующее предложение."
        )

        self.assertEqual(
            result,
            [
                "Да. Продолжаем работу.",
                "Следующее предложение.",
            ],
        )

    def test_keeps_short_first_sentence_without_second(self):
        result = process_text("Да.")

        self.assertEqual(result, ["Да."])

    def test_merges_short_first_with_unterminated_tail(self):
        result = process_text(
            "Да. Продолжаем без точки"
        )

        self.assertEqual(
            result,
            ["Да. Продолжаем без точки"],
        )

    def test_handles_ascii_ellipsis_split_between_fragments(self):
        buffer = SentenceTextBuffer()

        result = []

        result.extend(buffer.feed("Ну."))
        result.extend(buffer.feed("."))
        result.extend(buffer.feed(". Давайте спокойно"))
        result.extend(buffer.feed(" начнем работу."))
        result.extend(buffer.feed(" Всё готово."))

        result.extend(buffer.finish())

        self.assertEqual(
            result,
            [
                "Ну... Давайте спокойно начнем работу.",
                "Всё готово.",
            ],
        )

    def test_handles_unicode_ellipsis(self):
        result = process_text(
            "Ну… Давайте спокойно начнем работу. "
            "Потом всё проверим."
        )

        self.assertEqual(
            result,
            [
                "Ну… Давайте спокойно начнем работу.",
                "Потом всё проверим.",
            ],
        )

    def test_preserves_quotes(self):
        result = process_text(
            "Первое длинное предложение здесь. "
            "«Второе предложение!» "
            "Третье длинное предложение здесь."
        )

        self.assertEqual(
            result,
            [
                "Первое длинное предложение здесь.",
                "«Второе предложение!»",
                "Третье длинное предложение здесь.",
            ],
        )

    def test_does_not_split_common_abbreviation(self):
        result = process_text(
            "Всё стало ясно, т.е. теперь работаем дальше. "
            "Следующее длинное предложение."
        )

        self.assertEqual(
            result,
            [
                "Всё стало ясно, т.е. теперь работаем дальше.",
                "Следующее длинное предложение.",
            ],
        )

    def test_splits_long_sentence_without_losing_words(self):
        text = (
            "Первое длинное предложение, "
            "которое нужно разделить на несколько "
            "фрагментов без потери слов."
        )

        result = process_text(
            text,
            max_chars=35,
        )

        self.assertGreater(len(result), 1)

        self.assertTrue(
            all(len(chunk) <= 35 for chunk in result)
        )

        self.assertEqual(
            " ".join(result),
            text,
        )

    def test_rejects_non_string_fragment(self):
        buffer = SentenceTextBuffer()

        with self.assertRaises(TypeError):
            buffer.feed(None)

    def test_rejects_feed_after_finish(self):
        buffer = SentenceTextBuffer()
        buffer.finish()

        with self.assertRaises(RuntimeError):
            buffer.feed("Новый текст")

    def test_finish_is_idempotent(self):
        buffer = SentenceTextBuffer()

        self.assertEqual(buffer.feed("Проверка"), [])

        self.assertEqual(
            buffer.finish(),
            ["Проверка"],
        )

        self.assertEqual(buffer.finish(), [])


if __name__ == "__main__":
    unittest.main()