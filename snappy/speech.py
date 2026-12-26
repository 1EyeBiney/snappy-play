"""Speech through the screen reader that is running: NVDA or JAWS.

NVDA is reached through its controller client DLL, which ships with Snappy
Play. JAWS is reached through the programming interface JAWS installs with
itself. With neither running, speech is silently skipped.
"""
import ctypes
import os
import time
from ctypes import wintypes as wt

from . import BIN

# How long to trust the last answer to "which screen reader is running?"
RECHECK_SECONDS = 2.0

_reader = None          # the speaker in use, or None
_checked_at = float("-inf")


class _Nvda:
    name = "NVDA"
    _dll = None
    _load_failed = False

    @classmethod
    def available(cls):
        if cls._dll is None and not cls._load_failed:
            try:
                dll = ctypes.WinDLL(os.path.join(BIN, "nvdaControllerClient.dll"))
                dll.nvdaController_speakText.argtypes = [ctypes.c_wchar_p]
                cls._dll = dll
            except OSError:
                cls._load_failed = True
        return cls._dll is not None and cls._dll.nvdaController_testIfRunning() == 0

    @classmethod
    def speak(cls, text, interrupt):
        if interrupt:
            cls._dll.nvdaController_cancelSpeech()
        return cls._dll.nvdaController_speakText(text) == 0


# ----- JAWS, through its COM automation object "FreedomSci.JawsApi" -----

class _GUID(ctypes.Structure):
    _fields_ = [("a", wt.DWORD), ("b", wt.WORD), ("c", wt.WORD), ("d", ctypes.c_ubyte * 8)]


class _VARIANT(ctypes.Structure):
    class _Value(ctypes.Union):
        _fields_ = [("bool", ctypes.c_short), ("bstr", ctypes.c_void_p), ("space", ctypes.c_void_p * 2)]
    _fields_ = [("vt", wt.WORD), ("r1", wt.WORD), ("r2", wt.WORD), ("r3", wt.WORD), ("value", _Value)]


class _DISPPARAMS(ctypes.Structure):
    _fields_ = [("rgvarg", ctypes.POINTER(_VARIANT)), ("rgdispidNamedArgs", ctypes.c_void_p),
                ("cArgs", wt.UINT), ("cNamedArgs", wt.UINT)]


_IID_IDISPATCH = _GUID(0x00020400, 0, 0, (ctypes.c_ubyte * 8)(0xC0, 0, 0, 0, 0, 0, 0, 0x46))
_IID_NULL = _GUID()
_VT_BSTR, _VT_BOOL = 8, 11
_DISPATCH_METHOD = 1
_CLSCTX_SERVER = 0x1 | 0x4 | 0x10  # in-process or local server
# Positions in the IDispatch function table.
_RELEASE, _GET_IDS_OF_NAMES, _INVOKE = 2, 5, 6


class _Jaws:
    name = "JAWS"
    _dispatch = None   # pointer to the JAWS automation object
    _say_string = None  # the number JAWS gives its SayString function
    _failed = False

    @classmethod
    def _method(cls, index, restype, *argtypes):
        vtable = ctypes.cast(cls._dispatch, ctypes.POINTER(ctypes.c_void_p)).contents.value
        address = ctypes.cast(vtable, ctypes.POINTER(ctypes.c_void_p))[index]
        return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(address)

    @classmethod
    def _connect(cls):
        ole32 = ctypes.WinDLL("ole32")
        ole32.CoInitializeEx(None, 2)  # apartment threaded; fine if already initialised
        clsid = _GUID()
        if ole32.CLSIDFromProgID(ctypes.c_wchar_p("FreedomSci.JawsApi"), ctypes.byref(clsid)) != 0:
            return False  # JAWS is not installed
        pointer = ctypes.c_void_p()
        if ole32.CoCreateInstance(ctypes.byref(clsid), None, _CLSCTX_SERVER,
                                  ctypes.byref(_IID_IDISPATCH), ctypes.byref(pointer)) != 0:
            return False
        cls._dispatch = pointer
        get_ids = cls._method(_GET_IDS_OF_NAMES, ctypes.c_long, ctypes.POINTER(_GUID),
                              ctypes.POINTER(ctypes.c_wchar_p), wt.UINT, wt.DWORD, ctypes.POINTER(ctypes.c_long))
        name = ctypes.c_wchar_p("SayString")
        dispid = ctypes.c_long()
        if get_ids(cls._dispatch, ctypes.byref(_IID_NULL), ctypes.byref(name), 1, 0, ctypes.byref(dispid)) != 0:
            cls._method(_RELEASE, wt.ULONG)(cls._dispatch)
            cls._dispatch = None
            return False
        cls._say_string = dispid.value
        return True

    @classmethod
    def available(cls):
        # JAWS's main window exists only while JAWS is running.
        if not ctypes.WinDLL("user32").FindWindowW("JFWUI2", None):
            return False
        if cls._dispatch is None and not cls._failed:
            try:
                cls._failed = not cls._connect()
            except OSError:
                cls._failed = True
        return cls._dispatch is not None

    @classmethod
    def speak(cls, text, interrupt):
        oleaut32 = ctypes.WinDLL("oleaut32")
        oleaut32.SysAllocString.restype = ctypes.c_void_p
        oleaut32.SysAllocString.argtypes = [ctypes.c_wchar_p]
        oleaut32.SysFreeString.argtypes = [ctypes.c_void_p]
        # SayString(text, interrupt): arguments are passed last one first.
        arguments = (_VARIANT * 2)()
        arguments[0].vt = _VT_BOOL
        arguments[0].value.bool = -1 if interrupt else 0
        arguments[1].vt = _VT_BSTR
        arguments[1].value.bstr = oleaut32.SysAllocString(text)
        parameters = _DISPPARAMS(arguments, None, 2, 0)
        result = _VARIANT()
        invoke = cls._method(_INVOKE, ctypes.c_long, ctypes.c_long, ctypes.POINTER(_GUID), wt.DWORD, wt.WORD,
                             ctypes.POINTER(_DISPPARAMS), ctypes.POINTER(_VARIANT), ctypes.c_void_p, ctypes.c_void_p)
        try:
            status = invoke(cls._dispatch, cls._say_string, ctypes.byref(_IID_NULL), 0, _DISPATCH_METHOD,
                            ctypes.byref(parameters), ctypes.byref(result), None, None)
        finally:
            oleaut32.SysFreeString(arguments[1].value.bstr)
        return status == 0 and result.value.bool != 0


def _find_reader():
    for candidate in (_Nvda, _Jaws):
        if candidate.available():
            return candidate
    return None


def current_reader():
    """The name of the screen reader speech is going to, or None."""
    global _reader, _checked_at
    now = time.monotonic()
    if now - _checked_at >= RECHECK_SECONDS:
        _reader = _find_reader()
        _checked_at = now
    return _reader.name if _reader else None


def speak(text, interrupt=True):
    """Speak text. By default it cuts off whatever is currently being said."""
    global _checked_at
    if current_reader() is None:
        return False
    try:
        if _reader.speak(text, interrupt):
            return True
    except OSError:
        pass
    _checked_at = float("-inf")  # it went away; look again on the next call
    return False
