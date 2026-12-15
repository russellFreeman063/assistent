import logging

from PySide6.QtCore import QObject, QTimer


logger = logging.getLogger("voice_assistant.voice_controller")


class VoiceController(QObject):

    def __init__(
        self,
        *,
        recording_service,
        application_controller,
        record_button,
        chat_id_provider,
        status_callback,
        update_controls_callback,
        thinking_provider,
        parent=None,
    ):
        super().__init__(parent)

        self.recording_service = recording_service
        self.application_controller = application_controller

        self.record_button = record_button
        self.chat_id_provider = chat_id_provider

        self.status_callback = status_callback
        self.update_controls_callback = update_controls_callback
        self.thinking_provider = thinking_provider

        # Состояние голосового режима.
        self.recording = False
        self.pending_recording_start = False
        self.recording_prepared = False
        self.pending_voice_audio = None

        # Контроль тишины.
        self.silence_timer = QTimer(self)
        self.silence_timer.setInterval(100)
        self.silence_timer.timeout.connect(
            self.check_recording_silence
        )

        self.application_controller.recording_prepared.connect(
            self.on_recording_prepared
        )

    # --------------------------------------------------
    # Подготовка и запуск записи
    # --------------------------------------------------

    def toggle_recording(self):

        if self.application_controller.busy:
            return

        if not self.recording:

            self.pending_recording_start = True
            self.recording_prepared = False

            self.status_callback(
                "Подготавливаю микрофон..."
            )

            started = self.application_controller.start_worker(
                mode="prepare_recording",
                chat_id=self.chat_id_provider(),
            )

            if not started:
                self.pending_recording_start = False
                self.update_controls_callback()

        else:
            self.finish_recording()

    def on_recording_prepared(self):
        self.recording_prepared = True

    def on_worker_finished(self):
        """
        Обрабатывает голосовые действия после завершения
        общего рабочего потока.

        Возвращает True, если завершение было обработано
        голосовым контроллером.
        """

        if self.pending_recording_start:

            self.pending_recording_start = False

            if self.recording_prepared:

                self.recording_prepared = False

                try:
                    self.recording_service.start_recording()

                    logger.info("Пользователь начал запись")

                    self.recording = True
                    self.silence_timer.start()

                    self.record_button.setText(
                        "Остановить запись"
                    )

                    self.update_controls_callback()

                    self.status_callback(
                        "Слушаю... Говорите."
                    )

                except Exception as exc:

                    logger.exception(
                        "Не удалось начать запись"
                    )

                    self.update_controls_callback()

                    self.status_callback(
                        f"Ошибка записи: {exc}"
                    )

            else:
                self.recording_prepared = False
                self.update_controls_callback()

            return True

        if self.pending_voice_audio is not None:

            audio = self.pending_voice_audio
            self.pending_voice_audio = None

            self.start_voice_request(audio)

            return True

        return False

    # --------------------------------------------------
    # Контроль тишины
    # --------------------------------------------------

    def check_recording_silence(self):

        if not self.recording:
            self.silence_timer.stop()
            return

        silence_duration = (
            self.recording_service.get_silence_duration()
        )

        if silence_duration is not None and silence_duration >= 2.0:

            self.silence_timer.stop()

            self.status_callback(
                "Обнаружена тишина. Завершаю запись..."
            )

            self.finish_recording()

    # --------------------------------------------------
    # Завершение записи
    # --------------------------------------------------

    def finish_recording(self):

        try:
            self.silence_timer.stop()

            audio = self.recording_service.stop_recording()

            logger.info("Пользователь завершил запись")

            self.recording = False

            self.record_button.setText(
                "🎙 Начать запись"
            )

            if audio is None:

                self.update_controls_callback()

                self.status_callback(
                    "Запись слишком короткая или пустая."
                )

                return

            if self.application_controller.busy:

                self.pending_voice_audio = audio

                self.status_callback(
                    "Запись принята. Ожидаю завершения предыдущего ответа..."
                )

                return

            self.start_voice_request(audio)

        except Exception as exc:

            logger.exception(
                "Ошибка обработки записи в интерфейсе"
            )

            self.recording = False

            self.record_button.setText(
                "🎙 Начать запись"
            )

            self.update_controls_callback()

            self.status_callback(
                f"Ошибка обработки записи: {exc}"
            )

    def start_voice_request(self, audio):

        started = self.application_controller.start_worker(
            mode="voice",
            chat_id=self.chat_id_provider(),
            audio=audio,
            thinking=self.thinking_provider(),
        )

        if not started:
            self.update_controls_callback()

    # --------------------------------------------------
    # Отмена записи
    # --------------------------------------------------

    def cancel_recording(self):

        logger.info("Пользователь отменил запись")

        if not self.recording:
            return

        self.silence_timer.stop()

        self.recording_service.cancel_recording()

        self.recording = False

        self.record_button.setText(
            "🎙 Начать запись"
        )

        self.update_controls_callback()

        self.status_callback(
            "Запись отменена."
        )

    # --------------------------------------------------
    # Завершение приложения
    # --------------------------------------------------

    def shutdown(self):

        self.silence_timer.stop()

        if self.recording:

            try:
                self.recording_service.cancel_recording()

            except Exception:
                logger.exception(
                    "Ошибка отмены записи при закрытии приложения"
                )

            self.recording = False

        self.pending_recording_start = False
        self.recording_prepared = False
        self.pending_voice_audio = None