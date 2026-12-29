"""Settings, read from a plain text file the user can edit.

The file is created with the defaults the first time Snappy Play runs.
A missing or unreadable value falls back to its default.
"""
import configparser
import logging
import os

log = logging.getLogger(__name__)

DEFAULT_TEXT = """\
# Snappy Play settings.
# Edit a value, save the file, and restart Snappy Play.
# Delete this file to get all the defaults back.

[general]
# Speak the length of each jump: "5", "30", "1 minute".
announce_jumps = yes
# Speak the file name when moving to another file.
announce_file_names = yes
# Files at least this many minutes long reopen where you left off.
resume_minimum_minutes = 10
# The most files taken from a folder and its subfolders. The search stops there.
folder_file_limit = 10000
# How much Up and Down change the volume, in percent.
volume_step = 5
# How much Alt+Up and Alt+Down change the speed.
speed_step = 0.1

[jumps]
# Jump lengths in seconds for Left and Right, by the key held with them.
plain = 5
shift = 1
ctrl = 30
alt = 300
# The adjustable jump (Ctrl+Shift+Left and Right): its starting length, and
# the lengths that Ctrl+Shift+Up and Down step through.
adjustable_start = 10
adjustable_steps = 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800

[global_hotkeys]
# These work while another program has focus. Leave a value empty to turn
# that hotkey off. Write keys like: ctrl+alt+shift+space
# Key names: a to z, 0 to 9, f1 to f12, space, left, right, up, down,
# pageup, pagedown, home, end. Modifiers: ctrl, alt, shift, win.
play_pause = ctrl+alt+shift+p
jump_back = ctrl+alt+shift+left
jump_forward = ctrl+alt+shift+right
previous_file =
next_file =
# Also respond to the keyboard's media keys (play/pause, next, previous).
media_keys = yes
"""

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x1, 0x2, 0x4, 0x8
_MODIFIERS = {"alt": MOD_ALT, "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
              "shift": MOD_SHIFT, "win": MOD_WIN}
_KEYS = {
    "space": 0x20, "pageup": 0x21, "pagedown": 0x22, "end": 0x23, "home": 0x24,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
}
_KEYS.update({f"f{n}": 0x6F + n for n in range(1, 13)})

HOTKEY_ACTIONS = ("play_pause", "jump_back", "jump_forward", "previous_file", "next_file")


def parse_hotkey(text):
    """Turn "ctrl+alt+space" into (modifier flags, virtual key code).

    Returns None for an empty value. Raises ValueError for one that makes no sense.
    """
    parts = [p.strip().lower() for p in text.split("+") if p.strip()]
    if not parts:
        return None
    modifiers, key = 0, None
    for part in parts:
        if part in _MODIFIERS:
            modifiers |= _MODIFIERS[part]
        elif key is not None:
            raise ValueError(f"more than one key in {text!r}")
        elif part in _KEYS:
            key = _KEYS[part]
        elif len(part) == 1 and part.isascii() and part.isalnum():
            key = ord(part.upper())
        else:
            raise ValueError(f"unknown key {part!r} in {text!r}")
    if key is None:
        raise ValueError(f"no key in {text!r}")
    if not modifiers:
        raise ValueError(f"{text!r} needs ctrl, alt, shift or win, or it would take the key from every program")
    return modifiers, key


class Config:
    def __init__(self, text=DEFAULT_TEXT):
        defaults = configparser.ConfigParser()
        defaults.read_string(DEFAULT_TEXT)
        parser = configparser.ConfigParser()
        try:
            parser.read_string(text)
        except configparser.Error as e:
            log.warning("settings file could not be read (%s); using the defaults", e)
            parser = defaults

        def get(section, name, convert):
            fallback = defaults.get(section, name)
            raw = parser.get(section, name, fallback=fallback)
            try:
                return convert(raw)
            except ValueError as e:
                log.warning("setting %s in [%s]: %s; using %r", name, section, e, fallback)
                return convert(fallback)

        def yes_no(raw):
            value = raw.strip().lower()
            if value in ("yes", "true", "on", "1"):
                return True
            if value in ("no", "false", "off", "0"):
                return False
            raise ValueError(f"{raw!r} is not yes or no")

        def positive(kind):
            def convert(raw):
                value = kind(raw)
                if value <= 0:
                    raise ValueError(f"{raw!r} must be more than zero")
                return value
            return convert

        def steps(raw):
            values = sorted({positive(float)(p) for p in raw.split(",") if p.strip()})
            if not values:
                raise ValueError("no lengths given")
            return [int(v) if v == int(v) else v for v in values]

        self.announce_jumps = get("general", "announce_jumps", yes_no)
        self.announce_file_names = get("general", "announce_file_names", yes_no)
        self.resume_minimum_seconds = get("general", "resume_minimum_minutes", positive(float)) * 60
        self.folder_file_limit = get("general", "folder_file_limit", positive(int))
        self.volume_step = get("general", "volume_step", positive(int))
        self.speed_step = get("general", "speed_step", positive(float))

        # Keyed by the modifier string the window uses: "", "shift", "ctrl", "alt".
        self.jumps = {
            "": get("jumps", "plain", positive(float)),
            "shift": get("jumps", "shift", positive(float)),
            "ctrl": get("jumps", "ctrl", positive(float)),
            "alt": get("jumps", "alt", positive(float)),
        }
        self.adjustable_steps = get("jumps", "adjustable_steps", steps)
        self.adjustable_start = get("jumps", "adjustable_start", positive(float))

        self.hotkeys = {a: get("global_hotkeys", a, parse_hotkey) for a in HOTKEY_ACTIONS}
        self.media_keys = get("global_hotkeys", "media_keys", yes_no)
        # The same hotkeys as text for the key list, e.g. "Ctrl+Alt+Shift+P".
        self.hotkey_text = {
            a: "+".join(part.strip().capitalize() for part in
                        parser.get("global_hotkeys", a, fallback=defaults.get("global_hotkeys", a)).split("+"))
            if self.hotkeys[a] else ""
            for a in HOTKEY_ACTIONS
        }


def load(path):
    """Read settings from path, creating the file with defaults if it is missing."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return Config(f.read())
    except FileNotFoundError:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(DEFAULT_TEXT)
        except OSError:
            log.exception("could not create %s", path)
    except OSError:
        log.exception("could not read %s; using the defaults", path)
    return Config()
