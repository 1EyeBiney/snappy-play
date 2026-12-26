import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy import display  # noqa: E402
from snappy.words import clock_time  # noqa: E402


def view(**changes):
    base = dict(name="a.mp3", place="", chapter="", position=30.0, duration=120.0, playing=True, ended=False,
                volume=100, speed=1.0, jump=10, loop=None, chapters=(), bookmarks=(), message="")
    base.update(changes)
    return display.View(**base)


class ClockTime(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(clock_time(0), "0:00")
        self.assertEqual(clock_time(65.9), "1:05")
        self.assertEqual(clock_time(49.98), "0:50")
        self.assertEqual(clock_time(3725), "1:02:05")


class Layout(unittest.TestCase):
    def test_rows_run_top_to_bottom_without_overlap(self):
        for scale in (1.0, 1.4, 1.9, 2.85):
            p = display.layout(int(display.WIDTH * scale), scale)
            rows = [p[n] for n in ("title", "sub", "bar", "times", "buttons", "status")]
            for above, below in zip(rows, rows[1:]):
                self.assertLessEqual(above[3], below[1])
            self.assertGreater(p["height"], rows[-1][3])

    def test_buttons_are_side_by_side_inside_the_window(self):
        p = display.layout(560, 1.0)
        self.assertLess(p["previous"][2], p["play"][0])
        self.assertLess(p["play"][2], p["next"][0])
        self.assertGreaterEqual(p["previous"][0], 0)
        self.assertLessEqual(p["next"][2], 560)

    def test_bigger_text_needs_a_taller_window(self):
        self.assertGreater(display.layout(1064, 1.9)["height"], display.layout(560, 1.0)["height"])


class Bar(unittest.TestCase):
    BAR = (100, 0, 300, 20)

    def test_time_to_x(self):
        self.assertEqual(display.bar_x(self.BAR, 0, 100), 100)
        self.assertEqual(display.bar_x(self.BAR, 50, 100), 200)
        self.assertEqual(display.bar_x(self.BAR, 500, 100), 300)
        self.assertEqual(display.bar_x(self.BAR, 5, None), 100)

    def test_x_to_time(self):
        self.assertEqual(display.bar_seconds(self.BAR, 200, 100), 50)
        self.assertEqual(display.bar_seconds(self.BAR, 0, 100), 0)
        self.assertEqual(display.bar_seconds(self.BAR, 999, 100), 100)
        self.assertEqual(display.bar_seconds(self.BAR, 200, None), 0)


class Hit(unittest.TestCase):
    def test_what_is_under_the_mouse(self):
        p = display.layout(560, 1.0)
        middle = lambda name: ((p[name][0] + p[name][2]) // 2, (p[name][1] + p[name][3]) // 2)
        for name in ("previous", "play", "next", "bar"):
            self.assertEqual(display.hit(p, *middle(name), 1.0), name)
        self.assertEqual(display.hit(p, p["bar"][0] + 50, p["bar"][1] - 6, 1.0), "bar")   # just above still counts
        self.assertIsNone(display.hit(p, *middle("title"), 1.0))
        self.assertIsNone(display.hit(p, 5, p["buttons"][1] + 5, 1.0))


class Text(unittest.TestCase):
    def test_status(self):
        self.assertEqual(display.status_text(view()).split("   ·   "),
                         ["Playing", "Volume 100%", "Speed 1x", "Jump 0:10"])
        self.assertIn("Paused", display.status_text(view(playing=False)))
        self.assertIn("End of file", display.status_text(view(playing=False, ended=True)))
        self.assertIn("Speed 1.25x", display.status_text(view(speed=1.25)))
        self.assertIn("Loop 0:10 to 0:20", display.status_text(view(loop=(10, 20))))
        self.assertEqual(display.status_text(view(message="No file.")), "No file.")

    def test_times(self):
        self.assertEqual(display.times_text(view()), ("0:30", "-1:30   /   2:00"))
        self.assertEqual(display.times_text(view(position=None, duration=None)), ("", ""))
        self.assertEqual(display.times_text(view(position=0.25, duration=20.0)), ("0:00", "-0:20   /   0:20"))


if __name__ == "__main__":
    unittest.main()
