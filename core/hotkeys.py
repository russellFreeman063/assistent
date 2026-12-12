import ctypes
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

class GlobalHotkey:

    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_SHIFT = 0x0004
    MOD_WIN = 0x0008

    WM_HOTKEY = 0x0312

    def __init__(self, callback):
        self.callback = callback
        self.cancel_callback = None
        self.user32 = ctypes.WinDLL(
            "user32",
            use_last_error=True
        )
        self.hotkey_id = 1
        self.cancel_hotkey_id = 2
        self.registered = set()

        self.user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT
        ]
        self.user32.RegisterHotKey.restype = wintypes.BOOL

        self.user32.UnregisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int
        ]
        self.user32.UnregisterHotKey.restype = wintypes.BOOL

    def parse_hotkey(self, hotkey):

        parts = hotkey.lower().split("+")

        modifiers = 0
        key = None

        for part in parts:

            part = part.strip()

            if part == "ctrl":
                modifiers |= self.MOD_CONTROL

            elif part == "shift":
                modifiers |= self.MOD_SHIFT

            elif part == "alt":
                modifiers |= self.MOD_ALT

            elif part in ("win", "meta"):
                modifiers |= self.MOD_WIN

            elif part == "space":
                key = 0x20

            elif len(part) == 1:
                key = ord(part.upper())

            elif part.startswith("f") and part[1:].isdigit():
                number = int(part[1:])

                if 1 <= number <= 24:
                    key = 0x70 + number - 1

        if key is None:
            raise ValueError("Не удалось определить клавишу.")

        if modifiers == 0:
            raise ValueError(
                "Нужно использовать Ctrl, Shift, Alt или Win."
            )

        return modifiers, key

    def register_from_settings(self, hotkey):

        modifiers, key = self.parse_hotkey(hotkey)

        result = self.register(modifiers, key)

        if not result:
            error_code = ctypes.get_last_error()

            raise RuntimeError(
                f"Не удалось зарегистрировать горячую клавишу. "
                f"Код ошибки Windows: {error_code}"
            )

        return True

    def register(self, modifiers, key, hotkey_id=1):

        result = self.user32.RegisterHotKey(
            None,
            hotkey_id,
            modifiers,
            key
        )

        if result:
            self.registered.add(hotkey_id)

        return result

    def unregister(self):

        for hotkey_id in list(self.registered):
            self.user32.UnregisterHotKey(None, hotkey_id)

        self.registered.clear()

    def handle_hotkey(self, hotkey_id):

        if hotkey_id == self.hotkey_id:
            self.callback()

        elif hotkey_id == self.cancel_hotkey_id:
            self.cancel_callback()


    def register_cancel(self, hotkey):

        modifiers, key = self.parse_hotkey(hotkey)

        result = self.register(
            modifiers,
            key,
            self.cancel_hotkey_id
        )

        if not result:
            raise RuntimeError(
                f"Не удалось зарегистрировать клавишу отмены. "
                f"Код Windows: {ctypes.get_last_error()}"
            )

        return True