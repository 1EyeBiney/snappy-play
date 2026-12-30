import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snappy import marks  # noqa: E402
from snappy.store import MAX_RESUME_ENTRIES, Store  # noqa: E402

TIMES = [0.0, 120.0, 400.0]


class Marks(unittest.TestCase):
    def test_index_at(self):
        self.assertEqual(marks.index_at(TIMES, 0), 0)
        self.assertEqual(marks.index_at(TIMES, 119.9), 0)
        self.assertEqual(marks.index_at(TIMES, 119.99), 1)  # just short after a seek still counts
        self.assertEqual(marks.index_at(TIMES, 500), 2)
        self.assertEqual(marks.index_at([30.0], 10), -1)
        self.assertEqual(marks.index_at([], 10), -1)

    def test_next_index(self):
        self.assertEqual(marks.next_index(TIMES, 0), 1)
        self.assertEqual(marks.next_index(TIMES, 120), 2)
        self.assertIsNone(marks.next_index(TIMES, 400))
        self.assertIsNone(marks.next_index([], 0))

    def test_previous_goes_to_start_of_current_when_well_into_it(self):
        self.assertEqual(marks.previous_index(TIMES, 150), 1)

    def test_previous_goes_to_one_before_when_just_past_a_point(self):
        self.assertEqual(marks.previous_index(TIMES, 121), 0)
        self.assertEqual(marks.previous_index(TIMES, 120), 0)

    def test_previous_at_the_very_start(self):
        self.assertIsNone(marks.previous_index(TIMES, 1))
        self.assertEqual(marks.previous_index(TIMES, 5), 0)

    def test_nearest(self):
        self.assertEqual(marks.nearest_index(TIMES, 300), 2)
        self.assertEqual(marks.nearest_index(TIMES, 200), 1)
        self.assertIsNone(marks.nearest_index([], 5))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.file = os.path.join(self.folder.name, "sub", "state.json")

    def test_resume_survives_a_restart_and_ignores_case(self):
        Store(self.file).set_resume(r"C:\Audio\Book.mp3", 754.321)
        self.assertEqual(Store(self.file).resume_position(r"c:\audio\book.MP3"), 754.32)

    def test_place_in_a_folder_survives_a_restart_and_can_be_forgotten(self):
        Store(self.file).set_place(r"C:\Books\Dune", r"C:\Books\Dune\ch 37.mp3")
        self.assertEqual(Store(self.file).place(r"c:\books\dune"), r"C:\Books\Dune\ch 37.mp3")
        Store(self.file).set_place(r"C:\Books\Dune", None)
        self.assertIsNone(Store(self.file).place(r"C:\Books\Dune"))

    def test_only_the_newest_places_are_kept(self):
        from snappy.store import MAX_PLACE_ENTRIES
        store = Store(self.file)
        for n in range(MAX_PLACE_ENTRIES + 5):
            store.set_place(rf"C:\f{n}", rf"C:\f{n}\a.mp3")
        self.assertEqual(len(store.places), MAX_PLACE_ENTRIES)
        self.assertIsNone(store.place(r"C:\f0"))
        self.assertIsNotNone(store.place(rf"C:\f{MAX_PLACE_ENTRIES + 4}"))

    def test_resume_can_be_forgotten(self):
        store = Store(self.file)
        store.set_resume(r"C:\a.mp3", 100)
        store.set_resume(r"C:\a.mp3", None)
        self.assertIsNone(Store(self.file).resume_position(r"C:\a.mp3"))

    def test_resume_drops_the_oldest_beyond_the_limit(self):
        store = Store(self.file)
        for i in range(MAX_RESUME_ENTRIES + 2):
            store.resume[f"c:\\f{i}.mp3"] = 1.0  # filled directly to keep the test fast
        store.set_resume(r"C:\newest.mp3", 9)
        self.assertEqual(len(store.resume), MAX_RESUME_ENTRIES)
        self.assertIsNone(store.resume_position(r"C:\f0.mp3"))
        self.assertEqual(store.resume_position(r"C:\newest.mp3"), 9)

    def test_bookmarks_are_sorted_saved_and_deduplicated(self):
        store = Store(self.file)
        self.assertTrue(store.add_bookmark(r"C:\a.mp3", 300))
        self.assertTrue(store.add_bookmark(r"C:\a.mp3", 12.3456))
        self.assertFalse(store.add_bookmark(r"C:\a.mp3", 300.2))
        self.assertEqual(Store(self.file).get_bookmarks(r"C:\A.MP3"), [12.35, 300])

    def test_delete_bookmark(self):
        store = Store(self.file)
        store.add_bookmark(r"C:\a.mp3", 10)
        store.add_bookmark(r"C:\a.mp3", 20)
        store.delete_bookmark(r"C:\a.mp3", 10)
        self.assertEqual(Store(self.file).get_bookmarks(r"C:\a.mp3"), [20])
        store.delete_bookmark(r"C:\a.mp3", 20)
        self.assertEqual(Store(self.file).bookmarks, {})

    def test_a_damaged_file_starts_empty_instead_of_crashing(self):
        os.makedirs(os.path.dirname(self.file))
        with open(self.file, "w") as f:
            f.write("{ not json")
        import logging
        logging.disable(logging.CRITICAL)
        try:
            store = Store(self.file)
        finally:
            logging.disable(logging.NOTSET)
        self.assertEqual(store.resume, {})
        self.assertTrue(store.add_bookmark(r"C:\a.mp3", 1))


