import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import shutil  # noqa: E402

from snappy import playlist  # noqa: E402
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


class FindAFile(unittest.TestCase):
    def setUp(self):
        self.pl = Playlist()
        self.pl.replace([rf"C:\m\t {n}.mp3" for n in (1, 2, 5, 10, 20)])

    def test_a_file_in_the_list_is_found_whatever_its_case(self):
        self.assertEqual(self.pl.find(r"c:\M\T 10.MP3"), (3, True))

    def test_a_missing_file_gives_the_next_one_in_name_order(self):
        self.assertEqual(self.pl.find(r"C:\m\t 7.mp3"), (3, False))   # between 5 and 10
        self.assertEqual(self.pl.find(r"C:\m\t 0.mp3"), (0, False))

    def test_a_missing_file_past_the_end_gives_the_last(self):
        self.assertEqual(self.pl.find(r"C:\m\t 99.mp3"), (4, False))

    def test_it_is_still_found_after_files_are_added_before_it(self):
        self.pl.replace([rf"C:\m\t {n}.mp3" for n in (1, 2, 3, 4, 5, 6, 10, 20)])
        self.assertEqual(self.pl.find(r"C:\m\t 10.mp3"), (6, True))


class SortByFileName(unittest.TestCase):
    FILES = [r"C:\s\rain\b storm.mp3", r"C:\s\rain\a drizzle.mp3", r"C:\s\wind\c gale.mp3", r"C:\s\wind\a breeze.mp3"]

    def test_default_order_is_folder_by_folder(self):
        pl = Playlist()
        pl.replace(self.FILES)
        self.assertEqual(names(pl), ["a drizzle.mp3", "b storm.mp3", "a breeze.mp3", "c gale.mp3"])

    def test_by_name_ignores_the_folders(self):
        pl = Playlist()
        pl.by_name = True
        pl.replace(self.FILES)
        self.assertEqual(names(pl), ["a breeze.mp3", "a drizzle.mp3", "b storm.mp3", "c gale.mp3"])

    def test_changing_the_order_stays_on_the_current_file(self):
        pl = Playlist()
        pl.replace(self.FILES)
        pl.go_to(2)                       # a breeze
        pl.set_by_name(True)
        self.assertEqual((pl.index, os.path.basename(pl.current)), (0, "a breeze.mp3"))
        pl.set_by_name(False)
        self.assertEqual((pl.index, os.path.basename(pl.current)), (2, "a breeze.mp3"))

    def test_find_follows_the_order_in_use(self):
        pl = Playlist()
        pl.by_name = True
        pl.replace(self.FILES)
        self.assertEqual(pl.find(r"C:\s\rain\b storm.mp3"), (2, True))
        self.assertEqual(pl.find(r"C:\s\zzz\b more.mp3"), (2, False))   # sorts just before "b storm"


class RemoveAndMove(unittest.TestCase):
    def setUp(self):
        self.pl = Playlist()
        self.pl.replace([rf"C:\m\{c}.mp3" for c in "abcde"])
        self.pl.go_to(2)  # c

    def test_removing_an_earlier_file_keeps_the_current_one(self):
        self.assertFalse(self.pl.remove(0))
        self.assertEqual((names(self.pl), os.path.basename(self.pl.current)), (["b.mp3", "c.mp3", "d.mp3", "e.mp3"], "c.mp3"))

    def test_removing_a_later_file_keeps_the_current_one(self):
        self.assertFalse(self.pl.remove(4))
        self.assertEqual(os.path.basename(self.pl.current), "c.mp3")

    def test_removing_the_current_file_moves_to_the_next(self):
        self.assertTrue(self.pl.remove(2))
        self.assertEqual(os.path.basename(self.pl.current), "d.mp3")

    def test_removing_the_current_file_at_the_end_moves_to_the_new_last(self):
        self.pl.go_to(4)
        self.assertTrue(self.pl.remove(4))
        self.assertEqual(os.path.basename(self.pl.current), "d.mp3")

    def test_move_swaps_neighbours_and_follows_the_current_file(self):
        self.assertEqual(self.pl.move(2, -1), 1)
        self.assertEqual((names(self.pl)[:3], self.pl.index), (["a.mp3", "c.mp3", "b.mp3"], 1))
        self.assertEqual(self.pl.move(0, +1), 1)   # a moves down past c, the current file
        self.assertEqual((names(self.pl)[:3], self.pl.index), (["c.mp3", "a.mp3", "b.mp3"], 0))

    def test_move_stops_at_the_ends(self):
        self.assertEqual(self.pl.move(0, -1), 0)
        self.assertEqual(self.pl.move(4, +1), 4)
        self.assertEqual(names(self.pl), ["a.mp3", "b.mp3", "c.mp3", "d.mp3", "e.mp3"])


