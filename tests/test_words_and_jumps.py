import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy.jumps import STEPS, AdjustableJump  # noqa: E402
from snappy.words import spoken_jump, spoken_speed, spoken_time  # noqa: E402


class SpokenTime(unittest.TestCase):
    def test_values(self):
        cases = {
            0: "0 seconds",
            0.9: "0 seconds",
            1: "1 second",
            59.9: "59 seconds",
            49.975: "50 seconds",
            60: "1 minute",
            65.9: "1 minute 5 seconds",
            121: "2 minutes 1 second",
            3600: "1 hour",
            3605: "1 hour 5 seconds",
            7384: "2 hours 3 minutes 4 seconds",
            -3: "0 seconds",
        }
        for seconds, expected in cases.items():
            self.assertEqual(spoken_time(seconds), expected, seconds)


class SpokenJump(unittest.TestCase):
    def test_values(self):
        cases = {
            1: "1", 5: "5", 15: "15", 30: "30", -5: "5",
            60: "1 minute", 120: "2 minutes", -300: "5 minutes",
            1800: "30 minutes", 90: "1 minute 30",
        }
        for seconds, expected in cases.items():
            self.assertEqual(spoken_jump(seconds), expected, seconds)


class SpokenSpeed(unittest.TestCase):
    def test_values(self):
        self.assertEqual(spoken_speed(1.0), "normal speed")
        self.assertEqual(spoken_speed(1.1), "1.1 times")
        self.assertEqual(spoken_speed(0.5), "0.5 times")
        self.assertEqual(spoken_speed(2.0), "2 times")
        self.assertEqual(spoken_speed(1.25), "1.25 times")


class Adjustable(unittest.TestCase):
    def test_starts_at_ten_seconds(self):
        self.assertEqual(AdjustableJump().seconds, 10)

    def test_steps_up_and_down(self):
        jump = AdjustableJump()
        self.assertEqual(jump.step(+1), 15)
        self.assertEqual(jump.step(+1), 30)
        self.assertEqual(jump.step(+1), 60)
        self.assertEqual(jump.step(-1), 30)

    def test_stops_at_the_ends(self):
        jump = AdjustableJump()
        for _ in range(50):
            jump.step(-1)
        self.assertEqual(jump.seconds, STEPS[0])
        for _ in range(50):
            jump.step(+1)
        self.assertEqual(jump.seconds, STEPS[-1])

    def test_unknown_start_falls_back_to_shortest(self):
        self.assertEqual(AdjustableJump(start=7).seconds, 1)


if __name__ == "__main__":
    unittest.main()
