"""The native window: owns focus, the title and every key press."""
import ctypes
import logging
import os
import threading
import time
from ctypes import wintypes as wt

from . import APP_NAME, ROOT, clipboard, config, display, handoff, marks, menus, playlist, speech, words
from .handoff import CLASS_NAME, WM_COPYDATA
from .jumps import AdjustableJump
from .player import Player
from .store import Store, data_folder

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HANDLE),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HANDLE),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
    ]


kernel32.GetModuleHandleW.restype = wt.HMODULE
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.RegisterClassW.restype = wt.ATOM
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
]
user32.LoadCursorW.restype = wt.HANDLE
user32.LoadCursorW.argtypes = [wt.HINSTANCE, ctypes.c_void_p]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.IsIconic.argtypes = [wt.HWND]
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetWindowTextW.argtypes = [wt.HWND, wt.LPCWSTR]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.GetKeyState.restype = ctypes.c_short
user32.GetKeyState.argtypes = [ctypes.c_int]
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.SetTimer.restype = ctypes.c_size_t
user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, ctypes.c_void_p]
user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
user32.InvalidateRect.argtypes = [wt.HWND, ctypes.c_void_p, wt.BOOL]
user32.GetDpiForWindow.restype = wt.UINT
user32.GetDpiForWindow.argtypes = [wt.HWND]
user32.AdjustWindowRectExForDpi.argtypes = [ctypes.POINTER(wt.RECT), wt.DWORD, wt.BOOL, wt.DWORD, wt.UINT]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.SendMessageW.restype = LRESULT
user32.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
shell32.ExtractIconW.restype = wt.HANDLE
shell32.ExtractIconW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT]
shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wt.LPCWSTR]
shell32.DragAcceptFiles.argtypes = [wt.HWND, wt.BOOL]
shell32.DragQueryFileW.restype = wt.UINT
shell32.DragQueryFileW.argtypes = [wt.HANDLE, wt.UINT, wt.LPWSTR, wt.UINT]
shell32.DragFinish.argtypes = [wt.HANDLE]
user32.SetCapture.restype = wt.HWND
user32.SetCapture.argtypes = [wt.HWND]
user32.GetCapture.restype = wt.HWND
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]

WM_DESTROY = 0x0002
WM_SIZE, WM_PAINT, WM_ERASEBKGND = 0x0005, 0x000F, 0x0014
WM_SYSCOLORCHANGE, WM_SETTINGCHANGE, WM_SETICON = 0x0015, 0x001A, 0x0080
WM_TIMER, WM_DPICHANGED = 0x0113, 0x02E0
WM_COMMAND, WM_SYSCOMMAND, SC_KEYMENU = 0x0111, 0x0112, 0xF100
WM_MENUSELECT, WM_MENUCHAR, WM_INITMENUPOPUP = 0x011F, 0x0120, 0x0117
MF_POPUP, MNC_SELECT = 0x10, 3
user32.GetMenuItemCount.argtypes = [wt.HMENU]
user32.GetMenuItemID.argtypes = [wt.HMENU, ctypes.c_int]
VK_F1 = 0x70
VK_SLASH = 0xBF  # the slash and question mark key
CS_VREDRAW, CS_HREDRAW = 0x1, 0x2
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK = 0x0200, 0x0201, 0x0202, 0x0203
WM_MOUSEWHEEL, WM_CAPTURECHANGED, WM_DROPFILES = 0x020A, 0x0215, 0x0233
SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x2, 0x4, 0x10
REFRESH_TIMER, REFRESH_MILLISECONDS = 1, 250
VK_ADD, VK_SUBTRACT, VK_PLUS, VK_MINUS = 0x6B, 0x6D, 0xBB, 0xBD
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
WS_OVERLAPPEDWINDOW = 0x00CF0000
CW_USEDEFAULT = -0x80000000
SW_SHOWNORMAL = 1
SW_RESTORE = 9
IDC_ARROW = 32512
COLOR_WINDOW = 5

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
VK_BACK, VK_ESCAPE, VK_SPACE = 0x08, 0x1B, 0x20
VK_PRIOR, VK_NEXT = 0x21, 0x22  # Page Up, Page Down
VK_HOME, VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN = 0x24, 0x25, 0x26, 0x27, 0x28
VK_END = 0x23
VK_COMMA, VK_PERIOD = 0xBC, 0xBE
VK_LEFT_BRACKET, VK_BACKSLASH, VK_RIGHT_BRACKET = 0xDB, 0xDC, 0xDD
VK_MEDIA_NEXT, VK_MEDIA_PREVIOUS, VK_MEDIA_PLAY_PAUSE = 0xB0, 0xB1, 0xB3

# Posted from mpv's thread so the work happens on the window's thread.
WM_APP_FILE_ENDED = 0x8001   # wparam is 1 if it happened while paused
WM_APP_LOAD_FAILED = 0x8002
# Posted from the folder search's thread. wparam is the search's number.
WM_APP_SEARCH_DONE = 0x8003
SEARCH_TIMER, SEARCH_SPEAK_AFTER_MILLISECONDS, SEARCH_PROGRESS_MILLISECONDS = 2, 700, 5000
# A screen reader reads the first item of a menu as it opens, but not which menu
# it is, and cuts off anything said before that. So the menu's name is spoken
# a moment later, together with the item, in place of the reader's own words.
MENU_TIMER, MENU_NAME_AFTER_MILLISECONDS = 3, 120

# Files opened from Explorer arrive one process at a time. Arrivals closer
# together than this are treated as one selection.
BATCH_GAP_SECONDS = 1.0


def _modifiers():
    """Return the held modifiers as a string such as "", "ctrl" or "ctrl+shift"."""
    held = []
    for name, vk in (("ctrl", VK_CONTROL), ("shift", VK_SHIFT), ("alt", VK_MENU)):
        if user32.GetKeyState(vk) < 0:
            held.append(name)
    return "+".join(held)


def _name(path):
    return os.path.basename(path)


