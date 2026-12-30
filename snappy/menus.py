"""The menu bar, the Open dialogs, the key list window (F1) and the About box.

All of it is made of standard Windows parts, which screen readers already
know how to read.
"""
import ctypes
import os
import uuid
from ctypes import wintypes as wt

from . import APP_NAME, __version__
from .playlist import MEDIA_EXTENSIONS, PLAYLIST_EXTENSIONS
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
user32.CheckMenuItem.argtypes = [wt.HMENU, wt.UINT, wt.UINT]
user32.GetMenuState.argtypes = [wt.HMENU, wt.UINT, wt.UINT]
MF_CHECKED = 0x8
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

MF_STRING, MF_GRAYED, MF_POPUP, MF_BYPOSITION, MF_SEPARATOR = 0x0, 0x1, 0x10, 0x400, 0x800
FIRST_ID = 100
RECENT_FIRST_ID = 9000  # the items of the Recent folders menu; the one before says there are none
user32.DeleteMenu.argtypes = [wt.HMENU, wt.UINT, wt.UINT]
user32.GetMenuItemCount.argtypes = [wt.HMENU]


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
            ("&Reopen the last folder", "Ctrl+R", "reopen_folder"),
            ("&Save the list as a playlist...", "Ctrl+S", "save_playlist"),
            None,
            ("File &list...", "L", "show_list"),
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
            ("S&huffle", "S", "toggle_shuffle"),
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
            ("&First file", "Ctrl+Home", "first_file"),
            ("&Last file", "Ctrl+End", "last_file"),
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
        ("&Options", [
            ("Speak &jump lengths", "", "opt_announce_jumps"),
            ("Speak the file &name when the file changes", "", "opt_announce_file_names"),
            ("Speak the &place in the list with the name", "", "opt_announce_place"),
            ("Speak when the next file starts by &itself", "", "opt_announce_auto_advance"),
            None,
            ("&Remember the place in folders", "", "opt_remember_place_in_folders"),
            ("&Sort folders by file name, ignoring subfolders", "", "opt_sort_by_file_name"),
            ("Put back the &last list when started without a file", "", "opt_restore_last_list"),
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
        self.titles = {}    # a menu's handle -> its name
        self.labels = {}    # menu item id -> how to say it: "Open files, Ctrl+O"
        self.ids = {}       # action name -> menu item id
        self.recent = {}    # menu item id -> one of the recent folders
        self.bar = user32.CreateMenu()
        next_id = FIRST_ID
        for title, items in menu_spec(config):
            popup = user32.CreatePopupMenu()
            self.titles[popup] = title.replace("&", "")
            for item in items:
                if item is None:
                    user32.AppendMenuW(popup, MF_SEPARATOR, 0, None)
                    continue
                label, shortcut, action = item
                user32.AppendMenuW(popup, MF_STRING, next_id, f"{label}\t{shortcut}" if shortcut else label)
                self.actions[next_id] = action
                said = label.replace("&", "").rstrip(".")
                self.labels[next_id] = f"{said}, {shortcut}" if shortcut else said
                self.ids[action] = next_id
                next_id += 1
                if action == "reopen_folder":
                    self.recent_popup = user32.CreatePopupMenu()
                    self.titles[self.recent_popup] = "Recent folders"
                    user32.AppendMenuW(popup, MF_POPUP, self.recent_popup, "Recen&t folders")
            user32.AppendMenuW(self.bar, MF_POPUP, popup, title)
        user32.SetMenu(hwnd, self.bar)

    def mark(self, theme, text_size):
        """Put the dots beside the theme and text size in use."""
        i = self.ids
        user32.CheckMenuRadioItem(self.bar, i["theme_dark"], i["theme_windows"], i["theme_" + theme], 0)
        user32.CheckMenuRadioItem(self.bar, i["text_0"], i["text_2"], i[f"text_{text_size}"], 0)

    def set_recent(self, folders):
        """Fill the Recent folders menu, newest first."""
        for item in self.recent:
            self.labels.pop(item, None)
        self.labels.pop(RECENT_FIRST_ID - 1, None)
        self.recent = {}
        while user32.GetMenuItemCount(self.recent_popup) > 0:
            user32.DeleteMenu(self.recent_popup, 0, MF_BYPOSITION)
        for number, folder in enumerate(folders):
            name = os.path.basename(folder.rstrip("\\/")) or folder
            item = RECENT_FIRST_ID + number
            # The name first, then where it is: the part worth hearing comes first.
            label = f"&{(number + 1) % 10} {name.replace('&', '&&')}"
            user32.AppendMenuW(self.recent_popup, MF_STRING, item, f"{label}\t{folder.replace('&', '&&')}")
            self.recent[item] = folder
            self.labels[item] = f"{name}, {folder}"
        if not folders:
            user32.AppendMenuW(self.recent_popup, MF_STRING | MF_GRAYED, RECENT_FIRST_ID - 1, "None yet")
            self.labels[RECENT_FIRST_ID - 1] = "None yet"

    def is_checked(self, item_id):
        return bool(user32.GetMenuState(self.bar, item_id, 0) & MF_CHECKED)

    def check(self, action, on):
        """Put or remove the tick beside an on/off item."""
        user32.CheckMenuItem(self.bar, self.ids[action], MF_CHECKED if on else 0)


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


class _GUID(ctypes.Structure):
    _fields_ = [("value", ctypes.c_ubyte * 16)]

    def __init__(self, text):
        super().__init__((ctypes.c_ubyte * 16)(*uuid.UUID(text).bytes_le))


comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
comdlg32.GetSaveFileNameW.argtypes = [ctypes.POINTER(OPENFILENAMEW)]
OFN_OVERWRITEPROMPT, OFN_PATHMUSTEXIST = 0x2, 0x800
shell32.ShellExecuteW.restype = wt.HINSTANCE
shell32.ShellExecuteW.argtypes = [wt.HWND, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, ctypes.c_int]
ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
ole32.CoInitialize.argtypes = [ctypes.c_void_p]
ole32.CoCreateInstance.restype = ctypes.HRESULT
ole32.CoCreateInstance.argtypes = [ctypes.POINTER(_GUID), ctypes.c_void_p, wt.DWORD,
                                   ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]


def _com_method(index, name, *argtypes, restype=ctypes.HRESULT):
    """A Windows COM method, by its position in the object's function table.

    Call it with the object first. A failure raises OSError.
    """
    return ctypes.WINFUNCTYPE(restype, *argtypes)(index, name)


_CLSID_FILE_OPEN_DIALOG = _GUID("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")
_IID_FILE_OPEN_DIALOG = _GUID("D57C7288-D4AD-4768-BE02-9D969532D960")
_CLSCTX_INPROC_SERVER = 0x1
_release = _com_method(2, "Release", restype=wt.ULONG)
_dialog_show = _com_method(3, "Show", wt.HWND)
_dialog_set_options = _com_method(9, "SetOptions", wt.DWORD)
_dialog_get_options = _com_method(10, "GetOptions", ctypes.POINTER(wt.DWORD))
_dialog_set_title = _com_method(17, "SetTitle", wt.LPCWSTR)
_dialog_set_ok_label = _com_method(18, "SetOkButtonLabel", wt.LPCWSTR)
_dialog_get_result = _com_method(20, "GetResult", ctypes.POINTER(ctypes.c_void_p))
_item_get_name = _com_method(5, "GetDisplayName", wt.DWORD, ctypes.POINTER(ctypes.c_void_p))

FOS_PICKFOLDERS, FOS_FORCEFILESYSTEM, FOS_PATHMUSTEXIST = 0x20, 0x40, 0x800
SIGDN_FILESYSPATH = 0x80058000
ERROR_CANCELLED = -2147023673  # 0x800704C7, as a signed number

OFN_HIDEREADONLY, OFN_ALLOWMULTISELECT, OFN_FILEMUSTEXIST, OFN_EXPLORER = 0x4, 0x200, 0x1000, 0x80000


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
    patterns = ";".join("*" + e for e in sorted(MEDIA_EXTENSIONS | PLAYLIST_EXTENSIONS))
    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(ofn)
    ofn.hwndOwner = owner
    ofn.lpstrFilter = f"Audio, video and playlist files\0{patterns}\0All files\0*.*\0\0"
    ofn.lpstrFile = ctypes.addressof(buffer)
    ofn.nMaxFile = size
    ofn.lpstrTitle = "Open files"
    ofn.Flags = OFN_EXPLORER | OFN_ALLOWMULTISELECT | OFN_FILEMUSTEXIST | OFN_HIDEREADONLY
    if not comdlg32.GetOpenFileNameW(ctypes.byref(ofn)):
        return []
    raw = ctypes.wstring_at(ctypes.addressof(buffer), size)
    return split_open_result(raw.split("\0\0", 1)[0])


def ask_to_save_playlist(owner, suggested):
    """Show the standard Save dialog for a playlist. Returns the path, or None."""
    size = 2048
    buffer = ctypes.create_unicode_buffer(suggested, size)
    ofn = OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(ofn)
    ofn.hwndOwner = owner
    ofn.lpstrFilter = "Playlist\0*.m3u8;*.m3u\0\0"
    ofn.lpstrFile = ctypes.addressof(buffer)
    ofn.nMaxFile = size
    ofn.lpstrTitle = "Save the list as a playlist"
    ofn.lpstrDefExt = "m3u8"
    ofn.Flags = OFN_EXPLORER | OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY
    if not comdlg32.GetSaveFileNameW(ctypes.byref(ofn)):
        return None
    return buffer.value


def ask_for_folder(owner):
    """Show the Open dialog set to choose a folder. Returns the folder, or None.

    Its Folder box takes a typed or pasted path.
    """
    ole32.CoInitialize(None)
    dialog, item, name = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    ole32.CoCreateInstance(ctypes.byref(_CLSID_FILE_OPEN_DIALOG), None, _CLSCTX_INPROC_SERVER,
                           ctypes.byref(_IID_FILE_OPEN_DIALOG), ctypes.byref(dialog))
    try:
        options = wt.DWORD()
        _dialog_get_options(dialog, ctypes.byref(options))
        _dialog_set_options(dialog, options.value | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST)
        _dialog_set_title(dialog, "Choose a folder to play")
        _dialog_set_ok_label(dialog, "&Play")
        try:
            _dialog_show(dialog, owner)
        except OSError as error:
            if error.winerror == ERROR_CANCELLED:
                return None
            raise
        _dialog_get_result(dialog, ctypes.byref(item))
        _item_get_name(item, SIGDN_FILESYSPATH, ctypes.byref(name))
        return ctypes.wstring_at(name.value)
    finally:
        ole32.CoTaskMemFree(name)
        if item:
            _release(item)
        _release(dialog)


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
        "Escape: quit. While a large folder is being searched, Escape cancels the search instead.",
        "",
        "MOVING THROUGH A FILE",
        f"Left, Right: {spoken_time(j[''])}.",
        f"Shift+Left, Shift+Right: {spoken_time(j['shift'])}.",
        f"Ctrl+Left, Ctrl+Right: {spoken_time(j['ctrl'])}.",
        f"Alt+Left, Alt+Right: {spoken_time(j['alt'])}.",
        "Ctrl+Shift+Left, Ctrl+Shift+Right: the adjustable jump.",
        f"Ctrl+Shift+Up, Ctrl+Shift+Down: make the adjustable jump longer, shorter. Steps: {steps}.",
        "Home: start of the file.",
        "Ctrl+Home, Ctrl+End: first, last file in the list.",
        "",
        "FILE LIST",
        "L: open the list of files. In the list:",
        "Up, Down, Home, End, Page Up, Page Down: move through the names.",
        "Type the start of a name to go to it. One letter again steps to the next name with that letter.",
        "Enter: play the selected file and close the list.",
        "Space: play the selected file and stay in the list.",
        "Delete: take the file out of the list. The file itself is not deleted.",
        "Alt+Up, Alt+Down: move the file up or down the list.",
        "Escape: close the list.",
        "",
        "OPTIONS",
        "Alt+O opens the Options menu. Each item is on or off, and is saved.",
        "Space switches an item and leaves the menu open; Enter switches it and closes the menu.",
        "The items:",
        "what is spoken when the file changes, whether anything is spoken when",
        "the next file starts by itself, remembering the place in folders,",
        "and sorting folders by file name.",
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
        "Ctrl+Shift+O: open a folder. Browse to it, or paste its path.",
        "Ctrl+R: reopen the last folder. The File menu lists the last ten under Recent folders.",
        "Ctrl+S: save the list as a playlist file. Ctrl+O opens playlist files too (m3u, m3u8).",
        "Started without a file, Snappy Play puts back the list from last time, paused. Space plays.",
        "Ctrl+V: play the files or folders copied in Explorer.",
        "Ctrl+Shift+V: add the copied files to the end of the list.",
        "S: shuffle on or off. On plays the list in random order; off returns to name order.",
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