if __name__ == "__main__":
    unittest.main()


class RecentAndLastList(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.file = os.path.join(self.folder.name, "sub", "state.json")
        self.store = Store(self.file)

    def test_recent_folders_are_newest_first_without_repeats(self):
        for folder in (r"C:\a", r"C:\b", r"C:\A"):
            self.store.add_recent(folder)
        self.assertEqual(self.store.recent, [r"C:\A", r"C:\b"])

    def test_only_the_last_ten_are_kept_and_they_are_saved(self):
        for n in range(14):
            self.store.add_recent(rf"C:\f{n}")
        self.assertEqual(len(self.store.recent), 10)
        self.assertEqual(Store(self.file).recent[:2], [r"C:\f13", r"C:\f12"])

    def test_a_folder_can_be_taken_out(self):
        self.store.add_recent(r"C:\a")
        self.store.add_recent(r"C:\b")
        self.store.remove_recent(r"C:\B")
        self.assertEqual(Store(self.file).recent, [r"C:\a"])

    def test_the_last_list_comes_back_as_it_was_saved(self):
        files = [r"C:\m\z.mp3", r"C:\m\a.mp3"]
        self.store.save_last_list(files, 1, r"C:\m", True)
        self.assertEqual(Store(self.file).load_last_list(), (files, 1, r"C:\m", True))

    def test_it_is_kept_apart_from_the_everyday_file(self):
        self.store.save_last_list([r"C:\m\z.mp3"], 0, None, False)
        self.assertNotIn("z.mp3", open(self.file).read() if os.path.exists(self.file) else "")
        self.assertTrue(os.path.exists(os.path.join(self.folder.name, "sub", "last_list.json")))

    def test_no_list_an_empty_one_or_a_damaged_file_is_none(self):
        self.assertIsNone(self.store.load_last_list())
        self.store.save_last_list([], 0, None, False)
        self.assertIsNone(self.store.load_last_list())
        with open(self.store.last_list_path, "w") as f:
            f.write("{not json")
        with self.assertLogs("snappy", level="ERROR"):
            self.assertIsNone(self.store.load_last_list())

    def test_a_place_past_the_end_is_brought_back_inside(self):
        self.store.save_last_list([r"C:\m\z.mp3"], 7, None, False)
        self.assertEqual(self.store.load_last_list()[1], 0)
