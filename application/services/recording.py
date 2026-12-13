class RecordingService:

    def __init__(self, speech):
        self.speech = speech

    def start_recording(self):
        self.speech.start_recording()

    def stop_recording(self):
        return self.speech.stop_recording()

    def cancel_recording(self):
        self.speech.cancel_recording()

    def get_silence_duration(self):
        return self.speech.get_silence_duration()

    def start_interruption_monitor(self):
        self.speech.start_interruption_monitor()

    def has_interruption(self):
        return self.speech.has_interruption()