class PlaylistFiles(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="snappy_pl_")
        self.addCleanup(shutil.rmtree, self.folder, True)
        for name in ("zebra.mp3", "apple.mp3", "mango & lime.mp3"):
            open(os.path.join(self.folder, name), "w").close()
        self.at = lambda name: os.path.join(self.folder, name)

    def test_what_is_written_reads_back_in_the_same_order(self):
        files = [self.at("zebra.mp3"), self.at("apple.mp3"), self.at("mango & lime.mp3")]
        for name in ("list.m3u8", "list.m3u"):
            playlist.write_playlist(self.at(name), files)
            self.assertEqual(playlist.read_playlist(self.at(name)), files)

    def test_names_alone_are_beside_the_playlist_and_notes_and_web_addresses_are_left_out(self):
        with open(self.at("book.m3u"), "w", encoding="utf-8") as f:
            f.write("#EXTM3U\n#EXTINF:12,Zebra\nzebra.mp3\n\nhttp://example.com/stream.mp3\nsub\\apple.mp3\n")
        self.assertEqual(playlist.read_playlist(self.at("book.m3u")),
                         [self.at("zebra.mp3"), os.path.join(self.folder, "sub", "apple.mp3")])

    def test_an_older_playlist_that_is_not_utf8_still_reads(self):
        with open(self.at("old.m3u"), "wb") as f:
            f.write("caf\xe9.mp3\r\n".encode("latin-1"))
        self.assertEqual(len(playlist.read_playlist(self.at("old.m3u"))), 1)

    def test_a_missing_playlist_is_an_empty_list(self):
        self.assertEqual(playlist.read_playlist(self.at("nothing.m3u")), [])

    def test_opening_a_playlist_gives_its_files_that_exist_in_its_order(self):
        playlist.write_playlist(self.at("p.m3u8"), [self.at("zebra.mp3"), self.at("gone.mp3"), self.at("apple.mp3")])
        self.assertEqual(playlist.expand([self.at("p.m3u8")]), [self.at("zebra.mp3"), self.at("apple.mp3")])


class OwnOrder(unittest.TestCase):
    def setUp(self):
        self.files = [rf"C:\m\{c}.mp3" for c in "zebra"]   # z e b r a: not name order
        self.pl = Playlist()
        self.pl.replace(self.files, keep_order=True)

    def test_the_order_given_is_kept(self):
        self.assertEqual(self.pl.items, self.files)

    def test_an_ordinary_list_is_still_sorted(self):
        self.pl.replace(self.files)
        self.assertEqual(names(self.pl), ["a.mp3", "b.mp3", "e.mp3", "r.mp3", "z.mp3"])

    def test_shuffle_off_returns_to_that_order_not_name_order(self):
        self.pl.set_shuffle(True)
        self.assertEqual(self.pl.ordered, self.files)
        self.pl.set_shuffle(False)
        self.assertEqual(self.pl.items, self.files)

    def test_sorting_by_name_leaves_it_alone(self):
        self.pl.set_by_name(True)
        self.assertEqual(self.pl.items, self.files)

    def test_added_files_go_at_the_end(self):
        self.pl.append([r"C:\m\c.mp3"])
        self.assertEqual(self.pl.items, self.files + [r"C:\m\c.mp3"])

    def test_a_removed_file_does_not_come_back_after_shuffling(self):
        self.pl.remove(1)
        self.pl.set_shuffle(True)
        self.pl.set_shuffle(False)
        self.assertEqual(names(self.pl), ["z.mp3", "b.mp3", "r.mp3", "a.mp3"])

    def test_moving_a_file_in_a_sorted_list_makes_the_new_order_its_own(self):
        self.pl.replace(self.files)
        self.pl.move(0, +1)
        self.pl.set_shuffle(True)
        self.pl.set_shuffle(False)
        self.assertEqual(names(self.pl), ["b.mp3", "a.mp3", "e.mp3", "r.mp3", "z.mp3"])

    def test_restore_puts_the_list_back_at_its_file(self):
        pl = Playlist()
        self.assertEqual(pl.restore(self.files, 3), self.files[3])
        self.assertEqual((pl.items, pl.index), (self.files, 3))
        pl.restore(self.files, 99, own_order=False)
        self.assertEqual((pl.index, pl.own_order), (4, None))
