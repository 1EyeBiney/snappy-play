"""The menu bar, the Open dialogs, the key list window (F1) and the About box.

All of it is made of standard Windows parts, which screen readers already
know how to read.
"""
import ctypes
import os
from ctypes import wintypes as wt

from . import APP_NAME, __version__
from .playlist import MEDIA_EXTENSIONS
from .words import clock_time, spoken_time

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
comdlg32 = ctypes.WinDLL("comdlg32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
ole32 = ctypes.WinDLL("ole32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

user32.CreateMenu.restype = wt.HMENU
user32.CreatePopupMenu.restype = wt.HMENU
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
user32.SetMenu.argtypes = [wt.HWND, wt.HMENU]
user32.CheckMenuRadioItem.argtypes = [wt.HMENU, wt.UINT, wt.UINT, wt.UINT, wt.UINT]
user32.MessageBoxW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.UINT]
user32.MoveWindow.argtypes = [wt.HWND] + [ctypes.c_int] * 4 + [wt.BOOL]
user32.SetFocus.restype = wt.HWND
user32.SetFocus.argtypes = [wt.HWND]

kernel32.GetModuleHandleW.restype = wt.HMODULE
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
]
user32.LoadCursorW.restype = wt.HANDLE
user32.LoadCursorW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.SendMessageW.restype = LRESULT
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
gdi32.CreateFontW.restype = wt.HANDLE
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]
gdi32.DeleteObject.argtypes = [wt.HANDLE]

MF_STRING, MF_POPUP, MF_SEPARATOR = 0x0, 0x10, 0x800
FIRST_ID = 100


# ----- the menu bar -----

def menu_spec(config):
    """The menus as data: [(menu title, [(label, shortcut text, action name) or None for a line])]."""
    def jump(seconds):
        return spoken_time(seconds)
    j = config.jumps
    return [
        ("&File", [
            ("&Open files...", "Ctrl+O", "open_files"),
            ("Open &folder...", "Ctrl+Shift+O", "open_folder"),
            None,
            ("&Paste files", "Ctrl+V", "paste_replace"),
            ("&Add pasted files to the list", "Ctrl+Shift+V", "paste_add"),
            None,
            ("E&xit", "Escape", "quit"),
        ]),
        ("&Playback", [
            ("&Play or pause", "Space", "toggle_pause"),
            ("P&revious file", "Page Up", "previous_file"),
            ("&Next file", "Page Down", "next_file"),
            None,
            (f"Back {jump(j[''])}", "Left", "back_plain"),
            (f"Forward {jump(j[''])}", "Right", "forward_plain"),
            (f"Back {jump(j['shift'])}", "Shift+Left", "back_shift"),
            (f"Forward {jump(j['shift'])}", "Shift+Right", "forward_shift"),
            (f"Back {jump(j['ctrl'])}", "Ctrl+Left", "back_ctrl"),
            (f"Forward {jump(j['ctrl'])}", "Ctrl+Right", "forward_ctrl"),
            (f"Back {jump(j['alt'])}", "Alt+Left", "back_alt"),
            (f"Forward {jump(j['alt'])}", "Alt+Right", "forward_alt"),
            ("Back by the adjustable jump", "Ctrl+Shift+Left", "back_adjustable"),
            ("Forward by the adjustable jump", "Ctrl+Shift+Right", "forward_adjustable"),
            ("Longer adjustable jump", "Ctrl+Shift+Up", "adjustable_longer"),
            ("Shorter adjustable jump", "Ctrl+Shift+Down", "adjustable_shorter"),
            None,
            ("Volume &up", "Up", "volume_up"),
            ("Volume &down", "Down", "volume_down"),
            ("&Faster", "Alt+Up", "faster"),
            ("&Slower", "Alt+Down", "slower"),
            ("Nor&mal speed", "Backspace", "reset_speed"),
            None,
            ("Set &loop start", "[", "set_loop_start"),
            ("Set loop &end and start looping", "]", "set_loop_end"),
            ("Loop &off", "\\", "clear_loop"),
        ]),
        ("&Go to", [
            ("&Start of file", "Home", "go_start"),
            None,
            ("&Next chapter", "Ctrl+Page Down", "next_chapter"),
            ("&Previous chapter", "Ctrl+Page Up", "previous_chapter"),
            None,
            ("&Add bookmark here", "K", "add_bookmark"),
            ("Ne&xt bookmark", "Period", "next_bookmark"),
            ("Pre&vious bookmark", "Comma", "previous_bookmark"),
            ("&Delete nearest bookmark", "Shift+K", "delete_bookmark"),
        ]),
        ("&Speak", [
            ("&Elapsed time", "T", "say_elapsed"),
            ("Time &remaining", "R", "say_remaining"),
            ("&Length", "D", "say_duration"),
            ("&File name", "F", "say_file"),
            ("Current &chapter", "C", "say_chapter"),
            ("&Number of chapters", "Shift+C", "say_chapter_count"),
        ]),
        ("&View", [
            ("&Dark theme", "", "theme_dark"),
            ("&Light theme", "", "theme_light"),
            ("&High contrast theme", "", "theme_contrast"),
            ("Follow &Windows", "", "theme_windows"),
            ("&Next theme", "Ctrl+T", "next_theme"),
            None,
            ("N&ormal text", "", "text_0"),
            ("L&arge text", "", "text_1"),
            ("&Extra large text", "", "text_2"),
            ("&Bigger text", "Ctrl+Plus", "text_bigger"),
            ("&Smaller text", "Ctrl+Minus", "text_smaller"),
        ]),
        ("&Help", [
            ("&Key list", "F1", "help"),
            ("&Main keys, spoken", "?", "say_keys"),
            ("Key list on the &web", "", "web_help"),
            ("&About Snappy Play", "", "about"),
        ]),
    ]


