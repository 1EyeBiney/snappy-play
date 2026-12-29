import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy import config, menus, window  # noqa: E402


class Menus(unittest.TestCase):
    def setUp(self):
        self.config = config.Config()
        self.spec = menus.menu_spec(self.config)

    def test_every_menu_item_has_a_command(self):
        app = mock.MagicMock()
        app.config = self.config
        commands = window.App._build_commands(app)
        wanted = {item[2] for _, items in self.spec for item in items if item}
        self.assertEqual(wanted - set(commands), set())
        self.assertEqual(set(commands) - wanted, set())

    def test_action_names_are_not_repeated(self):
        names = [item[2] for _, items in self.spec for item in items if item]
        self.assertEqual(len(names), len(set(names)))

    def test_access_keys_are_unique_within_each_menu(self):
        titles = [title for title, _ in self.spec]
        for labels in [titles] + [[item[0] for item in items if item] for _, items in self.spec]:
            letters = [label[label.index("&") + 1].lower() for label in labels if "&" in label]
            self.assertEqual(len(letters), len(set(letters)), labels)

    def test_jump_lengths_come_from_the_settings(self):
        labels = [item[0] for item in dict(self.spec)["&Playback"] if item]
        self.assertIn("Back 5 seconds", labels)
        self.assertIn("Forward 5 minutes", labels)

    def test_open_dialog_results(self):
        self.assertEqual(menus.split_open_result(""), [])
        self.assertEqual(menus.split_open_result("C:\\a\\b.mp3"), ["C:\\a\\b.mp3"])
        self.assertEqual(menus.split_open_result("C:\\a\0b.mp3\0c.mp3"), ["C:\\a\\b.mp3", "C:\\a\\c.mp3"])

    def test_key_list_mentions_the_global_hotkeys(self):
        text = menus.help_text(self.config)
        self.assertIn("Ctrl+Alt+Shift+P: play or pause.", text)
        self.assertIn("Left, Right: 5 seconds.", text)
        self.assertIn("Question mark", text)

    def test_spoken_summary_points_to_the_full_list(self):
        self.assertIn("F1", menus.SPOKEN_KEYS)
        self.assertIn("Alt", menus.SPOKEN_KEYS)
        self.assertTrue(menus.KEYS_URL.startswith("https://github.com/1EyeBiney/snappy-play"))


if __name__ == "__main__":
    unittest.main()
