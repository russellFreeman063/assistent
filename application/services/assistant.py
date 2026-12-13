class AssistantService:

    def __init__(self, speech, llm, tts):
        self.speech = speech
        self.llm = llm
        self.tts = tts

    def load_models(self, status_callback=None):
        if status_callback:
            status_callback("Загружаю Whisper...")

        self.speech.load_model()

        if status_callback:
            status_callback("Загружаю Silero TTS...")

        self.tts.load_model()

        if status_callback:
            status_callback("Все модели загружены.")