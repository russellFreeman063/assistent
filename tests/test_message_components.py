import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from ui.widgets.message_components import MessageListView


class MessageComponentsTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.app = QApplication.instance()

        if cls.app is None:
            cls.app = QApplication([])

    def setUp(self):

        self.view = MessageListView()

        self.calls = []
        self.view.on_speak = (
            lambda message_id, content: (
                self.calls.append((message_id, content))
            )
        )

        self.messages = [
            {
                "id": "user-1",
                "role": "user",
                "content": "Привет",
            },
            {
                "id": "assistant-1",
                "role": "assistant",
                "content": "Здравствуйте!",
            },
        ]

        self.view.set_messages(self.messages)

    def tearDown(self):

        self.view.close()
        self.view.deleteLater()
        self.app.processEvents()

    def test_assistant_message_has_speak_button(self):

        card = self.view.cards["assistant-1"]

        self.assertTrue(
            hasattr(card, "speak_button")
        )

        self.assertEqual(
            card.speak_button.text(),
            "Озвучить",
        )

    def test_user_message_has_no_speak_button(self):

        card = self.view.cards["user-1"]

        self.assertFalse(
            hasattr(card, "speak_button")
        )

    def test_speak_button_calls_view_callback(self):

        card = self.view.cards["assistant-1"]
        card.set_actions_visible(True)

        card.speak_button.click()

        self.assertEqual(
            self.calls,
            [("assistant-1", "Здравствуйте!")],
        )

    def test_speech_disabled_disables_button(self):

        self.view.set_speech_enabled(False)

        card = self.view.cards["assistant-1"]

        self.assertFalse(
            card.speak_button.isEnabled()
        )

    def test_speaking_state_disables_button(self):

        card = self.view.cards["assistant-1"]

        self.view.set_speaking_message("assistant-1")

        self.assertEqual(
            card.speak_button.text(),
            "Озвучивается...",
        )

        self.assertFalse(
            card.speak_button.isEnabled()
        )

    def test_speaking_state_is_restored_after_history_refresh(self):

        self.view.set_speaking_message("assistant-1")

        self.view.set_messages(self.messages)

        card = self.view.cards["assistant-1"]

        self.assertEqual(
            card.speak_button.text(),
            "Озвучивается...",
        )

        self.assertFalse(
            card.speak_button.isEnabled()
        )

        self.view.set_speaking_message(None)

        self.assertEqual(
            card.speak_button.text(),
            "Озвучить",
        )


if __name__ == "__main__":
    unittest.main()