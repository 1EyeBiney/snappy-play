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


class Shuffle(unittest.TestCase):
    def setUp(self):
        self.pl = Playlist()
        self.files = [rf"C:\m\t {n}.mp3" for n in range(1, 41)]
        self.pl.replace(self.files)

    def test_on_keeps_the_current_file_first_and_plays_every_file_once(self):
        self.pl.go_to(6)
        current = self.pl.current
        self.pl.set_shuffle(True)
        self.assertEqual(self.pl.current, current)
        self.assertEqual(self.pl.index, 0)
        self.assertEqual(sorted(self.pl.items), sorted(self.files))
        self.assertNotEqual(self.pl.items, self.files)  # 40 files: the same order by chance is not going to happen
        self.assertEqual(self.pl.place, "1 of 40, shuffled")

    def test_off_returns_to_name_order_on_the_same_file(self):
        self.pl.set_shuffle(True)
        self.pl.go_to(17)
        current = self.pl.current
        self.pl.set_shuffle(False)
        self.assertEqual(self.pl.items, self.files)
        self.assertEqual(self.pl.current, current)
        self.assertNotIn("shuffled", self.pl.place)

    def test_a_new_list_is_shuffled_while_shuffle_is_on(self):
        self.pl.set_shuffle(True)
        self.pl.replace(self.files)
        self.assertEqual(self.pl.index, 0)
        self.assertEqual(sorted(self.pl.items), sorted(self.files))
        self.assertNotEqual(self.pl.items, self.files)

    def test_merged_files_land_after_the_current_file(self):
        self.pl.set_shuffle(True)
        self.pl.go_to(30)
        current = self.pl.current
        self.pl.merge([r"C:\new\a.mp3", r"C:\new\b.mp3", self.files[0]])
        self.assertEqual(self.pl.current, current)
        self.assertEqual(len(self.pl), 42)
        self.assertGreater(self.pl.items.index(r"C:\new\a.mp3"), 30)
        self.assertGreater(self.pl.items.index(r"C:\new\b.mp3"), 30)

    def test_shuffle_with_nothing_loaded_does_no_harm(self):
        empty = Playlist()
        empty.set_shuffle(True)
        self.assertIsNone(empty.current)
        self.assertEqual(empty.index, -1)


class StoppableSearch(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name
        for n in range(5):
            os.makedirs(os.path.join(self.root, f"d{n}"))
            open(os.path.join(self.root, f"d{n}", "a.mp3"), "w").close()

    def tearDown(self):
        self.temp.cleanup()

    def test_has_folder_tells_files_from_folders(self):
        from snappy.playlist import has_folder
        self.assertTrue(has_folder([r"C:\x\a.mp3", self.root]))
        self.assertFalse(has_folder([r"C:\x\a.mp3", os.path.join(self.root, "d0", "a.mp3")]))
        self.assertFalse(has_folder([]))

    def test_a_search_that_is_never_stopped_finds_everything(self):
        self.assertEqual(len(expand([self.root], stop=lambda: False)), 5)

    def test_a_stopped_search_gives_up_and_returns_none(self):
        asked = []

        def stop():
            asked.append(1)
            return len(asked) > 2  # yes from the third folder on
        self.assertIsNone(expand([self.root], stop=stop))
        self.assertEqual(len(asked), 3)  # it did not go on to the remaining folders


class LimitAndProgress(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = self.temp.name
        for n in range(4):
            os.makedirs(os.path.join(self.root, f"d{n}"))
            for m in range(5):
                open(os.path.join(self.root, f"d{n}", f"t{m}.mp3"), "w").close()

    def tearDown(self):
        self.temp.cleanup()

    def test_search_ends_at_the_limit_and_says_so(self):
        from snappy.playlist import Progress
        progress = Progress()
        files = expand([self.root], limit=12, progress=progress)
        self.assertEqual(len(files), 12)
        self.assertTrue(progress.limited)

    def test_exactly_the_limit_is_not_reported_as_cut_short(self):
        from snappy.playlist import Progress
        progress = Progress()
        self.assertEqual(len(expand([self.root], limit=20, progress=progress)), 20)
        self.assertFalse(progress.limited)
        self.assertEqual(progress.count, 20)

    def test_files_named_directly_do_not_count_towards_the_limit(self):
        named = [rf"C:\x\{n}.mp3" for n in range(30)]
        self.assertEqual(len(expand(named, limit=12)), 30)
        self.assertEqual(len(expand(named + [self.root], limit=12)), 42)


class WindowsOwnFolders(unittest.TestCase):
    def test_recycle_bin_and_system_folders_are_not_searched(self):
        with tempfile.TemporaryDirectory() as root:
            for folder in ("$RECYCLE.BIN", os.path.join("$Recycle.Bin", "S-1-5"), "System Volume Information", "Music"):
                os.makedirs(os.path.join(root, folder), exist_ok=True)
                open(os.path.join(root, folder, "$I3CQ28N.mp3"), "w").close()
            found = [os.path.relpath(p, root) for p in expand([root])]
            self.assertEqual(found, [os.path.join("Music", "$I3CQ28N.mp3")])
