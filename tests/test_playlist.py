import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy.playlist import Playlist, expand, natural_key  # noqa: E402


def names(playlist):
    return [os.path.basename(p) for p in playlist.items]


class NaturalSort(unittest.TestCase):
    def test_numbers_sort_by_value(self):
        files = ["track 10.mp3", "Track 2.mp3", "track 1.mp3", "intro.mp3", "10 last.mp3", "9 first.mp3"]
        self.assertEqual(
            sorted(files, key=natural_key),
            ["9 first.mp3", "10 last.mp3", "intro.mp3", "track 1.mp3", "Track 2.mp3", "track 10.mp3"],
        )


class Expand(unittest.TestCase):
    def test_folder_gives_media_files_including_subfolders(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "sub"))
            for name in ("a.mp3", "notes.txt", "cover.jpg", os.path.join("sub", "b.FLAC")):
                open(os.path.join(root, name), "w").close()
            found = sorted(os.path.relpath(p, root) for p in expand([root]))
            self.assertEqual(found, ["a.mp3", os.path.join("sub", "b.FLAC")])

    def test_named_file_is_kept_whatever_its_extension(self):
        self.assertEqual(expand([r"C:\x\odd.xyz"]), [r"C:\x\odd.xyz"])


class PlaylistMoves(unittest.TestCase):
    def setUp(self):
        self.pl = Playlist()
        self.pl.replace([r"C:\m\t 10.mp3", r"C:\m\t 2.mp3", r"C:\m\t 1.mp3"])

    def test_replace_sorts_and_starts_at_first(self):
        self.assertEqual(names(self.pl), ["t 1.mp3", "t 2.mp3", "t 10.mp3"])
        self.assertEqual(os.path.basename(self.pl.current), "t 1.mp3")
        self.assertEqual(self.pl.place, "1 of 3")

    def test_next_and_previous_stop_at_the_ends(self):
        self.assertIsNone(self.pl.previous())
        self.pl.next()
        self.pl.next()
        self.assertEqual(self.pl.place, "3 of 3")
        self.assertIsNone(self.pl.next())
        self.assertEqual(self.pl.place, "3 of 3")
        self.assertEqual(os.path.basename(self.pl.previous()), "t 2.mp3")

    def test_merge_keeps_current_file_and_sorts(self):
        self.pl.next()  # on "t 2.mp3"
        self.pl.merge([r"C:\m\t 0.mp3", r"C:\m\t 3.mp3", r"c:\M\T 2.MP3"])
        self.assertEqual(names(self.pl), ["t 0.mp3", "t 1.mp3", "t 2.mp3", "t 3.mp3", "t 10.mp3"])
        self.assertEqual(os.path.basename(self.pl.current), "t 2.mp3")

    def test_append_adds_to_the_end_without_duplicates(self):
        added = self.pl.append([r"C:\m\a 2.mp3", r"C:\m\a 1.mp3", r"C:\m\t 1.mp3"])
        self.assertEqual(added, 2)
        self.assertEqual(names(self.pl), ["t 1.mp3", "t 2.mp3", "t 10.mp3", "a 1.mp3", "a 2.mp3"])
        self.assertEqual(self.pl.place, "1 of 5")

    def test_append_to_empty_list_starts_at_first(self):
        pl = Playlist()
        self.assertIsNone(pl.current)
        pl.append([r"C:\m\b.mp3", r"C:\m\a.mp3"])
        self.assertEqual(os.path.basename(pl.current), "a.mp3")


if __name__ == "__main__":
    unittest.main()
