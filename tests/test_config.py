import logging
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy import config  # noqa: E402
from snappy.config import MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, Config, parse_hotkey  # noqa: E402


class ParseHotkey(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_hotkey("ctrl+alt+shift+space"), (MOD_CONTROL | MOD_ALT | MOD_SHIFT, 0x20))
        self.assertEqual(parse_hotkey(" Ctrl + Alt + Left "), (MOD_CONTROL | MOD_ALT, 0x25))
        self.assertEqual(parse_hotkey("win+f5"), (MOD_WIN, 0x74))
        self.assertEqual(parse_hotkey("ctrl+shift+p"), (MOD_CONTROL | MOD_SHIFT, ord("P")))
        self.assertEqual(parse_hotkey("alt+7"), (MOD_ALT, ord("7")))

    def test_empty_means_off(self):
        self.assertIsNone(parse_hotkey(""))
        self.assertIsNone(parse_hotkey("   "))

    def test_invalid(self):
        for text in ("space", "ctrl+alt", "ctrl+banana", "ctrl+a+b", "ctrl+;"):
            with self.assertRaises(ValueError, msg=text):
                parse_hotkey(text)


class ConfigValues(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def test_defaults(self):
        c = Config()
        self.assertTrue(c.announce_jumps)
        self.assertTrue(c.announce_file_names)
        self.assertTrue(c.announce_place)
        self.assertTrue(c.remember_place_in_folders)
        self.assertEqual(c.resume_minimum_seconds, 600)
        self.assertEqual(c.folder_file_limit, 10000)
        self.assertEqual(c.jumps, {"": 5, "shift": 1, "ctrl": 30, "alt": 300})
        self.assertEqual(c.adjustable_start, 10)
        self.assertEqual(c.adjustable_steps, [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800])
        self.assertEqual(c.hotkeys["play_pause"], (MOD_CONTROL | MOD_ALT | MOD_SHIFT, ord("P")))
        self.assertIsNone(c.hotkeys["next_file"])
        self.assertTrue(c.media_keys)

    def test_changed_values(self):
        c = Config("[general]\nannounce_jumps = no\n[jumps]\nplain = 3\nadjustable_steps = 20, 4, 0.5\n"
                   "[global_hotkeys]\nplay_pause =\nnext_file = ctrl+alt+n\nmedia_keys = off\n")
        self.assertFalse(c.announce_jumps)
        self.assertEqual(c.jumps[""], 3)
        self.assertEqual(c.jumps["ctrl"], 30)  # untouched values keep their defaults
        self.assertEqual(c.adjustable_steps, [0.5, 4, 20])
        self.assertIsNone(c.hotkeys["play_pause"])
        self.assertEqual(c.hotkeys["next_file"], (MOD_CONTROL | MOD_ALT, ord("N")))
        self.assertFalse(c.media_keys)

    def test_bad_values_fall_back_to_defaults(self):
        c = Config("[general]\nannounce_jumps = maybe\nvolume_step = -3\n[jumps]\nplain = fast\n"
                   "adjustable_steps = ,\n[global_hotkeys]\nplay_pause = space\n")
        self.assertTrue(c.announce_jumps)
        self.assertEqual(c.volume_step, 5)
        self.assertEqual(c.jumps[""], 5)
        self.assertEqual(len(c.adjustable_steps), 11)
        self.assertEqual(c.hotkeys["play_pause"], (MOD_CONTROL | MOD_ALT | MOD_SHIFT, ord("P")))

    def test_garbage_file_gives_defaults(self):
        self.assertEqual(Config("this is not a settings file").jumps[""], 5)

    def test_load_creates_the_file_when_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "config.ini")
            self.assertEqual(config.load(path).jumps[""], 5)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), config.DEFAULT_TEXT)
            with open(path, "w", encoding="utf-8") as f:
                f.write("[jumps]\nplain = 7\n")
            self.assertEqual(config.load(path).jumps[""], 7)


if __name__ == "__main__":
    unittest.main()


class Switches(unittest.TestCase):
    def test_new_settings_default(self):
        c = Config()
        self.assertTrue(c.announce_auto_advance)
        self.assertFalse(c.sort_by_file_name)

    def test_changing_a_value_leaves_the_rest_of_the_file_alone(self):
        from snappy.config import with_setting
        text = "# mine\n[general]\n# a comment\nannounce_jumps = yes\nvolume_step = 7\n\n[jumps]\nplain = 3\n"
        self.assertEqual(with_setting(text, "announce_jumps", "no"),
                         "# mine\n[general]\n# a comment\nannounce_jumps = no\nvolume_step = 7\n\n[jumps]\nplain = 3\n")

    def test_a_setting_missing_from_an_older_file_is_added_under_general(self):
        from snappy.config import with_setting
        text = "[general]\nvolume_step = 7\n\n[jumps]\nplain = 3\n"
        changed = with_setting(text, "sort_by_file_name", "yes")
        self.assertEqual(changed, "[general]\nsort_by_file_name = yes\nvolume_step = 7\n\n[jumps]\nplain = 3\n")
        self.assertTrue(Config(changed).sort_by_file_name)
        self.assertEqual(Config(changed).volume_step, 7)

    def test_switch_saves_to_the_file_and_survives_a_restart(self):
        import tempfile
        from snappy import config
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "config.ini")
            first = config.load(path)          # creates the file with the defaults
            first.switch("announce_auto_advance", False)
            self.assertFalse(first.announce_auto_advance)
            again = config.load(path)
            self.assertFalse(again.announce_auto_advance)
            self.assertTrue(again.announce_jumps)
            self.assertIn("# Snappy Play settings.", open(path, encoding="utf-8").read())

    def test_only_the_menu_switches_can_be_switched(self):
        with self.assertRaises(ValueError):
            Config().switch("volume_step", True)
