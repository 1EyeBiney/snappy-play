"""Thin wrapper around mpv."""
import os

from . import BIN

# python-mpv looks for libmpv-2.dll on PATH at import time.
os.environ["PATH"] = BIN + os.pathsep + os.environ.get("PATH", "")

import mpv  # noqa: E402


class Player:
    def __init__(self):
        # keep_open: at the end of a file mpv pauses there instead of unloading,
        # so jumping back from the end still works.
        self.mpv = mpv.MPV(video=False, audio_display=False, keep_open="yes")
        self._end_callback = None
        self._load_count = 0
        self._loads = {}

    def load(self, path, start=None, paused=False):
        """Play a file, optionally starting at a position in seconds, or load it paused."""
        # mpv numbers each loaded file 1, 2, 3...; remembering which path got
        # which number lets a later failure report say which file it was.
        self._load_count += 1
        self._loads[self._load_count] = path
        self._loads.pop(self._load_count - 20, None)
        self.mpv.pause = paused
        self.clear_loop()
        if start:
            self.mpv.loadfile(path, start=f"{start:.3f}")
        else:
            self.mpv.play(path)

    @property
    def path(self):
        """The file mpv actually has open right now, or None."""
        return self.mpv.path

    @property
    def chapters(self):
        """The file's chapters as a list of (start seconds, title)."""
        return [(c.get("time", 0.0), c.get("title") or "") for c in self.mpv.chapter_list or []]

    def set_loop(self, start, end):
        self.mpv.ab_loop_a = start
        self.mpv.ab_loop_b = end

    def clear_loop(self):
        self.mpv.ab_loop_a = "no"
        self.mpv.ab_loop_b = "no"

    @property
    def at_end(self):
        return bool(self.mpv.eof_reached)

    @property
    def paused(self):
        return bool(self.mpv.pause)

    @property
    def position(self):
        return self.mpv.time_pos

    @property
    def duration(self):
        return self.mpv.duration

    def toggle_pause(self):
        if self.at_end:
            # Space at the end of the file plays it again from the start.
            self.mpv.command_async("seek", 0, "absolute+exact")
            self.mpv.pause = False
        else:
            self.mpv.pause = not self.mpv.pause

    def jump(self, seconds):
        """Jump by a number of seconds; negative jumps back."""
        was_at_end = self.at_end
        position, duration = self.position, self.duration
        self.mpv.command_async("seek", seconds, "relative+exact")
        if was_at_end and seconds < 0:
            # mpv paused itself on reaching the end; jumping back resumes.
            self.mpv.pause = False
        elif (self.paused and not was_at_end and self._end_callback
                and position is not None and duration is not None
                and position + seconds >= duration):
            # mpv does not report reaching the end while paused, so report it here.
            self._end_callback(True)

    def seek_to(self, seconds):
        # mpv reads a negative absolute time as "from the end"; an MP3's first
        # chapter can start a few hundredths before zero, so clamp.
        self._seek_absolute(max(0.0, seconds), "absolute+exact")

    def seek_percent(self, percent):
        self._seek_absolute(percent, "absolute-percent+exact")

    def _seek_absolute(self, value, mode):
        resume = self.at_end
        self.mpv.command_async("seek", value, mode)
        if resume:
            self.mpv.pause = False

    @property
    def volume(self):
        return round(self.mpv.volume)

    def change_volume(self, delta):
        self.mpv.volume = max(0, min(100, self.volume + delta))
        return self.volume

    @property
    def speed(self):
        return self.mpv.speed

    def change_speed(self, delta):
        # mpv keeps the pitch constant when the speed changes.
        self.mpv.speed = max(0.3, min(3.0, round(self.speed + delta, 2)))
        return self.speed

    def reset_speed(self):
        self.mpv.speed = 1.0

    def on_end(self, callback):
        """Call callback(while_paused) when the end of the file is reached.

        while_paused is True when a jump made while paused landed on the end,
        and False when playback ran (or jumped) into the end while playing.
        The callback may run on mpv's own thread, not the window's.
        """
        self._end_callback = callback

        def handler(_name, reached):
            if reached:
                callback(False)
        self.mpv.observe_property("eof-reached", handler)

    def on_load_failed(self, callback):
        """Call callback(path) when a file cannot be opened or played.

        The callback runs on mpv's own thread, not the window's.
        """
        def handler(event):
            data = event.data
            if getattr(data, "reason", None) == mpv.MpvEventEndFile.ERROR:
                path = self._loads.get(data.playlist_entry_id)
                if path:
                    callback(path)
        self.mpv.event_callback("end-file")(handler)

    def close(self):
        self.mpv.terminate()