class App:
    def __init__(self, paths):
        self.config = config.load(os.path.join(data_folder(), "config.ini"))
        self.player = Player()
        self.playlist = playlist.Playlist()
        self.playlist.by_name = self.config.sort_by_file_name
        self.store = Store()
        self.hwnd = None
        self.loaded_path = None  # the file last given to the player
        self.loop_start = None
        self.loop_range = None  # (start, end) while a loop is on
        self.painter = display.Painter()
        self.shown = None  # the View last painted
        self.help = None  # the key list window, once it has been opened
        self.files = None  # the file list window, once it has been opened
        self.alt_used = False  # Alt was part of a key combination, so releasing it must not open the menus
        self.mouse_down = None  # what the left button went down on: "bar" or a button name
        self.dpi = 96
        self.theme = self.store.view.get("theme")
        if self.theme not in display.THEMES:
            self.theme = "dark"
        size = self.store.view.get("text_size", 0)
        self.text_size = size if size in range(len(display.TEXT_SIZES)) else 0
        self.last_arrival = float("-inf")
        self.direction = +1  # which way we last moved through the list
        self.failed_path = None
        self.folder = None  # the one folder the list came from, if that is how it was made
        self.found_folder = None  # the same, for the search results being handed over right now
        self.found_order = False  # those results are a playlist file's: keep them in its order
        self.saved_list = None  # the list as it is in the file kept for next time
        self.menu_item = None  # the menu item highlighted while a menu is open
        self.menu_opening = None  # the name of a menu that has just opened and not yet been spoken
        self.menu_announce = (None, None)  # (menu name, its first item) waiting for the timer
        self.search = None  # the folder search under way, if any
        self.limit_reached = False  # the search just finished was cut short at the limit; not yet spoken
        self.search_number = 0
        self.adjustable = AdjustableJump(self.config.adjustable_steps, self.config.adjustable_start)
        self.hotkeys = {}
        self.keys = self._build_keys()
        self.player.on_end(self._file_ended_on_mpv_thread)
        self.player.on_load_failed(self._load_failed_on_mpv_thread)

        # A folder is searched once the window is up, so a big one cannot hold it back.
        folders_first = paths if playlist.has_folder(paths) else None
        files = [] if folders_first else playlist.expand(paths)
        restored = False
        if files:
            # Start the sound before building the window: sound first.
            one_playlist = len(paths) == 1 and playlist.is_playlist(paths[0])
            self.playlist.replace(files, keep_order=one_playlist)
            self.folder = os.path.abspath(paths[0]) if one_playlist else None
            resumed = self._load_current()
            self.last_arrival = time.monotonic()
        elif not paths and self.config.restore_last_list and self._restore_last_list():
            restored = True
            resumed = self._load_current(paused=True)
        else:
            resumed = None

        # Sharp text on high-density screens, and our own icon on the taskbar
        # instead of Python's.
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        shell32.SetCurrentProcessExplicitAppUserModelID("BrianClark.SnappyPlay")

        self._wndproc = WNDPROC(self._on_message)  # keep a reference alive
        hinstance = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.style = CS_HREDRAW | CS_VREDRAW
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinstance
        wc.hCursor = user32.LoadCursorW(None, IDC_ARROW)
        wc.lpszClassName = CLASS_NAME
        if not user32.RegisterClassW(ctypes.byref(wc)):
            raise ctypes.WinError(ctypes.get_last_error())
        self.hwnd = user32.CreateWindowExW(
            0, CLASS_NAME, self._title(), WS_OVERLAPPEDWINDOW,
            CW_USEDEFAULT, CW_USEDEFAULT, 480, 140,
            None, None, hinstance, None,
        )
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        self.dpi = user32.GetDpiForWindow(self.hwnd) or 96
        self.menu = menus.MenuBar(self.hwnd, self.config)
        self.menu.mark(self.theme, self.text_size)
        self.menu.set_recent(self.store.recent)
        self._mark_options()
        self.commands = self._build_commands()
        self._fit_window()
        exe = os.path.join(ROOT, APP_NAME + ".exe")
        if os.path.exists(exe):
            icon = shell32.ExtractIconW(hinstance, exe, 0)
            if icon and icon != 1:
                for which in (0, 1):  # small and big
                    user32.SendMessageW(self.hwnd, WM_SETICON, which, icon)
        shell32.DragAcceptFiles(self.hwnd, True)
        self.shown = self._view()
        user32.SetTimer(self.hwnd, REFRESH_TIMER, REFRESH_MILLISECONDS, None)
        user32.ShowWindow(self.hwnd, SW_SHOWNORMAL)
        user32.SetForegroundWindow(self.hwnd)
        self._register_hotkeys()
        if restored:
            place = f", {self.playlist.index + 1} of {len(self.playlist):,}" if len(self.playlist) > 1 else ""
            speech.speak(f"{_name(self.current)}{place}, paused")
        self._say_resumed(resumed)
        if folders_first:
            self._find_files(folders_first, lambda found: self._play_new_list(found) if found else
                             speech.speak("Nothing playable in that folder"))

    # ----- keys -----

    def _build_keys(self):
        p = self.player
        keys = {
            ("", VK_SPACE): p.toggle_pause,
            ("", VK_ESCAPE): self.escape,
            ("", VK_HOME): lambda: p.seek_to(0),
            ("ctrl", VK_HOME): self.first_file,
            ("ctrl", VK_END): self.last_file,
            ("", VK_PRIOR): self.previous_file,
            ("", VK_NEXT): self.next_file,
            ("ctrl+shift", VK_LEFT): lambda: self.jump(-self.adjustable.seconds),
            ("ctrl+shift", VK_RIGHT): lambda: self.jump(self.adjustable.seconds),
            ("ctrl+shift", VK_UP): lambda: self.step_adjustable(+1),
            ("ctrl+shift", VK_DOWN): lambda: self.step_adjustable(-1),
            ("", VK_UP): lambda: self.change_volume(+self.config.volume_step),
            ("", VK_DOWN): lambda: self.change_volume(-self.config.volume_step),
            ("alt", VK_UP): lambda: self.change_speed(+self.config.speed_step),
            ("alt", VK_DOWN): lambda: self.change_speed(-self.config.speed_step),
            ("", VK_BACK): self.reset_speed,
            ("", ord("T")): self.say_elapsed,
            ("", ord("R")): self.say_remaining,
            ("", ord("D")): self.say_duration,
            ("", ord("F")): self.say_file,
            ("", ord("S")): self.toggle_shuffle,
            ("", ord("L")): self.show_list,
            ("ctrl", ord("V")): lambda: self.paste(replace=True),
            ("ctrl+shift", ord("V")): lambda: self.paste(replace=False),
            ("ctrl", VK_PRIOR): self.previous_chapter,
            ("ctrl", VK_NEXT): self.next_chapter,
            ("", ord("C")): self.say_chapter,
            ("shift", ord("C")): self.say_chapter_count,
            ("", VK_LEFT_BRACKET): self.set_loop_start,
            ("", VK_RIGHT_BRACKET): self.set_loop_end,
            ("", VK_BACKSLASH): self.clear_loop,
            ("", ord("K")): self.add_bookmark,
            ("shift", ord("K")): self.delete_bookmark,
            ("", VK_COMMA): self.previous_bookmark,
            ("", VK_PERIOD): self.next_bookmark,
            ("ctrl", ord("T")): self.next_theme,
            ("ctrl", ord("O")): self.open_files,
            ("ctrl+shift", ord("O")): self.open_folder,
            ("ctrl", ord("R")): self.reopen_folder,
            ("ctrl", ord("S")): self.save_playlist,
            ("", VK_F1): self.show_help,
            ("shift", VK_SLASH): self.say_keys,  # question mark
            ("", VK_SLASH): self.say_keys,       # and slash, for when Shift is forgotten
        }
        for modifier in ("ctrl", "ctrl+shift"):   # plus is Shift+= on many keyboards
            for vk in (VK_ADD, VK_PLUS):
                keys[(modifier, vk)] = lambda: self.change_text_size(+1)
            for vk in (VK_SUBTRACT, VK_MINUS):
                keys[(modifier, vk)] = lambda: self.change_text_size(-1)
        for modifier, seconds in self.config.jumps.items():
            keys[(modifier, VK_LEFT)] = lambda s=seconds: self.jump(-s)
            keys[(modifier, VK_RIGHT)] = lambda s=seconds: self.jump(s)
        for digit in range(1, 10):
            keys[("", ord(str(digit)))] = lambda d=digit: p.seek_percent(d * 10)
        return keys

    def _build_commands(self):
        """What each menu item does, by the action names in menus.menu_spec."""
        p, keys, j = self.player, self.keys, self.config.jumps
        commands = {
            "open_files": self.open_files, "open_folder": self.open_folder,
            "reopen_folder": self.reopen_folder, "save_playlist": self.save_playlist,
            "paste_replace": lambda: self.paste(replace=True), "paste_add": lambda: self.paste(replace=False),
            "quit": self.quit, "toggle_pause": p.toggle_pause,
            "previous_file": self.previous_file, "next_file": self.next_file,
            "toggle_shuffle": self.toggle_shuffle,
            "back_adjustable": lambda: self.jump(-self.adjustable.seconds),
            "forward_adjustable": lambda: self.jump(self.adjustable.seconds),
            "adjustable_longer": lambda: self.step_adjustable(+1),
            "adjustable_shorter": lambda: self.step_adjustable(-1),
            "volume_up": lambda: self.change_volume(+self.config.volume_step),
            "volume_down": lambda: self.change_volume(-self.config.volume_step),
            "faster": lambda: self.change_speed(+self.config.speed_step),
            "slower": lambda: self.change_speed(-self.config.speed_step),
            "reset_speed": self.reset_speed,
            "set_loop_start": self.set_loop_start, "set_loop_end": self.set_loop_end, "clear_loop": self.clear_loop,
            "go_start": lambda: p.seek_to(0),
            "first_file": self.first_file, "last_file": self.last_file, "show_list": self.show_list,
            **{"opt_" + name: (lambda name=name: self.toggle_option(name)) for name in config.SWITCHES},
            "next_chapter": self.next_chapter, "previous_chapter": self.previous_chapter,
            "add_bookmark": self.add_bookmark, "next_bookmark": self.next_bookmark,
            "previous_bookmark": self.previous_bookmark, "delete_bookmark": self.delete_bookmark,
            "say_elapsed": self.say_elapsed, "say_remaining": self.say_remaining, "say_duration": self.say_duration,
            "say_file": self.say_file, "say_chapter": self.say_chapter, "say_chapter_count": self.say_chapter_count,
            "next_theme": self.next_theme,
            "text_bigger": lambda: self.change_text_size(+1), "text_smaller": lambda: self.change_text_size(-1),
            "help": self.show_help, "about": lambda: menus.show_about(self.hwnd),
            "say_keys": self.say_keys, "web_help": lambda: menus.open_keys_on_the_web(self.hwnd),
        }
        for name, modifier in (("plain", ""), ("shift", "shift"), ("ctrl", "ctrl"), ("alt", "alt")):
            commands["back_" + name] = lambda s=j[modifier]: self.jump(-s)
            commands["forward_" + name] = lambda s=j[modifier]: self.jump(s)
        for theme in display.THEMES:
            commands["theme_" + theme] = lambda t=theme: self.set_theme(t)
        for size in range(len(display.TEXT_SIZES)):
            commands[f"text_{size}"] = lambda s=size: self.set_text_size(s)
        return commands

    # ----- files -----

    @property
    def current(self):
        return self.playlist.current

    def _title(self):
        if self.current:
            return f"{_name(self.current)} - {APP_NAME}"
        return APP_NAME

    def play_current(self, announce=False, interrupt=True):
        """Play the playlist's current file and update the title."""
        if not self.current:
            return
        if self.playlist.index == 0:
            self.direction = +1  # from the first file the only way is forward
        resumed = self._load_current()
        user32.SetWindowTextW(self.hwnd, self._title())
        if announce and self.config.announce_file_names:
            place = len(self.playlist) > 1 and self.config.announce_place
            speech.speak(f"{_name(self.current)}, {self.playlist.index + 1} of {len(self.playlist):,}" if place
                         else _name(self.current), interrupt=interrupt)
        self._say_resumed(resumed)
        self._note_place()

    def _load_current(self, paused=False):
        """Give the current file to the player. Returns the resume position, if any."""
        self._remember_position()
        start = self.store.resume_position(self.current)
        self.player.load(self.current, start, paused=paused)
        self.loaded_path = self.current
        self.loop_start = None
        self.loop_range = None
        return start

    def _say_resumed(self, position):
        if position:
            speech.speak("Resumed at " + words.spoken_time(position), interrupt=False)

    def _remember_position(self):
        """Save where we are in a long file, before leaving it."""
        path = self.loaded_path
        position, duration = self.player.position, self.player.duration
        if not path or position is None or not duration:
            return
        actual = self.player.path
        if not actual or os.path.normcase(actual) != os.path.normcase(path):
            return  # the player has not caught up with the last file change yet
        worth_keeping = duration >= self.config.resume_minimum_seconds and 5 < position < duration - 10
        self.store.set_resume(path, position if worth_keeping else None)

    def open_paths(self, paths):
        """Files handed over by a second launch (Explorer, Open With)."""
        self.take_foreground()
        self._find_files(paths, self._opened)

    def _opened(self, files):
        if not files:
            return
        now = time.monotonic()
        if self.current and now - self.last_arrival < BATCH_GAP_SECONDS:
            # More of the same Explorer selection. Sort them in, and if a file
            # that belongs earlier turned up, start again from the first.
            self.playlist.merge(files)
            self._list_changed()
            self.folder = None
            if self.playlist.index != 0:
                self.playlist.go_to(0)
                self.play_current()
        else:
            place = self._start_list(files)
            if place:
                speech.speak(place)
            self.play_current()
        self.last_arrival = now

    def paste(self, replace):
        self._find_files(clipboard.read_paths(self.hwnd), lambda files: self._pasted(files, replace))

    def _pasted(self, files, replace):
        if not files:
            speech.speak("No files on the clipboard")
            return
        if replace or not self.current:
            self._play_new_list(files)
        else:
            added = self.playlist.append(files)
            self._list_changed()
            self.folder = None  # the list is no longer just that folder
            speech.speak("Already in the list" if not added else
                         "Added 1 file" if added == 1 else f"Added {added} files")

    def open_files(self):
        self._find_files(menus.ask_for_files(self.hwnd), lambda files: files and self._play_new_list(files))

    def open_folder(self):
        folder = menus.ask_for_folder(self.hwnd)
        if folder:
            self._play_folder(folder)

    def _play_folder(self, folder):
        self._find_files([folder], lambda files: self._play_new_list(files) if files else
                         speech.speak("Nothing playable in that folder"))

    def open_recent(self, folder):
        if os.path.isdir(folder):
            self._play_folder(folder)
        else:
            speech.speak("That folder is no longer there")
            self.store.remove_recent(folder)
            self.menu.set_recent(self.store.recent)

    def reopen_folder(self):
        if self.store.recent:
            self.open_recent(self.store.recent[0])
        else:
            speech.speak("No recent folder")

    def save_playlist(self):
        if not self.current:
            speech.speak("No file")
            return
        suggested = os.path.splitext(os.path.basename(self.folder))[0] if self.folder else "Playlist"
        path = menus.ask_to_save_playlist(self.hwnd, suggested)
        if not path:
            return
        try:
            playlist.write_playlist(path, self.playlist.ordered)
        except OSError:
            log.exception("could not save %s", path)
            speech.speak("Could not save the playlist")
            return
        count = len(self.playlist)
        speech.speak(f"Saved {count:,} file{'' if count == 1 else 's'} to {_name(path)}")

    # ----- the list from last time -----

    def _restore_last_list(self):
        """Put back the list from last time. False if there is none, or its file has gone."""
        last = self.store.load_last_list()
        if not last:
            return False
        files, index, folder, own_order = last
        if not os.path.isfile(files[index]):
            return False  # a drive not plugged in today, perhaps: leave the saved list for another day
        self.playlist.restore(files, index, own_order)
        self.folder = folder
        self.saved_list = (list(files), index, folder, own_order)
        return True

    def _save_last_list(self):
        """Keep the list for next time, unless it is already what the file holds.

        One file is not a list: previewing a file leaves the kept list alone, and
        writes nothing.
        """
        if len(self.playlist) < 2 or not self.config.restore_last_list:
            return
        files = self.playlist.ordered
        now = (files, files.index(self.current), self.folder, self.playlist.own_order is not None)
        if now != self.saved_list:
            self.store.save_last_list(*now)

    # ----- searching folders -----

    def _find_files(self, paths, then):
        """Turn files and folders into a list of files and hand it to then().

        Plain files are handed over at once. A folder is searched on another
        thread, because a big one takes long enough to freeze the window;
        meanwhile every key still works, "Searching" is spoken if it is not
        over quickly, then the number found every few seconds, and Escape
        gives the search up. The search ends by itself at the configured
        limit of files.
        """
        paths = list(paths)
        if not playlist.has_folder(paths):
            # A playlist file opened by itself plays in its own order, and its place is remembered like a folder's.
            self.found_order = len(paths) == 1 and playlist.is_playlist(paths[0])
            self.found_folder = os.path.abspath(paths[0]) if self.found_order else None
            then(playlist.expand(paths))
            self.found_order, self.found_folder = False, None
            return
        self.found_order = False
        folder = os.path.abspath(paths[0]) if len(paths) == 1 else None
        self._stop_search()
        self.search_number += 1
        search = self.search = {"number": self.search_number, "stop": threading.Event(),
                                "then": then, "files": None, "spoken": False,
                                "progress": playlist.Progress(), "folder": folder}
        limit = self.config.folder_file_limit
        hwnd = self.hwnd

        def work():
            try:
                search["files"] = playlist.expand(paths, stop=search["stop"].is_set, limit=limit,
                                                  progress=search["progress"])
            except Exception:
                log.exception("error searching %s", paths)
                search["files"] = []
            user32.PostMessageW(hwnd, WM_APP_SEARCH_DONE, search["number"], 0)

        threading.Thread(target=work, name="folder search", daemon=True).start()
        user32.SetTimer(self.hwnd, SEARCH_TIMER, SEARCH_SPEAK_AFTER_MILLISECONDS, None)

    def _stop_search(self):
        """Give up the search under way. Returns True if there was one."""
        search, self.search = self.search, None
        if not search:
            return False
        search["stop"].set()
        user32.KillTimer(self.hwnd, SEARCH_TIMER)
        return True

    def _search_is_slow(self):
        """The search timer: first "Searching", then how many so far every few seconds."""
        if not self.search:
            user32.KillTimer(self.hwnd, SEARCH_TIMER)
        elif not self.search["spoken"]:
            self.search["spoken"] = True
            speech.speak("Searching. Escape cancels.")
            user32.SetTimer(self.hwnd, SEARCH_TIMER, SEARCH_PROGRESS_MILLISECONDS, None)
        else:
            speech.speak(self._search_count() or "Still searching")

    def _search_count(self):
        """ "2,400 files so far", or nothing before the first file is found."""
        count = self.search["progress"].count
        return f"{count:,} file{'' if count == 1 else 's'} so far" if count else ""

    def _search_done(self, number):
        search = self.search
        if not search or search["number"] != number:
            return  # given up, or replaced by a newer search
        self._stop_search()
        if search["files"] is not None:
            self.limit_reached = search["progress"].limited
            self.found_folder = search["folder"]
            search["then"](search["files"])
            self.found_folder = None
            if self.limit_reached:  # nothing has said so yet: the files were added to a list, not played as a new one
                self.limit_reached = False
                speech.speak(f"Stopped at the limit of {self.config.folder_file_limit:,} files", interrupt=False)

    def escape(self):
        """Escape gives up a folder search; otherwise it quits."""
        if self._stop_search():
            speech.speak("Search cancelled")
        else:
            self.quit()

    def say_keys(self):
        speech.speak(menus.SPOKEN_KEYS)

    def show_help(self):
        if self.help and self.help.open:
            self.help.bring_forward()
        else:
            self.help = menus.HelpWindow(self.hwnd, menus.help_text(self.config), self.scale)

    # ----- the file list window -----

    def show_list(self):
        if not self.current:
            speech.speak("No file")
        elif self.files and self.files.open:
            self.files.bring_forward()
        else:
            from . import filelist  # only loaded when the list is asked for
            self.files = filelist.ListWindow(self.hwnd, self.playlist.items, self.playlist.index, self.scale,
                                             self._list_play, self._list_remove, self._list_move)

    def _list_changed(self):
        """The list was replaced, added to or put in another order: show that in the file list, if it is open."""
        if self.files and self.files.open:
            self.files.fill(self.playlist.items, self.playlist.index)

    def _list_play(self, index, close):
        self.direction = +1
        self.playlist.go_to(index)
        self.play_current()  # the screen reader has already read the name in the list
        if close:
            self.files.close()
        self.refresh()

    def _list_remove(self, index):
        if len(self.playlist) == 1:
            speech.speak("Cannot remove the only file")
            return
        name = _name(self.playlist.items[index])
        was_playing = self.playlist.remove(index)
        self.files.removed(index)
        speech.speak(f"Removed {name}")
        if was_playing:
            self.play_current()
        self.refresh()

    def _list_move(self, index, by):
        to = self.playlist.move(index, by)
        if to == index:
            speech.speak("Top of the list" if by < 0 else "End of the list")
            return
        self.files.moved(index, to)
        speech.speak(f"{to + 1} of {len(self.playlist):,}")
        self.refresh()

    def _start_list(self, files):
        """Make these the list. If they are a folder opened before, go to the file
        reached in it last time and return what to say about that."""
        self.playlist.replace(files, keep_order=self.found_order)
        self._list_changed()
        self.folder, self.found_folder, self.found_order = self.found_folder, None, False
        if self.folder and not playlist.is_playlist(self.folder):
            self.store.add_recent(self.folder)
            self.menu.set_recent(self.store.recent)
        if not self.folder or self.playlist.shuffled or not self.config.remember_place_in_folders:
            return None
        last = self.store.place(self.folder)
        if not last:
            return None
        index, still_there = self.playlist.find(last)
        if index == 0 or (not still_there and self.playlist.own_order is not None):
            return None  # a playlist has no "next file in name order" to fall back on
        self.playlist.go_to(index)
        return f"Resumed at file {index + 1} of {len(self.playlist):,}, {_name(self.current)}"

    def _note_place(self):
        """Remember the file reached in the folder being played. The first file is
        where a folder starts anyway, so there it is forgotten instead."""
        if self.folder and not self.playlist.shuffled and self.config.remember_place_in_folders:
            self.store.set_place(self.folder, self.current if self.playlist.index > 0 else None)

    def _play_new_list(self, files):
        place = self._start_list(files)
        count = len(self.playlist)
        if self.limit_reached:
            # Said in the same breath as the count, so nothing can come between them.
            self.limit_reached = False
            speech.speak(f"First {count:,} files. That is the limit.")
            if place:
                speech.speak(place, interrupt=False)
        else:
            speech.speak(place or (_name(self.current) if count == 1 else f"{count:,} files"))
        self.play_current()

    OPTION_NAMES = {
        "announce_jumps": "Speak jump lengths",
        "announce_file_names": "Speak file names",
        "announce_place": "Speak the place in the list",
        "announce_auto_advance": "Speak when the next file starts by itself",
        "remember_place_in_folders": "Remember the place in folders",
        "sort_by_file_name": "Sort by file name",
        "restore_last_list": "Put back the last list",
    }

    def toggle_option(self, name):
        """Turn one of the Options menu's settings on or off, and save it."""
        on = not getattr(self.config, name)
        self.config.switch(name, on)
        self.menu.check("opt_" + name, on)
        if name == "sort_by_file_name":
            self.playlist.set_by_name(on)
            self._list_changed()
        speech.speak(f"{self.OPTION_NAMES[name]}, {'on' if on else 'off'}")
        self.refresh()

    def _say_menu_name(self):
        """ "Options menu, Speak jump lengths, checked": said once, as a menu opens."""
        title, item = self.menu_announce
        if self.menu_item != item:
            return  # already moved on to another item, which the screen reader is reading
        action = self.menu.actions.get(item, "")  # a recent folder has no action name
        state = ""
        if self.menu.is_checked(item):
            state = ", checked"
        elif action.startswith("opt_") or action == "toggle_shuffle":
            state = ", not checked"
        speech.speak(f"{title} menu, {self.menu.labels[item]}{state}")

    def _switch_menu_item(self, popup):
        """Switch the highlighted menu item if it is an on/off one. Returns its position in the open menu, or None."""
        action = self.menu.actions.get(self.menu_item)
        if not action or not (action.startswith("opt_") or action == "toggle_shuffle"):
            return None
        for position in range(user32.GetMenuItemCount(popup)):
            if user32.GetMenuItemID(popup, position) == self.menu_item:
                self.commands[action]()
                return position
        return None

    def _mark_options(self):
        for name in config.SWITCHES:
            self.menu.check("opt_" + name, getattr(self.config, name))

    def first_file(self):
        self._go_to_file(0)

    def last_file(self):
        self._go_to_file(len(self.playlist) - 1)

    def _go_to_file(self, index):
        if not self.current:
            speech.speak("No file")
        elif len(self.playlist) == 1:
            speech.speak("Only one file")
        else:
            self.direction = +1 if index == 0 else -1
            self.playlist.go_to(index)
            self.play_current(announce=True)

    def toggle_shuffle(self):
        """Random order on or off. It is off again the next time Snappy Play starts."""
        on = not self.playlist.shuffled
        self.playlist.set_shuffle(on)
        if self.menu:
            self.menu.check("toggle_shuffle", on)
        speech.speak("Shuffle on" if on else "Shuffle off")
        self._note_place()  # back in name order, the file we are on is the place again
        self._list_changed()
        self.refresh()

    def next_file(self):
        self.direction = +1
        if self.playlist.next():
            self.play_current(announce=True)
        else:
            speech.speak("Last file" if self.current else "No file")

    def previous_file(self):
        self.direction = -1
        if self.playlist.previous():
            self.play_current(announce=True)
        else:
            speech.speak("First file" if self.current else "No file")

    def _file_ended(self, while_paused):
        self.direction = +1
        if not while_paused and self.playlist.next():
            self.play_current(announce=self.config.announce_auto_advance)
        elif len(self.playlist) > 1 and not while_paused:
            if self.folder and not self.playlist.shuffled:
                self.store.set_place(self.folder, None)  # finished: next time, from the top
            speech.speak("End of list")
        else:
            speech.speak("End of file")

    def _load_failed(self):
        path, self.failed_path = self.failed_path, None
        if not path or path != self.current:
            return  # we have already moved on from that file
        # Not interrupting: this can come straight after "12 files" or a file name.
        speech.speak(f"Cannot play {_name(path)}", interrupt=False)
        # Skip it, carrying on in the direction we were going.
        moved = self.playlist.next() if self.direction > 0 else self.playlist.previous()
        if moved:
            self.play_current(announce=True, interrupt=False)

    # ----- jumps, volume, speed -----

    def jump(self, seconds):
        # Speak first, so an "End of file" from the jump itself is not cut off.
        if self.config.announce_jumps and self.current:
            speech.speak(words.spoken_jump(seconds))
        self.player.jump(seconds)

    def step_adjustable(self, direction):
        speech.speak(words.spoken_time(self.adjustable.step(direction)))

    def change_volume(self, delta):
        speech.speak(f"{self.player.change_volume(delta)} percent")

    def change_speed(self, delta):
        speech.speak(words.spoken_speed(self.player.change_speed(delta)))

    def reset_speed(self):
        self.player.reset_speed()
        speech.speak(words.spoken_speed(1.0))

    # ----- chapters -----

    def _position(self):
        """Return the position, or None after saying there is no file."""
        position = self.player.position
        if not self.current or position is None:
            speech.speak("No file")
            return None
        return position

    def _chapters(self):
        """Return (position, chapters), or None after saying why not."""
        position = self._position()
        if position is None:
            return None
        chapters = self.player.chapters
        if not chapters:
            speech.speak("No chapters")
            return None
        return position, chapters

    def _go_to_chapter(self, chapters, index):
        self.player.seek_to(chapters[index][0])
        speech.speak(chapters[index][1] or f"Chapter {index + 1}")

    def next_chapter(self):
        found = self._chapters()
        if not found:
            return
        position, chapters = found
        index = marks.next_index([c[0] for c in chapters], position)
        if index is None:
            speech.speak("Last chapter")
        else:
            self._go_to_chapter(chapters, index)

    def previous_chapter(self):
        found = self._chapters()
        if not found:
            return
        position, chapters = found
        index = marks.previous_index([c[0] for c in chapters], position)
        if index is None:
            if chapters[0][0] > position:
                speech.speak("First chapter")
                return
            index = 0
        self._go_to_chapter(chapters, index)

    def say_chapter(self):
        found = self._chapters()
        if not found:
            return
        position, chapters = found
        index = marks.index_at([c[0] for c in chapters], position)
        if index < 0:
            speech.speak("Before the first chapter")
            return
        place = f"chapter {index + 1} of {len(chapters)}"
        title = chapters[index][1]
        speech.speak(f"{title}, {place}" if title else place)

    def say_chapter_count(self):
        if not self.current:
            speech.speak("No file")
            return
        count = len(self.player.chapters)
        speech.speak("No chapters" if not count else
                     "1 chapter" if count == 1 else f"{count} chapters")

    # ----- loop -----

    def set_loop_start(self):
        position = self._position()
        if position is None:
            return
        self.loop_start = position
        self.loop_range = None
        self.player.clear_loop()
        speech.speak("Loop start")

    def set_loop_end(self):
        position = self._position()
        if position is None:
            return
        start = self.loop_start or 0.0
        if position - start < 0.2:
            speech.speak("Loop end must be after loop start")
            return
        self.player.set_loop(start, position)
        self.loop_range = (start, position)
        speech.speak("Loop on")

    def clear_loop(self):
        self.loop_start = None
        self.loop_range = None
        self.player.clear_loop()
        speech.speak("Loop off")

    # ----- bookmarks -----

    def add_bookmark(self):
        position = self._position()
        if position is None:
            return
        if self.store.add_bookmark(self.current, position):
            speech.speak("Bookmark " + words.spoken_time(position))
        else:
            speech.speak("Bookmark already here")

    def _bookmarks(self):
        """Return (position, bookmarks), or None after saying why not."""
        position = self._position()
        if position is None:
            return None
        bookmarks = self.store.get_bookmarks(self.current)
        if not bookmarks:
            speech.speak("No bookmarks")
            return None
        return position, bookmarks

    def _go_to_bookmark(self, bookmarks, index):
        self.player.seek_to(bookmarks[index])
        speech.speak(f"Bookmark {index + 1} of {len(bookmarks)}")

    def next_bookmark(self):
        found = self._bookmarks()
        if not found:
            return
        index = marks.next_index(found[1], found[0])
        if index is None:
            speech.speak("No later bookmark")
        else:
            self._go_to_bookmark(found[1], index)

    def previous_bookmark(self):
        found = self._bookmarks()
        if not found:
            return
        index = marks.previous_index(found[1], found[0])
        if index is None:
            speech.speak("No earlier bookmark")
        else:
            self._go_to_bookmark(found[1], index)

    def delete_bookmark(self):
        found = self._bookmarks()
        if not found:
            return
        position, bookmarks = found
        time_point = bookmarks[marks.nearest_index(bookmarks, position)]
        self.store.delete_bookmark(self.current, time_point)
        speech.speak("Deleted bookmark " + words.spoken_time(time_point))

    # ----- spoken information -----

    def _times(self):
        """Return (position, duration), or None after saying why there are none."""
        position, duration = self.player.position, self.player.duration
        if not self.current or position is None or duration is None:
            speech.speak("No file")
            return None
        return position, duration

    def say_elapsed(self):
        times = self._times()
        if times:
            speech.speak(words.spoken_time(times[0]))

    def say_remaining(self):
        times = self._times()
        if times:
            speech.speak(words.spoken_time(times[1] - times[0]) + " left")

    def say_duration(self):
        times = self._times()
        if times:
            speech.speak("Length " + words.spoken_time(times[1]))

    def say_file(self):
        if not self.current:
            speech.speak("No file")
        elif len(self.playlist) > 1:
            speech.speak(f"{_name(self.current)}, {self.playlist.place}")
        else:
            speech.speak(_name(self.current))

    # ----- what the window shows -----

    @property
    def scale(self):
        return display.TEXT_SIZES[self.text_size] * self.dpi / 96

    def _view(self):
        """Everything on screen right now, as one value that can be compared."""
        if not self.current:
            return display.View(APP_NAME, "", "", None, None, False, False, 0, 1.0, 0, None, (), (),
                                "No file.  Press Ctrl+V to paste files copied in Explorer.")
        p = self.player
        position, duration = p.position, p.duration
        chapters = p.chapters if duration else []
        chapter = ""
        if chapters and position is not None:
            index = marks.index_at([c[0] for c in chapters], position)
            if index >= 0:
                chapter = chapters[index][1] or f"Chapter {index + 1}"
                chapter += f"  ({index + 1} of {len(chapters)})"
        ended = bool(duration) and p.at_end
        return display.View(
            name=_name(self.current),
            place=self.playlist.place if len(self.playlist) > 1 else "",
            chapter=chapter,
            position=None if position is None else round(position * 4) / 4,
            duration=duration,
            playing=not p.paused and not ended,
            ended=ended,
            volume=p.volume,
            speed=p.speed,
            jump=self.adjustable.seconds,
            loop=self.loop_range,
            chapters=tuple(c[0] for c in chapters),
            bookmarks=tuple(self.store.get_bookmarks(self.current)),
            message=(f"Searching...   {self._search_count()}   Escape cancels".replace("      ", "   ")
                     if self.search and self.search["spoken"] else ""),
            pressed=self.mouse_down if self.mouse_down != "bar" else None,
        )

    def refresh(self, force=False):
        """Repaint if what should be on screen has changed."""
        if not self.hwnd or user32.IsIconic(self.hwnd):
            return
        view = self._view()
        if force or view != self.shown:
            self.shown = view
            user32.InvalidateRect(self.hwnd, None, False)

    def _fit_window(self):
        """Size the window to fit its contents at the current text size."""
        width = int(round(display.WIDTH * self.scale))
        rect = wt.RECT(0, 0, width, display.layout(width, self.scale)["height"])
        user32.AdjustWindowRectExForDpi(ctypes.byref(rect), WS_OVERLAPPEDWINDOW, True, 0, self.dpi)  # True: has a menu
        user32.SetWindowPos(self.hwnd, None, 0, 0, rect.right - rect.left, rect.bottom - rect.top,
                            SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)

    def next_theme(self):
        self.set_theme(display.THEMES[(display.THEMES.index(self.theme) + 1) % len(display.THEMES)])

    def set_theme(self, theme):
        self.theme = theme
        self.store.set_view("theme", theme)
        self.menu.mark(self.theme, self.text_size)
        speech.speak(display.THEME_NAMES[theme] + " theme")
        self.refresh(force=True)

    def change_text_size(self, direction):
        self.set_text_size(min(len(display.TEXT_SIZES) - 1, max(0, self.text_size + direction)))

    def set_text_size(self, size):
        if size != self.text_size:
            self.text_size = size
            self.store.set_view("text_size", size)
            self.menu.mark(self.theme, self.text_size)
            self._fit_window()
            self.refresh(force=True)
        speech.speak(display.TEXT_SIZE_NAMES[size])

    # ----- mouse -----

    def _parts(self):
        client = wt.RECT()
        user32.GetClientRect(self.hwnd, ctypes.byref(client))
        return display.layout(client.right, self.scale)

    def _seek_to_x(self, parts, x):
        duration = self.player.duration
        if self.current and duration:
            # Land a little short of the very end, so the last moment is heard before the file ends.
            seconds = min(display.bar_seconds(parts["bar"], x, duration), max(0.0, duration - 0.5))
            self.player.seek_to(seconds)

    def _mouse(self, msg, x, y):
        parts = self._parts()
        if msg in (WM_LBUTTONDOWN, WM_LBUTTONDBLCLK):
            self.mouse_down = display.hit(parts, x, y, self.scale)
            if self.mouse_down:
                user32.SetCapture(self.hwnd)  # keep getting the mouse if it is dragged off the window
            if self.mouse_down == "bar":
                self._seek_to_x(parts, x)
        elif msg == WM_MOUSEMOVE:
            if self.mouse_down == "bar":
                self._seek_to_x(parts, x)
        elif msg == WM_LBUTTONUP:
            down, self.mouse_down = self.mouse_down, None
            if down:
                user32.ReleaseCapture()
            # A button acts on release, and only if the mouse is still on it.
            if down and down != "bar" and display.hit(parts, x, y, self.scale) == down:
                {"previous": self.previous_file, "play": self.player.toggle_pause, "next": self.next_file}[down]()

    def _dropped(self, drop):
        try:
            count = shell32.DragQueryFileW(drop, 0xFFFFFFFF, None, 0)
            paths = []
            for index in range(count):
                buffer = ctypes.create_unicode_buffer(shell32.DragQueryFileW(drop, index, None, 0) + 1)
                shell32.DragQueryFileW(drop, index, buffer, len(buffer))
                paths.append(buffer.value)
        finally:
            shell32.DragFinish(drop)
        self._find_files(paths, self._dropped_files)

    def _dropped_files(self, files):
        if files:
            self.take_foreground()
            self._play_new_list(files)
        else:
            speech.speak("Nothing playable was dropped")

    # ----- window plumbing -----

    def _register_hotkeys(self):
        """Register the global hotkeys, which work while another program has focus."""
        plain = self.config.jumps[""]
        actions = {
            "play_pause": self.player.toggle_pause,
            "jump_back": lambda: self.jump(-plain),
            "jump_forward": lambda: self.jump(plain),
            "previous_file": self.previous_file,
            "next_file": self.next_file,
        }
        wanted = [(name, combo, actions[name]) for name, combo in self.config.hotkeys.items() if combo]
        if self.config.media_keys:
            wanted += [
                ("media play/pause", (0, VK_MEDIA_PLAY_PAUSE), self.player.toggle_pause),
                ("media next", (0, VK_MEDIA_NEXT), self.next_file),
                ("media previous", (0, VK_MEDIA_PREVIOUS), self.previous_file),
            ]
        for hotkey_id, (name, (modifiers, key), action) in enumerate(wanted, start=1):
            # Jumps repeat while held; everything else fires once per press.
            flags = modifiers if name.startswith("jump") else modifiers | MOD_NOREPEAT
            if user32.RegisterHotKey(self.hwnd, hotkey_id, flags, key):
                self.hotkeys[hotkey_id] = action
            else:
                log.warning("global hotkey %s is already in use by another program", name)

    def take_foreground(self):
        if user32.IsIconic(self.hwnd):
            user32.ShowWindow(self.hwnd, SW_RESTORE)
        user32.SetForegroundWindow(self.hwnd)

    def _file_ended_on_mpv_thread(self, while_paused):
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_APP_FILE_ENDED, int(while_paused), 0)

    def _load_failed_on_mpv_thread(self, path):
        self.failed_path = path
        if self.hwnd:
            user32.PostMessageW(self.hwnd, WM_APP_LOAD_FAILED, 0, 0)

    def quit(self):
        user32.DestroyWindow(self.hwnd)

    def _on_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                if wparam == VK_MENU and not lparam & 0x40000000:
                    self.alt_used = False  # a fresh press of Alt
                action = self.keys.get((_modifiers(), wparam))
                if action:
                    if msg == WM_SYSKEYDOWN:
                        self.alt_used = True
                    action()
                    self.refresh()
                    return 0
            elif msg == WM_SYSCOMMAND and (wparam & 0xFFF0) == SC_KEYMENU and lparam == 0 and self.alt_used:
                # Alt was let go after Alt+arrow and the like: do not jump into the menus.
                self.alt_used = False
                return 0
            elif msg == WM_INITMENUPOPUP and not (lparam >> 16) & 0xFFFF:
                self.menu_opening = self.menu.titles.get(wparam)
            elif msg == WM_MENUSELECT:
                flags = (wparam >> 16) & 0xFFFF
                self.menu_item = None if flags == 0xFFFF or flags & MF_POPUP else wparam & 0xFFFF
                if self.menu_opening and self.menu_item in self.menu.labels:
                    # The first item of the menu that just opened.
                    self.menu_announce = (self.menu_opening, self.menu_item)
                    self.menu_opening = None
                    user32.SetTimer(self.hwnd, MENU_TIMER, MENU_NAME_AFTER_MILLISECONDS, None)
            elif msg == WM_MENUCHAR and (wparam & 0xFFFF) == VK_SPACE:
                # Space on an on/off item switches it and leaves the menu open.
                position = self._switch_menu_item(lparam)
                if position is not None:
                    return (MNC_SELECT << 16) | position
            elif msg == WM_COMMAND and (wparam >> 16) == 0:
                item = wparam & 0xFFFF
                action = self.commands.get(self.menu.actions.get(item))
                if item in self.menu.recent:
                    self.open_recent(self.menu.recent[item])
                    self.refresh()
                elif action:
                    action()
                    self.refresh()
                return 0
            elif msg == WM_TIMER and wparam == MENU_TIMER:
                user32.KillTimer(self.hwnd, MENU_TIMER)
                self._say_menu_name()
                return 0
            elif msg == WM_TIMER:
                if wparam == SEARCH_TIMER:
                    self._search_is_slow()
                self.refresh()
                return 0
            elif msg == WM_APP_SEARCH_DONE:
                self._search_done(wparam)
                self.refresh()
                return 0
            elif msg == WM_PAINT:
                self.painter.paint(hwnd, self.shown or self._view(), self.theme, self.scale)
                return 0
            elif msg == WM_ERASEBKGND:
                return 1  # the paint covers everything; erasing first would flicker
            elif msg in (WM_LBUTTONDOWN, WM_LBUTTONDBLCLK, WM_LBUTTONUP, WM_MOUSEMOVE):
                if msg != WM_MOUSEMOVE or self.mouse_down:
                    x = ctypes.c_short(lparam & 0xFFFF).value
                    y = ctypes.c_short((lparam >> 16) & 0xFFFF).value
                    self._mouse(msg, x, y)
                    self.refresh()
                return 0
            elif msg == WM_CAPTURECHANGED:
                self.mouse_down = None
                self.refresh()
            elif msg == WM_MOUSEWHEEL:
                notches = ctypes.c_short((wparam >> 16) & 0xFFFF).value / 120
                if notches:
                    self.change_volume(self.config.volume_step * (1 if notches > 0 else -1))
                    self.refresh()
                return 0
            elif msg == WM_DROPFILES:
                self._dropped(wparam)
                self.refresh()
                return 0
            elif msg == WM_HOTKEY:
                action = self.hotkeys.get(wparam)
                if action:
                    action()
                    self.refresh()
                return 0
            elif msg == WM_COPYDATA:
                paths = handoff.read_copydata(lparam)
                if paths is not None:
                    self.open_paths(paths)
                    self.refresh()
                    return 1
            elif msg == WM_APP_FILE_ENDED:
                self._file_ended(bool(wparam))
                self.refresh()
                return 0
            elif msg == WM_APP_LOAD_FAILED:
                self._load_failed()
                self.refresh()
                return 0
            elif msg == WM_DPICHANGED:
                self.dpi = wparam & 0xFFFF
                self._fit_window()
                self.refresh(force=True)
                return 0
            elif msg in (WM_SYSCOLORCHANGE, WM_SETTINGCHANGE):
                self.refresh(force=True)  # Windows' theme or high-contrast mode may have changed
            elif msg == WM_DESTROY:
                self._stop_search()
                self._remember_position()
                self._save_last_list()
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            log.exception("error handling window message %#x", msg)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self, close_player=True):
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            try:
                if self.help and self.help.wants(msg):
                    self.help.close()  # Escape or F1 in the key list closes it
                    continue
                if self.files and self.files.handle(msg):
                    continue  # a key the file list acts on itself, or a typed letter
            except Exception:
                log.exception("error in the key list window")  # never let it take playback down
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if close_player:
            self.player.close()


def main(paths):
    app = App(paths)
    if not app.current:
        speech.speak("No file. Press Control V to paste files.")
    app.run(close_player=False)
    # The window is gone and everything is saved. Leave at once instead of
    # waiting for mpv to wind down: a file opened in the next moment must
    # find either a live window or no Snappy Play at all, never a dying one.
    logging.shutdown()
    os._exit(0)
