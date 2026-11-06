"""The list of files being played."""
import os
import re

# Used only when expanding a folder. A file opened by name is always tried.
MEDIA_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".m4b", ".aac",
    ".wma", ".aif", ".aiff", ".ape", ".wv", ".mka", ".ac3", ".dts", ".amr",
    ".mid", ".midi", ".mp2", ".caf", ".au", ".tta", ".spx",
    ".mp4", ".m4v", ".mkv", ".webm", ".mov", ".avi", ".wmv", ".flv", ".mpg",
    ".mpeg", ".ts", ".3gp", ".ogv",
}

_DIGITS = re.compile(r"(\d+)")


def natural_key(path):
    """Sort key that puts "track 2" before "track 10", ignoring case."""
    parts = _DIGITS.split(os.path.normcase(path))
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts]


def expand(paths):
    """Turn files and folders into a flat list of files.

    Folders are searched, including subfolders, for media files.
    """
    files = []
    for path in paths:
        path = os.path.abspath(path)
        if os.path.isdir(path):
            for folder, _dirs, names in os.walk(path):
                for name in names:
                    if os.path.splitext(name)[1].lower() in MEDIA_EXTENSIONS:
                        files.append(os.path.join(folder, name))
        else:
            files.append(path)
    return files


def _unique(paths, already=()):
    seen = {os.path.normcase(p) for p in already}
    result = []
    for path in paths:
        key = os.path.normcase(path)
        if key not in seen:
            seen.add(key)
            result.append(path)
    return result


class Playlist:
    def __init__(self):
        self.items = []
        self.index = -1

    def __len__(self):
        return len(self.items)

    @property
    def current(self):
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    @property
    def place(self):
        """Where we are, e.g. "3 of 12"."""
        return f"{self.index + 1} of {len(self.items)}"

    def replace(self, paths):
        """Start a new sorted list at its first file."""
        self.items = sorted(_unique(paths), key=natural_key)
        self.index = 0 if self.items else -1
        return self.current

    def merge(self, paths):
        """Add files into sorted order, staying on the current file."""
        current = self.current
        self.items = sorted(self.items + _unique(paths, self.items), key=natural_key)
        self.index = self.items.index(current) if current else (0 if self.items else -1)

    def append(self, paths):
        """Add files, sorted among themselves, to the end. Returns how many were added."""
        new = sorted(_unique(paths, self.items), key=natural_key)
        self.items += new
        if self.index < 0 and self.items:
            self.index = 0
        return len(new)

    def go_to(self, index):
        self.index = index
        return self.current

    def next(self):
        """Move to the next file and return it, or None at the end."""
        if self.index + 1 < len(self.items):
            self.index += 1
            return self.current
        return None

    def previous(self):
        """Move to the previous file and return it, or None at the start."""
        if self.index > 0:
            self.index -= 1
            return self.current
        return None
