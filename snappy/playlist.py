"""The list of files being played."""
import os
import random
import re

# Used only when expanding a folder. A file opened by name is always tried.
MEDIA_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".m4b", ".aac",
    ".wma", ".aif", ".aiff", ".ape", ".wv", ".mka", ".ac3", ".dts", ".amr",
    ".mid", ".midi", ".mp2", ".caf", ".au", ".tta", ".spx",
    ".mp4", ".m4v", ".mkv", ".webm", ".mov", ".avi", ".wmv", ".flv", ".mpg",
    ".mpeg", ".ts", ".3gp", ".ogv",
}

# Windows' own folders, found at the top of every drive. What is in them is
# not for playing: the Recycle Bin keeps a small record file beside each
# deleted file, with the deleted file's extension but no sound in it.
SKIPPED_FOLDERS = {"$recycle.bin", "system volume information"}

_DIGITS = re.compile(r"(\d+)")


def natural_key(path):
    """Sort key that puts "track 2" before "track 10", ignoring case."""
    parts = _DIGITS.split(os.path.normcase(path))
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts]


def has_folder(paths):
    """True if expanding these means searching a folder, which can take a while."""
    return any(os.path.isdir(path) for path in paths)


class Progress:
    """How a folder search is going, for whoever is waiting on it."""
    def __init__(self):
        self.count = 0        # files found so far
        self.limited = False  # the search stopped at the limit; there were more


def expand(paths, stop=None, limit=None, progress=None):
    """Turn files and folders into a flat list of files.

    Folders are searched, including subfolders, for media files. A big folder
    tree takes a while, so:
    - stop() is asked between folders; once it says yes, the search is given
      up and None is returned;
    - with a limit, the search ends once folders have given that many files,
      and progress.limited says so;
    - progress.count is kept up to date as the search goes.
    Files named directly are always kept and do not count towards the limit.
    """
    progress = progress or Progress()
    files, from_folders = [], 0
    for path in paths:
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            files.append(path)
            progress.count = len(files)
            continue
        for folder, dirs, names in os.walk(path):
            if stop and stop():
                return None
            dirs[:] = [d for d in dirs if d.lower() not in SKIPPED_FOLDERS]  # os.walk will not go into these
            for name in sorted(names, key=natural_key):
                if os.path.splitext(name)[1].lower() in MEDIA_EXTENSIONS:
                    if limit and from_folders >= limit:
                        progress.limited = True
                        return files
                    files.append(os.path.join(folder, name))
                    from_folders += 1
            progress.count = len(files)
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
        self.shuffled = False

    def __len__(self):
        return len(self.items)

    @property
    def current(self):
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    @property
    def place(self):
        """Where we are, e.g. "3 of 12", or "3 of 12, shuffled"."""
        return f"{self.index + 1} of {len(self.items)}" + (", shuffled" if self.shuffled else "")

    def replace(self, paths):
        """Start a new list at its first file: sorted, or in random order when shuffling."""
        self.items = sorted(_unique(paths), key=natural_key)
        if self.shuffled:
            random.shuffle(self.items)
        self.index = 0 if self.items else -1
        return self.current

    def set_shuffle(self, on):
        """Turn shuffle on or off, staying on the current file.

        On: the current file becomes the first, and every other file follows
        in random order, so the whole list is still played once.
        Off: back to name order.
        """
        current = self.current
        self.shuffled = on
        if on:
            rest = [p for p in self.items if p != current]
            random.shuffle(rest)
            self.items = ([current] if current else []) + rest
        else:
            self.items.sort(key=natural_key)
        self.index = self.items.index(current) if current else (0 if self.items else -1)

    def merge(self, paths):
        """Add files into sorted order, staying on the current file.

        When shuffling, the new files go at random places after the current one.
        """
        current = self.current
        if self.shuffled:
            for path in _unique(paths, self.items):
                self.items.insert(random.randint(self.index + 1, len(self.items)), path)
            if self.index < 0 and self.items:
                self.index = 0
            return
        self.items = sorted(self.items + _unique(paths, self.items), key=natural_key)
        self.index = self.items.index(current) if current else (0 if self.items else -1)

    def append(self, paths):
        """Add files, sorted among themselves, to the end. Returns how many were added."""
        new = sorted(_unique(paths, self.items), key=natural_key)
        if self.shuffled:
            random.shuffle(new)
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
