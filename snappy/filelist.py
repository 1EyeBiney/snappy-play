"""The file list: every file in the list, in a window of its own.

A standard Windows list box, so a screen reader reads each name and its place
("37 of 400") as the arrows move. Typing letters jumps to a name. Enter plays
the chosen file, Delete takes it out of the list, Alt+Up and Alt+Down move it.

It is only built when asked for, so it costs nothing until then.
"""
import ctypes
import os
import time
from ctypes import wintypes as wt

from . import APP_NAME
from .menus import WNDCLASSW, WNDPROC, gdi32, kernel32, user32

# Separate handles on user32, so SendMessage can be declared twice: once for
# numbers and once for text.
_numbers = ctypes.WinDLL("user32")
_numbers.SendMessageW.restype = ctypes.c_ssize_t
_numbers.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_text = ctypes.WinDLL("user32")
_text.SendMessageW.restype = ctypes.c_ssize_t
_text.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPCWSTR]
_numbers.GetKeyState.restype = ctypes.c_short
_numbers.GetKeyState.argtypes = [ctypes.c_int]

LIST_CLASS = "SnappyPlayFileList"
WS_OVERLAPPEDWINDOW, WS_VISIBLE, WS_CHILD, WS_VSCROLL = 0x00CF0000, 0x10000000, 0x40000000, 0x00200000
LBS_NOTIFY, LBS_NOINTEGRALHEIGHT = 0x1, 0x100
LB_ADDSTRING, LB_INSERTSTRING, LB_DELETESTRING = 0x180, 0x181, 0x182
LB_SETCURSEL, LB_GETCURSEL, LB_INITSTORAGE = 0x186, 0x188, 0x1A8
LBN_DBLCLK = 2
WM_DESTROY, WM_SIZE, WM_SETFOCUS, WM_SETREDRAW, WM_SETFONT = 0x2, 0x5, 0x7, 0xB, 0x30
WM_KEYDOWN, WM_CHAR, WM_SYSKEYDOWN, WM_COMMAND = 0x100, 0x102, 0x104, 0x111
VK_RETURN, VK_ESCAPE, VK_SPACE, VK_UP, VK_DOWN, VK_DELETE, VK_MENU = 0x0D, 0x1B, 0x20, 0x26, 0x28, 0x2E, 0x12
TYPING_PAUSE_SECONDS = 1.0  # letters typed closer together than this are one search
# Page Up, Page Down, End, Home, the arrows, Enter, Escape, Delete.
SEARCH_ENDING_KEYS = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, VK_RETURN, VK_ESCAPE, VK_DELETE}


def find_by_typing(names, typed, start):
    """Where typing takes the selection: the index of a matching name, or None.

    names are lower case. One letter, or the same letter repeated, steps
    through the names beginning with it, as in File Explorer. Anything else is
    the beginning of a name, and goes to the first name that begins that way,
    wherever the selection is now.
    """
    if not names or not typed:
        return None
    count = len(names)
    if len(set(typed)) == 1:
        order = [(start + offset) % count for offset in range(1, count + 1)]
        letter = typed[0]
        return next((i for i in order if names[i].startswith(letter)), None)
    return next((i for i in range(count) if names[i].startswith(typed)), None)


