"""Speech through NVDA's controller client. Silent if NVDA is not running."""
import ctypes
import os

from . import BIN

_nvda = None
_load_failed = False


def _client():
    global _nvda, _load_failed
    if _nvda is None and not _load_failed:
        try:
            dll = ctypes.WinDLL(os.path.join(BIN, "nvdaControllerClient.dll"))
            dll.nvdaController_speakText.argtypes = [ctypes.c_wchar_p]
            _nvda = dll
        except OSError:
            _load_failed = True
    return _nvda


def speak(text, interrupt=True):
    """Speak text. By default it cuts off whatever NVDA is currently saying."""
    nvda = _client()
    if nvda is None:
        return False
    if interrupt:
        nvda.nvdaController_cancelSpeech()
    return nvda.nvdaController_speakText(text) == 0
