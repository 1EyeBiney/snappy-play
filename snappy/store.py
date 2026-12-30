"""Saved data: resume positions, bookmarks and places in folders, kept in one small JSON file."""
import json
import logging
import os

from . import APP_NAME

log = logging.getLogger(__name__)

MAX_RESUME_ENTRIES = 500
MAX_PLACE_ENTRIES = 200
MAX_RECENT_FOLDERS = 10
BOOKMARK_MIN_GAP = 0.5  # a bookmark this close to another counts as the same one


def data_folder():
    return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)


def _key(path):
    return os.path.normcase(os.path.abspath(path))


class Store:
    def __init__(self, path=None):
        self.path = path or os.path.join(data_folder(), "state.json")
        self.resume = {}
        self.bookmarks = {}
        self.view = {}  # how the window looks: theme and text size
        self.places = {}  # folder -> the file last played in it
        self.recent = []  # folders opened lately, newest first
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.resume = dict(data.get("resume", {}))
            self.bookmarks = {k: sorted(v) for k, v in data.get("bookmarks", {}).items()}
            self.view = dict(data.get("view", {}))
            self.places = dict(data.get("places", {}))
            self.recent = [str(folder) for folder in data.get("recent", [])][:MAX_RECENT_FOLDERS]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError):
            log.exception("could not read %s; starting with nothing saved", self.path)

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            temp = self.path + ".tmp"
            with open(temp, "w", encoding="utf-8") as f:
                json.dump({"resume": self.resume, "bookmarks": self.bookmarks, "view": self.view,
                           "places": self.places, "recent": self.recent}, f, indent=1)
            os.replace(temp, self.path)
        except OSError:
            log.exception("could not save %s", self.path)

    # ----- how the window looks -----

    def set_view(self, name, value):
        if self.view.get(name) != value:
            self.view[name] = value
            self._save()

    # ----- resume -----

    def resume_position(self, path):
        return self.resume.get(_key(path))

    def set_resume(self, path, seconds):
        """Remember a position for a file, or forget it if seconds is None."""
        key = _key(path)
        if seconds is None:
            if key not in self.resume:
                return
            del self.resume[key]
        else:
            self.resume.pop(key, None)  # re-adding moves it to the newest end
            self.resume[key] = round(seconds, 2)
            while len(self.resume) > MAX_RESUME_ENTRIES:
                del self.resume[next(iter(self.resume))]  # drop the oldest
        self._save()

    # ----- the place in a folder -----

    def place(self, folder):
        """The file last played in this folder, or None."""
        return self.places.get(_key(folder))

    def set_place(self, folder, path):
        """Remember the file reached in a folder, or forget it if path is None."""
        key = _key(folder)
        if self.places.get(key) == path:
            return
        self.places.pop(key, None)  # re-adding moves it to the newest end
        if path is not None:
            self.places[key] = path
            while len(self.places) > MAX_PLACE_ENTRIES:
                del self.places[next(iter(self.places))]  # drop the oldest
        self._save()

    # ----- recent folders -----

    def add_recent(self, folder):
        """Put a folder at the top of the recent ones."""
        if self.recent[:1] == [folder]:
            return
        self.recent = [folder] + [f for f in self.recent if _key(f) != _key(folder)]
        del self.recent[MAX_RECENT_FOLDERS:]
        self._save()

    def remove_recent(self, folder):
        self.recent = [f for f in self.recent if _key(f) != _key(folder)]
        self._save()

    # ----- the list from last time -----
    # Kept in a file of its own, read only when Snappy Play starts without a
    # file. Opening a file never touches it, however long the list was.

    @property
    def last_list_path(self):
        return os.path.join(os.path.dirname(self.path), "last_list.json")

    def save_last_list(self, files, index, folder, own_order):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            temp = self.last_list_path + ".tmp"
            with open(temp, "w", encoding="utf-8") as f:
                json.dump({"files": files, "index": index, "folder": folder, "own_order": own_order}, f)
            os.replace(temp, self.last_list_path)
        except OSError:
            log.exception("could not save %s", self.last_list_path)

    def load_last_list(self):
        """(files, index, folder, own_order) from last time, or None."""
        try:
            with open(self.last_list_path, encoding="utf-8") as f:
                data = json.load(f)
            files = [str(path) for path in data["files"]]
            if not files:
                return None
            folder = data.get("folder")
            index = max(0, min(int(data.get("index", 0)), len(files) - 1))
            return files, index, folder if isinstance(folder, str) else None, bool(data.get("own_order"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            log.exception("could not read %s", self.last_list_path)
            return None

    # ----- bookmarks -----

    def get_bookmarks(self, path):
        return list(self.bookmarks.get(_key(path), []))

    def add_bookmark(self, path, seconds):
        """Add a bookmark. Returns False if there is already one at that spot."""
        marks = self.bookmarks.setdefault(_key(path), [])
        if any(abs(m - seconds) < BOOKMARK_MIN_GAP for m in marks):
            return False
        marks.append(round(seconds, 2))
        marks.sort()
        self._save()
        return True

    def delete_bookmark(self, path, seconds):
        """Delete the bookmark at exactly this saved time."""
        key = _key(path)
        marks = self.bookmarks.get(key, [])
        if seconds in marks:
            marks.remove(seconds)
            if not marks:
                del self.bookmarks[key]
            self._save()