class ListWindow:
    """The window. It asks its owner to act: play(index, close), remove(index), move(index, by)."""

    _class_registered = False
    _current = None

    def __init__(self, owner, files, selected, scale, play, remove, move):
        self.play, self.remove, self.move = play, remove, move
        self.typed, self.typed_at = "", 0.0
        hinstance = kernel32.GetModuleHandleW(None)
        if not ListWindow._class_registered:
            wc = WNDCLASSW()
            wc.lpfnWndProc = WNDPROC(ListWindow._class_proc)
            ListWindow._keep = wc.lpfnWndProc
            wc.hInstance = hinstance
            wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32512))
            wc.lpszClassName = LIST_CLASS
            user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
            user32.RegisterClassW(ctypes.byref(wc))
            ListWindow._class_registered = True
        ListWindow._current = self
        self.list = None
        self.font = gdi32.CreateFontW(-int(round(17 * scale)), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        self.hwnd = user32.CreateWindowExW(
            0, LIST_CLASS, f"File list - {APP_NAME}", WS_OVERLAPPEDWINDOW,
            -0x80000000, -0x80000000, int(640 * scale), int(560 * scale), owner, None, hinstance, None)
        client = wt.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(client))
        self.list = user32.CreateWindowExW(
            0, "LISTBOX", None, WS_CHILD | WS_VISIBLE | WS_VSCROLL | LBS_NOTIFY | LBS_NOINTEGRALHEIGHT,
            0, 0, client.right, client.bottom, self.hwnd, None, hinstance, None)
        _numbers.SendMessageW(self.list, WM_SETFONT, self.font, 1)
        self.fill(files, selected)
        user32.ShowWindow(self.hwnd, 1)
        user32.SetFocus(self.list)

    # ----- contents -----

    def fill(self, files, selected):
        """Show these files, with this one selected."""
        self.names = [os.path.basename(path) for path in files]
        self.lower = [name.lower() for name in self.names]
        _numbers.SendMessageW(self.list, WM_SETREDRAW, 0, 0)
        _numbers.SendMessageW(self.list, 0x184, 0, 0)  # LB_RESETCONTENT
        _numbers.SendMessageW(self.list, LB_INITSTORAGE, len(self.names), sum(map(len, self.names)) * 2 + 2 * len(self.names))
        for name in self.names:
            _text.SendMessageW(self.list, LB_ADDSTRING, 0, name)
        _numbers.SendMessageW(self.list, WM_SETREDRAW, 1, 0)
        self.select(selected)

    @property
    def selected(self):
        return _numbers.SendMessageW(self.list, LB_GETCURSEL, 0, 0)

    def select(self, index):
        if self.names:
            _numbers.SendMessageW(self.list, LB_SETCURSEL, max(0, min(index, len(self.names) - 1)), 0)

    def removed(self, index):
        """The owner took this file out of the list."""
        del self.names[index], self.lower[index]
        _numbers.SendMessageW(self.list, LB_DELETESTRING, index, 0)
        self.select(index)

    def moved(self, index, to):
        """The owner moved this file to another place in the list."""
        name = self.names.pop(index)
        self.names.insert(to, name)
        self.lower.insert(to, self.lower.pop(index))
        _numbers.SendMessageW(self.list, LB_DELETESTRING, index, 0)
        _text.SendMessageW(self.list, LB_INSERTSTRING, to, name)
        self.select(to)

    # ----- keys -----

    def handle(self, msg):
        """Deal with a message on its way to the list box. True if it was dealt with here."""
        if not self.hwnd or msg.hWnd != self.list:
            return False
        key, index = msg.wParam, self.selected
        typing = bool(self.typed) and time.monotonic() - self.typed_at <= TYPING_PAUSE_SECONDS
        if (msg.message == WM_KEYDOWN and key == VK_SPACE and typing
                and find_by_typing(self.lower, self.typed + " ", max(index, 0)) is not None):
            self._type(" ")  # a name being typed goes on with a space: not the play key this time
            return True
        if msg.message == WM_SYSKEYDOWN or (msg.message == WM_KEYDOWN and key in SEARCH_ENDING_KEYS):
            self.typed = ""  # moving or acting ends a search; a letter's own key press must not
        if msg.message == WM_KEYDOWN:
            if key == VK_ESCAPE:
                self.close()
            elif key in (VK_RETURN, VK_SPACE) and index >= 0:
                self.play(index, close=key == VK_RETURN)  # Space plays and stays, to try one file after another
            elif key == VK_DELETE and index >= 0:
                self.remove(index)
            else:
                return False
            return True
        if msg.message == WM_SYSKEYDOWN and key in (VK_UP, VK_DOWN) and index >= 0:
            self.move(index, -1 if key == VK_UP else +1)
            return True
        if msg.message == WM_CHAR and key > 0x20:
            self._type(chr(key))
            return True
        return False

    def _type(self, letter):
        now = time.monotonic()
        if now - self.typed_at > TYPING_PAUSE_SECONDS:
            self.typed = ""
        self.typed_at = now
        typed = self.typed + letter.lower()
        found = find_by_typing(self.lower, typed, max(self.selected, 0))
        if found is None:
            return  # nothing begins like that: leave what was typed so far as it was
        self.typed = typed
        self.select(found)

    # ----- window plumbing -----

    @staticmethod
    def _class_proc(hwnd, msg, wparam, lparam):
        current = ListWindow._current
        if current is not None:
            return current._on_message(hwnd, msg, wparam, lparam)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_message(self, hwnd, msg, wparam, lparam):
        if msg == WM_SIZE and self.list:
            user32.MoveWindow(self.list, 0, 0, lparam & 0xFFFF, (lparam >> 16) & 0xFFFF, True)
            return 0
        if msg == WM_SETFOCUS and self.list:
            user32.SetFocus(self.list)
            return 0
        if msg == WM_COMMAND and (wparam >> 16) & 0xFFFF == LBN_DBLCLK and self.selected >= 0:
            self.play(self.selected, close=False)
            return 0
        if msg == WM_DESTROY:
            self.hwnd = self.list = None
            gdi32.DeleteObject(self.font)
            ListWindow._current = None
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    @property
    def open(self):
        return bool(self.hwnd)

    def close(self):
        if self.hwnd:
            user32.DestroyWindow(self.hwnd)

    def bring_forward(self):
        user32.SetForegroundWindow(self.hwnd)
        user32.SetFocus(self.list)