class MenuBar:
    """Builds the menu bar on a window and remembers which action each item runs."""

    def __init__(self, hwnd, config):
        self.actions = {}   # menu item id -> action name
        self.ids = {}       # action name -> menu item id
        self.bar = user32.CreateMenu()
        next_id = FIRST_ID
        for title, items in menu_spec(config):
            popup = user32.CreatePopupMenu()
            for item in items:
                if item is None:
                    user32.AppendMenuW(popup, MF_SEPARATOR, 0, None)
                    continue
                label, shortcut, action = item
                user32.AppendMenuW(popup, MF_STRING, next_id, f"{label}\t{shortcut}" if shortcut else label)
                self.actions[next_id] = action
                self.ids[action] = next_id
                next_id += 1
            user32.AppendMenuW(self.bar, MF_POPUP, popup, title)
        user32.SetMenu(hwnd, self.bar)

    def mark(self, theme, text_size):
        """Put the dots beside the theme and text size in use."""
        i = self.ids
        user32.CheckMenuRadioItem(self.bar, i["theme_dark"], i["theme_windows"], i["theme_" + theme], 0)
        user32.CheckMenuRadioItem(self.bar, i["text_0"], i["text_2"], i[f"text_{text_size}"], 0)


# ----- Open files, Open folder -----

class OPENFILENAMEW(ctypes.Structure):
    _fields_ = [
        ("lStructSize", wt.DWORD), ("hwndOwner", wt.HWND), ("hInstance", wt.HINSTANCE),
        ("lpstrFilter", wt.LPCWSTR), ("lpstrCustomFilter", wt.LPWSTR), ("nMaxCustFilter", wt.DWORD),
        ("nFilterIndex", wt.DWORD), ("lpstrFile", ctypes.c_void_p), ("nMaxFile", wt.DWORD),
        ("lpstrFileTitle", wt.LPWSTR), ("nMaxFileTitle", wt.DWORD), ("lpstrInitialDir", wt.LPCWSTR),
        ("lpstrTitle", wt.LPCWSTR), ("Flags", wt.DWORD), ("nFileOffset", wt.WORD),
        ("nFileExtension", wt.WORD), ("lpstrDefExt", wt.LPCWSTR), ("lCustData", wt.LPARAM),
        ("lpfnHook", ctypes.c_void_p), ("lpTemplateName", wt.LPCWSTR), ("pvReserved", ctypes.c_void_p),
        ("dwReserved", wt.DWORD), ("FlagsEx", wt.DWORD),
    ]


class BROWSEINFOW(ctypes.Structure):
    _fields_ = [
        ("hwndOwner", wt.HWND), ("pidlRoot", ctypes.c_void_p), ("pszDisplayName", wt.LPWSTR),
        ("lpszTitle", wt.LPCWSTR), ("ulFlags", wt.UINT), ("lpfn", ctypes.c_void_p),
        ("lParam", wt.LPARAM), ("iImage", ctypes.c_int),
    ]


comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(BROWSEINFOW)]
shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wt.LPWSTR]
shell32.ShellExecuteW.restype = wt.HINSTANCE
shell32.ShellExecuteW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, ctypes.c_int]
ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
ole32.CoInitialize.argtypes = [ctypes.c_void_p]

OFN_HIDEREADONLY, OFN_ALLOWMULTISELECT, OFN_FILEMUSTEXIST, OFN_EXPLORER = 0x4, 0x200, 0x1000, 0x80000
BIF_RETURNONLYFSDIRS, BIF_NEWDIALOGSTYLE, BIF_NONEWFOLDERBUTTON = 0x1, 0x40, 0x200


