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

# Playlist files: a list of files, one to a line, in the order to play them.
PLAYLIST_EXTENSIONS = {".m3u", ".m3u8"}


def is_playlist(path):
    return os.path.splitext(path)[1].lower() in PLAYLIST_EXTENSIONS


def read_playlist(path):
    """The files a playlist names, in its order. Names without a folder are
    taken to be beside the playlist. Web addresses are left out."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return []
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("mbcs", errors="replace")  # an older playlist in the Windows character set
    folder = os.path.dirname(os.path.abspath(path))
    files = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "://" not in line:
            files.append(os.path.normpath(os.path.join(folder, line)))
    return files


def write_playlist(path, files):
    """Save files as a playlist other players can read too."""
    # A .m3u8 file is UTF-8 by definition; a .m3u gets a mark saying it is.
    encoding = "utf-8" if path.lower().endswith(".m3u8") else "utf-8-sig"
    with open(path, "w", encoding=encoding, newline="\r\n") as f:
        f.write("#EXTM3U\n")
        for file in files:
            f.write(file + "\n")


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


def name_key(path):
    """Sort key by file name alone, whatever folder the file is in."""
    return natural_key(os.path.basename(path)), natural_key(path)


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
            files.extend(filter(os.path.isfile, read_playlist(path)) if is_playlist(path) else [path])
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
        self.by_name = False  # one order by file name, instead of folder by folder
        # Set when the order is someone's own: a playlist file, a list put back
        # from last time, or one rearranged by hand. Such a list is never sorted,
        # and this is the order shuffle returns to.
        self.own_order = None

    @property
    def sort_key(self):
        return name_key if self.by_name else natural_key

    def set_by_name(self, on):
        """Change between folder-by-folder order and one order by file name, staying on the current file."""
        self.by_name = on
        if not self.shuffled and self.own_order is None:
            current = self.current
            self.items.sort(key=self.sort_key)
            self.index = self.items.index(current) if current else (0 if self.items else -1)

    def __len__(self):
        return len(self.items)

    @property
    def current(self):
        return self.items[self.index] if 0 <= self.index < len(self.items) else None

    @property
    def place(self):
        """Where we are, e.g. "3 of 12", or "3 of 12, shuffled"."""
        return f"{self.index + 1} of {len(self.items)}" + (", shuffled" if self.shuffled else "")

    def replace(self, paths, keep_order=False):
        """Start a new list at its first file: sorted, in the order given (keep_order),
        or in random order when shuffling."""
        self.items = _unique(paths) if keep_order else sorted(_unique(paths), key=self.sort_key)
        self.own_order = list(self.items) if keep_order else None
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
        elif self.own_order is not None:
            self.items = list(self.own_order)
        else:
            self.items.sort(key=self.sort_key)
        self.index = self.items.index(current) if current else (0 if self.items else -1)

    @property
    def ordered(self):
        """The list as it is when not shuffled."""
        if not self.shuffled:
            return self.items
        return self.own_order if self.own_order is not None else sorted(self.items, key=self.sort_key)

    def restore(self, paths, index, own_order=True):
        """Put back a list exactly as it was left, at the file it was on."""
        self.items = _unique(paths)
        self.own_order = list(self.items) if own_order else None
        self.index = max(0, min(index, len(self.items) - 1)) if self.items else -1
        return self.current

    def merge(self, paths):
        """Add files into sorted order, staying on the current file.

        When shuffling, the new files go at random places after the current one.
        """
        current = self.current
        if self.own_order is not None:
            self.own_order += _unique(paths, self.own_order)
        if self.shuffled:
            for path in _unique(paths, self.items):
                self.items.insert(random.randint(self.index + 1, len(self.items)), path)
            if self.index < 0 and self.items:
                self.index = 0
            return
        if self.own_order is not None:
            self.items += _unique(paths, self.items)  # a list with its own order grows at the end
            if self.index < 0 and self.items:
                self.index = 0
            return
        self.items = sorted(self.items + _unique(paths, self.items), key=self.sort_key)
        self.index = self.items.index(current) if current else (0 if self.items else -1)

    def append(self, paths):
        """Add files, sorted among themselves, to the end. Returns how many were added."""
        new = sorted(_unique(paths, self.items), key=self.sort_key)
        if self.own_order is not None:
            self.own_order += new
        if self.shuffled:
            random.shuffle(new)
        self.items += new
        if self.index < 0 and self.items:
            self.index = 0
        return len(new)

    def find(self, path):
        """Where a file is in the list: (index, True), or (the index of the next
        file in name order, False) if it is not there. The list must be in name order."""
        wanted = os.path.normcase(path)
        for index, item in enumerate(self.items):
            if os.path.normcase(item) == wanted:
                return index, True
        key = self.sort_key(path)
        for index, item in enumerate(self.items):
            if self.sort_key(item) > key:
                return index, False
        return max(len(self.items) - 1, 0), False

    def remove(self, index):
        """Take a file out of the list. True if it was the current one; the file
        after it, or failing that the last, is then the current one."""
        was_current = index == self.index
        if self.own_order is not None:
            self.own_order.remove(self.items[index])
        del self.items[index]
        if index < self.index:
            self.index -= 1
        elif was_current:
            self.index = min(self.index, len(self.items) - 1)
        return was_current

    def move(self, index, by):
        """Move a file up (-1) or down (+1) the list. Returns where it is now."""
        to = index + by
        if not 0 <= to < len(self.items):
            return index
        self.items[index], self.items[to] = self.items[to], self.items[index]
        if self.index == index:
            self.index = to
        elif self.index == to:
            self.index = index
        if not self.shuffled:
            self.own_order = list(self.items)  # rearranged by hand: this is the order now
        return to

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
