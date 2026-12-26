"""Saved data: resume positions and bookmarks, kept in one small JSON file."""
import json
import logging
import os

from . import APP_NAME

log = logging.getLogger(__name__)

MAX_RESUME_ENTRIES = 500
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
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.resume = dict(data.get("resume", {}))
            self.bookmarks = {k: sorted(v) for k, v in data.get("bookmarks", {}).items()}
            self.view = dict(data.get("view", {}))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError):
            log.exception("could not read %s; starting with nothing saved", self.path)

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            temp = self.path + ".tmp"
            with open(temp, "w", encoding="utf-8") as f:
                json.dump({"resume": self.resume, "bookmarks": self.bookmarks, "view": self.view}, f, indent=1)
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