def split_open_result(text):
    """Turn what the Open dialog hands back into full paths.

    One file comes back as its full path. Several come back as the folder,
    then each file name, separated by null characters.
    """
    parts = [p for p in text.split("\0") if p]
    if len(parts) <= 1:
        return parts
    return [os.path.join(parts[0], name) for name in parts[1:]]


def ask_for_files(owner):
    """Show the standard Open dialog. Returns the chosen paths, or []."""
    size = 65536
    buffer = ctypes.create_unicode_buffer(size)
    patterns = ";".join("*" + e for e in sorted(MEDIA_EXTENSIONS))
    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(ofn)
    ofn.hwndOwner = owner
    ofn.lpstrFilter = f"Audio and video files\0{patterns}\0All files\0*.*\0\0"
    ofn.lpstrFile = ctypes.addressof(buffer)
    ofn.nMaxFile = size
    ofn.lpstrTitle = "Open files"
    ofn.Flags = OFN_EXPLORER | OFN_ALLOWMULTISELECT | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY
    if not comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
        return []
    raw = ctypes.wstring_at(ctypes.addressof(buffer), size)
    return split_open_result(raw.split("\0\0", 1)[0])


def ask_for_folder(owner):
    """Show the standard folder chooser. Returns the folder, or None."""
    ole32.CoInitialize(None)
    name = ctypes.create_unicode_buffer(260)
    info = BROWSEINFOW()
    info.hwndOwner = owner
    info.pszDisplayName = ctypes.cast(name, wt.LPWSTR)
    info.lpszTitle = "Choose a folder to play"
    info.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE | BIF_NONEWFOLDERBUTTON
    pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
    if not pidl:
        return None
    try:
        path = ctypes.create_unicode_buffer(32768)
        return path.value if shell32.SHGetPathFromIDListW(pidl, path) else None
    finally:
        ole32.CoTaskMemFree(pidl)


# ----- About and the key list -----

KEYS_URL = "https://github.com/1EyeBiney/snappy-play#keys"

SPOKEN_KEYS = ("Space, play or pause. Left and Right, jump. Page Up and Page Down, previous and next file. "
               "T, elapsed time. R, time remaining. Escape, quit. "
               "Press F1 for the full key list, or Alt for the menus.")


def open_keys_on_the_web(owner):
    shell32.ShellExecuteW(owner, "open", KEYS_URL, None, None, 1)


def show_about(owner):
    user32.MessageBoxW(owner, (
        f"{APP_NAME} {__version__}\n\n"
        "A light, fast audio previewer, built to be used entirely from the keyboard with a screen reader.\n\n"
        "Copyright (C) 2026 Brian Clark.\n"
        "Free software under the GNU General Public License, version 3 or later. It comes with no warranty.\n\n"
        "https://github.com/1EyeBiney/snappy-play"), f"About {APP_NAME}", 0x40)


def help_text(config):
    j = config.jumps
    steps = ", ".join(clock_time(s) for s in config.adjustable_steps)
    hotkeys = config.hotkey_text
    lines = [
        f"{APP_NAME} keys",
        "Press Escape to close this list.",
        "",
        "PLAYBACK",
        "Space: play or pause. At the end of a file, play it again.",
        "Page Up, Page Down: previous, next file.",
        "Up, Down: volume.",
        "Alt+Up, Alt+Down: faster, slower. The pitch does not change.",
        "Backspace: normal speed.",
        "Escape: quit.",
        "",
        "MOVING THROUGH A FILE",
        f"Left, Right: {spoken_time(j[''])}.",
        f"Shift+Left, Shift+Right: {spoken_time(j['shift'])}.",
        f"Ctrl+Left, Ctrl+Right: {spoken_time(j['ctrl'])}.",
        f"Alt+Left, Alt+Right: {spoken_time(j['alt'])}.",
        "Ctrl+Shift+Left, Ctrl+Shift+Right: the adjustable jump.",
        f"Ctrl+Shift+Up, Ctrl+Shift+Down: make the adjustable jump longer, shorter. Steps: {steps}.",
        "Home: start of the file.",
        "1 to 9: 10 to 90 percent of the way through.",
        "",
        "SPOKEN INFORMATION",
        "T: elapsed time.",
        "R: time remaining.",
        "D: length of the file.",
        "F: file name and place in the list.",
        "C: current chapter.",
        "Shift+C: number of chapters.",
        "",
        "FILES",
        "Ctrl+O: open files.",
        "Ctrl+Shift+O: open a folder.",
        "Ctrl+V: play the files or folders copied in Explorer.",
        "Ctrl+Shift+V: add the copied files to the end of the list.",
        "",
        "CHAPTERS",
        "Ctrl+Page Down: next chapter.",
        "Ctrl+Page Up: start of this chapter, or the one before.",
        "",
        "LOOP",
        "Left bracket: set the loop start.",
        "Right bracket: set the loop end and start looping.",
        "Backslash: loop off.",
        "",
        "BOOKMARKS",
        "K: add a bookmark here.",
        "Period, Comma: next, previous bookmark.",
        "Shift+K: delete the nearest bookmark.",
        "",
        "THE WINDOW",
        "Ctrl+T: next colour theme.",
        "Ctrl+Plus, Ctrl+Minus: bigger, smaller text.",
        "Alt: the menus, which list every command.",
        "F1: this list.",
        "Question mark: a short spoken reminder of the main keys.",
        "",
        "WHILE ANOTHER PROGRAM HAS FOCUS",
    ]
    names = {"play_pause": "play or pause", "jump_back": f"back {spoken_time(j[''])}",
             "jump_forward": f"forward {spoken_time(j[''])}", "previous_file": "previous file",
             "next_file": "next file"}
    lines += [f"{combo}: {names[action]}." for action, combo in hotkeys.items() if combo] or ["None are set."]
    if config.media_keys:
        lines.append("The keyboard's media keys: play or pause, next, previous.")
    lines += [
        "",
        "MOUSE",
        "Click or drag on the progress bar to move through the file.",
        "Click the three buttons for previous file, play or pause, next file.",
        "Turn the wheel to change the volume.",
        "Drag files or folders onto the window to play them.",
    ]
    return "\r\n".join(lines)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HANDLE),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HANDLE), ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR)]


