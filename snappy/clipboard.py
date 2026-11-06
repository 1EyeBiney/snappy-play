"""Reading copied files from the Windows clipboard."""
import ctypes
import os
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

CF_UNICODETEXT = 13
CF_HDROP = 15

user32.OpenClipboard.argtypes = [wt.HWND]
user32.GetClipboardData.restype = wt.HANDLE
user32.GetClipboardData.argtypes = [wt.UINT]
shell32.DragQueryFileW.restype = wt.UINT
shell32.DragQueryFileW.argtypes = [wt.HANDLE, wt.UINT, wt.LPWSTR, wt.UINT]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalLock.argtypes = [wt.HANDLE]
kernel32.GlobalUnlock.argtypes = [wt.HANDLE]


def read_paths(hwnd):
    """Return the files or folders on the clipboard.

    Understands files copied in Explorer, and also copied text holding one
    path per line (as from Explorer's "Copy as path").
    """
    if not user32.OpenClipboard(hwnd):
        return []
    try:
        drop = user32.GetClipboardData(CF_HDROP)
        if drop:
            paths = []
            for i in range(shell32.DragQueryFileW(drop, 0xFFFFFFFF, None, 0)):
                length = shell32.DragQueryFileW(drop, i, None, 0)
                buffer = ctypes.create_unicode_buffer(length + 1)
                shell32.DragQueryFileW(drop, i, buffer, length + 1)
                paths.append(buffer.value)
            return paths

        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return []
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return []
        try:
            text = ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
        lines = [line.strip().strip('"') for line in text.splitlines()]
        return [line for line in lines if line and os.path.exists(line)]
    finally:
        user32.CloseClipboard()
