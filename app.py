import logging
import sys

from PySide6.QtWidgets import QApplication

from application.bootstrap import create_application_context
from ui.main_window import AssistantWindow


logger = logging.getLogger("voice_assistant.app")


def main():

    app = QApplication(sys.argv)

    context = create_application_context()

    window = AssistantWindow(context)
    window.show()

    logger.info("Главное окно приложения открыто")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()