WS_OVERLAPPEDWINDOW, WS_VISIBLE, WS_CHILD, WS_VSCROLL = 0x00CF0000, 0x10000000, 0x40000000, 0x00200000
ES_MULTILINE, ES_AUTOVSCROLL, ES_READONLY = 0x4, 0x40, 0x800
WM_DESTROY, WM_SIZE, WM_SETFOCUS, WM_SETFONT, WM_KEYDOWN = 0x2, 0x5, 0x7, 0x30, 0x100
VK_ESCAPE, VK_F1 = 0x1B, 0x70
HELP_CLASS = "SnappyPlayHelp"


class HelpWindow:
    """The key list: a read-only text box a screen reader can read line by line."""

    _class_registered = False

    def __init__(self, owner, text, scale):
        self._proc = WNDPROC(self._on_message)
        hinstance = kernel32.GetModuleHandleW(None)
        if not HelpWindow._class_registered:
            wc = WNDCLASSW()
            wc.lpfnWndProc = WNDPROC(HelpWindow._class_proc)
            HelpWindow._keep = wc.lpfnWndProc
            wc.hInstance = hinstance
            wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32512))
            wc.lpszClassName = HELP_CLASS
            user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
            user32.RegisterClassW(ctypes.byref(wc))
            HelpWindow._class_registered = True
        HelpWindow._current = self
        self.edit = None
        self.font = gdi32.CreateFontW(-int(round(17 * scale)), 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Segoe UI")
        self.hwnd = user32.CreateWindowExW(
            0, HELP_CLASS, f"{APP_NAME} keys", WS_OVERLAPPEDWINDOW,
            -0x80000000, -0x80000000, int(640 * scale), int(560 * scale), owner, None, hinstance, None)
        client = wt.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(client))
        self.edit = user32.CreateWindowExW(
            0, "EDIT", text, WS_CHILD | WS_VISIBLE | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY,
            0, 0, client.right, client.bottom, self.hwnd, None, hinstance, None)
        user32.SendMessageW(self.edit, WM_SETFONT, self.font, 1)
        user32.ShowWindow(self.hwnd, 1)
        user32.SetFocus(self.edit)

    @staticmethod
    def _class_proc(hwnd, msg, wparam, lparam):
        current = getattr(HelpWindow, "_current", None)
        if current is not None:
            return current._on_message(hwnd, msg, wparam, lparam)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_message(self, hwnd, msg, wparam, lparam):
        if msg == WM_SIZE and self.edit:
            user32.MoveWindow(self.edit, 0, 0, lparam & 0xFFFF, (lparam >> 16) & 0xFFFF, True)
            return 0
        if msg == WM_SETFOCUS and self.edit:
            user32.SetFocus(self.edit)
            return 0
        if msg == WM_DESTROY:
            self.hwnd = self.edit = None
            gdi32.DeleteObject(self.font)
            HelpWindow._current = None
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    @property
    def open(self):
        return bool(self.hwnd)

    def wants(self, msg):
        """True if this key press closes the list instead of going to the text box."""
        return bool(self.hwnd and msg.hWnd == self.edit and msg.message == WM_KEYDOWN
                    and msg.wParam in (VK_ESCAPE, VK_F1))

    def close(self):
        if self.hwnd:
            user32.DestroyWindow(self.hwnd)

    def bring_forward(self):
        user32.SetForegroundWindow(self.hwnd)
        user32.SetFocus(self.edit)
