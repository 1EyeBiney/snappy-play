import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy.filelist import find_by_typing  # noqa: E402

NAMES = ["birds.mp3", "gate.mp3", "generator.mp3", "gentle rain.mp3", "goose.mp3", "rain.mp3"]


class Typing(unittest.TestCase):
    def test_one_letter_goes_to_the_next_name_starting_with_it(self):
        self.assertEqual(find_by_typing(NAMES, "g", 0), 1)
        self.assertEqual(find_by_typing(NAMES, "g", 1), 2)

    def test_the_same_letter_again_steps_on_and_wraps_round(self):
        self.assertEqual(find_by_typing(NAMES, "gg", 4), 1)

    def test_several_letters_are_the_start_of_a_name(self):
        self.assertEqual(find_by_typing(NAMES, "gen", 0), 2)
        self.assertEqual(find_by_typing(NAMES, "gent", 2), 3)

    def test_typing_more_stays_on_a_name_that_still_matches(self):
        self.assertEqual(find_by_typing(NAMES, "ge", 2), 2)

    def test_several_letters_find_the_first_such_name_from_anywhere(self):
        self.assertEqual(find_by_typing(NAMES, "bi", 4), 0)
        self.assertEqual(find_by_typing(NAMES, "gen", 3), 2)   # on "gentle rain": still the first "gen"
        self.assertEqual(find_by_typing(NAMES, "gentle r", 0), 3)

    def test_nothing_matching_gives_none(self):
        self.assertIsNone(find_by_typing(NAMES, "x", 0))
        self.assertIsNone(find_by_typing(NAMES, "gez", 0))
        self.assertIsNone(find_by_typing([], "g", 0))


if __name__ == "__main__":
    unittest.main()
