"""Single instance: hand files from a second launch to the copy already running.

Kept light on purpose (ctypes only). When several files are opened from
Explorer, Windows starts one process per file, and each must hand off fast.
"""
import ctypes
import time
from ctypes import wintypes as wt

CLASS_NAME = "SnappyPlayWindow"
MUTEX_NAME = "SnappyPlaySingleInstance"
COPYDATA_OPEN = 0x534E4150  # marks our WM_COPYDATA messages
WM_COPYDATA = 0x004A
ERROR_ALREADY_EXISTS = 183
SMTO_ABORTIFHUNG = 0x0002

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class COPYDATASTRUCT(ctypes.Structure):
    _fields_ = [
        ("dwData", ctypes.c_size_t),
        ("cbData", wt.DWORD),
        ("lpData", ctypes.c_void_p),
    ]


kernel32.CreateMutexW.restype = wt.HANDLE
kernel32.CreateMutexW.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.AllowSetForegroundWindow.argtypes = [wt.DWORD]
user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t
user32.SendMessageTimeoutW.argtypes = [
    wt.HWND, wt.UINT, wt.WPARAM, ctypes.c_void_p, wt.UINT, wt.UINT,
    ctypes.POINTER(ctypes.c_size_t),
]

_mutex = None  # held for the life of the first instance


def is_first_instance():
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    return ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def send_to_running(paths, wait_seconds=5.0):
    """Give paths to the running copy and let it take the foreground.

    Returns True if the running copy accepted them.
    """
    deadline = time.monotonic() + wait_seconds
    hwnd = user32.FindWindowW(CLASS_NAME, None)
    while not hwnd and time.monotonic() < deadline:
        time.sleep(0.02)  # the first instance is still creating its window
        hwnd = user32.FindWindowW(CLASS_NAME, None)
    if not hwnd:
        return False

    # We were started by the user, so Windows lets us pass on the right to
    # take the foreground. This is what makes the focus grab reliable.
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    user32.AllowSetForegroundWindow(pid.value)

    data = "\n".join(paths).encode("utf-16-le")
    buffer = ctypes.create_string_buffer(data, len(data))
    cds = COPYDATASTRUCT(COPYDATA_OPEN, len(data), ctypes.cast(buffer, ctypes.c_void_p))
    result = ctypes.c_size_t()
    sent = user32.SendMessageTimeoutW(
        hwnd, WM_COPYDATA, 0, ctypes.byref(cds), SMTO_ABORTIFHUNG, 5000, ctypes.byref(result)
    )
    return bool(sent)


def read_copydata(lparam):
    """Decode a WM_COPYDATA message into a list of paths, or None if it is not ours."""
    cds = ctypes.cast(lparam, ctypes.POINTER(COPYDATASTRUCT)).contents
    if cds.dwData != COPYDATA_OPEN:
        return None
    if not cds.cbData:
        return []
    text = ctypes.string_at(cds.lpData, cds.cbData).decode("utf-16-le")
    return [p for p in text.split("\n") if p]
