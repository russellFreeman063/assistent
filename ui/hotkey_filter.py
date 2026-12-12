from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter


class HotkeyEventFilter(QAbstractNativeEventFilter):

    def __init__(self, hotkey, parent=None):
        super().__init__()
        self.hotkey = hotkey

    def nativeEventFilter(self, event_type, message):

        msg = wintypes.MSG.from_address(int(message))

        if msg.message == self.hotkey.WM_HOTKEY:
            self.hotkey.handle_hotkey(msg.wParam)
            return True, 0

        return False, 0
