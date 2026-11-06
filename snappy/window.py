"""The native window: owns focus, the title and every key press."""
import ctypes
import logging
import os
import time
from ctypes import wintypes as wt

from . import APP_NAME, clipboard, config, handoff, marks, playlist, speech, words
from .handoff import CLASS_NAME, WM_COPYDATA
from .jumps import AdjustableJump
from .player import Player
from .store import Store, data_folder

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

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

WM_DESTROY = 0x0002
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
VK_COMMA, VK_PERIOD = 0xBC, 0xBE
VK_LEFT_BRACKET, VK_BACKSLASH, VK_RIGHT_BRACKET = 0xDB, 0xDC, 0xDD
VK_MEDIA_NEXT, VK_MEDIA_PREVIOUS, VK_MEDIA_PLAY_PAUSE = 0xB0, 0xB1, 0xB3

# Posted from mpv's thread so the work happens on the window's thread.
WM_APP_FILE_ENDED = 0x8001   # wparam is 1 if it happened while paused
WM_APP_LOAD_FAILED = 0x8002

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
        self.store = Store()
        self.hwnd = None
        self.loaded_path = None  # the file last given to the player
        self.loop_start = None
        self.last_arrival = float("-inf")
        self.direction = +1  # which way we last moved through the list
        self.failed_path = None
        self.adjustable = AdjustableJump(self.config.adjustable_steps, self.config.adjustable_start)
        self.hotkeys = {}
        self.keys = self._build_keys()
        self.player.on_end(self._file_ended_on_mpv_thread)
        self.player.on_load_failed(self._load_failed_on_mpv_thread)

        files = playlist.expand(paths)
        if files:
            # Start the sound before building the window: sound first.
            self.playlist.replace(files)
            resumed = self._load_current()
            self.last_arrival = time.monotonic()
        else:
            resumed = None

        self._wndproc = WNDPROC(self._on_message)  # keep a reference alive
        hinstance = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = hinstance
        wc.hCursor = user32.LoadCursorW(None, IDC_ARROW)
        wc.hbrBackground = COLOR_WINDOW + 1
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
        user32.ShowWindow(self.hwnd, SW_SHOWNORMAL)
        user32.SetForegroundWindow(self.hwnd)
        self._register_hotkeys()
        self._say_resumed(resumed)

    # ----- keys -----

    def _build_keys(self):
        p = self.player
        keys = {
            ("", VK_SPACE): p.toggle_pause,
            ("", VK_ESCAPE): self.quit,
            ("", VK_HOME): lambda: p.seek_to(0),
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
        }
        for modifier, seconds in self.config.jumps.items():
            keys[(modifier, VK_LEFT)] = lambda s=seconds: self.jump(-s)
            keys[(modifier, VK_RIGHT)] = lambda s=seconds: self.jump(s)
        for digit in range(1, 10):
            keys[("", ord(str(digit)))] = lambda d=digit: p.seek_percent(d * 10)
        return keys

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
            speech.speak(_name(self.current), interrupt=interrupt)
        self._say_resumed(resumed)

    def _load_current(self):
        """Give the current file to the player. Returns the resume position, if any."""
        self._remember_position()
        start = self.store.resume_position(self.current)
        self.player.load(self.current, start)
        self.loaded_path = self.current
        self.loop_start = None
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
        files = playlist.expand(paths)
        if not files:
            return
        now = time.monotonic()
        if self.current and now - self.last_arrival < BATCH_GAP_SECONDS:
            # More of the same Explorer selection. Sort them in, and if a file
            # that belongs earlier turned up, start again from the first.
            self.playlist.merge(files)
            if self.playlist.index != 0:
                self.playlist.go_to(0)
                self.play_current()
        else:
            self.playlist.replace(files)
            self.play_current()
        self.last_arrival = now

    def paste(self, replace):
        files = playlist.expand(clipboard.read_paths(self.hwnd))
        if not files:
            speech.speak("No files on the clipboard")
            return
        if replace or not self.current:
            self.playlist.replace(files)
            count = len(self.playlist)
            speech.speak(_name(self.current) if count == 1 else f"{count} files")
            self.play_current()
        else:
            added = self.playlist.append(files)
            speech.speak("Already in the list" if not added else
                         "Added 1 file" if added == 1 else f"Added {added} files")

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
            self.play_current(announce=True)
        elif len(self.playlist) > 1 and not while_paused:
            speech.speak("End of list")
        else:
            speech.speak("End of file")

    def _load_failed(self):
        path, self.failed_path = self.failed_path, None
        if not path or path != self.current:
            return  # we have already moved on from that file
        speech.speak(f"Cannot play {_name(path)}")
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
        speech.speak("Loop on")

    def clear_loop(self):
        self.loop_start = None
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
                action = self.keys.get((_modifiers(), wparam))
                if action:
                    action()
                    return 0
            elif msg == WM_HOTKEY:
                action = self.hotkeys.get(wparam)
                if action:
                    action()
                return 0
            elif msg == WM_COPYDATA:
                paths = handoff.read_copydata(lparam)
                if paths is not None:
                    self.open_paths(paths)
                    return 1
            elif msg == WM_APP_FILE_ENDED:
                self._file_ended(bool(wparam))
                return 0
            elif msg == WM_APP_LOAD_FAILED:
                self._load_failed()
                return 0
            elif msg == WM_DESTROY:
                self._remember_position()
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            log.exception("error handling window message %#x", msg)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self, close_player=True):
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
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
