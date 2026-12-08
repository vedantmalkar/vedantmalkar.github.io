from pathlib import Path
import shutil
import tempfile
import unittest

from build import ROOT, build, read_entries


class NotebookBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "notebook").mkdir()
        (self.root / "scripts").mkdir()
        for name in ("index.html", "notebook/style.css", "scripts/thought.html"):
            shutil.copy2(ROOT / name, self.root / name)
        self.output = self.root / "_site"

    def note(self, name, text="a thought"):
        path = self.root / "notebook" / name
        path.write_text(text)
        return path

    def test_new_file_creates_page_and_link_and_deletion_removes_both(self):
        self.note("6.12.26_12:00_am.txt")
        new = self.note("7.12.26_10:00_pm.txt", "a <script>alert('x')</script> & a thought\n\nsecond paragraph")
        self.assertEqual(build(self.root, self.output), 2)
        home = (self.output / "index.html").read_text()
        self.assertLess(home.index("2026-12-07-2200.html"), home.index("2026-12-06-0000.html"))
        page = self.output / "notebook/2026-12-07-2200.html"
        content = page.read_text()
        self.assertIn('datetime="2026-12-07T22:00"', content)
        self.assertIn("&lt;script&gt;", content)
        self.assertNotIn("<script>", content)
        self.assertIn("<p>second paragraph</p>", content)
        self.assertIn('../index.html#notebook', content)
        new.unlink()
        build(self.root, self.output)
        self.assertFalse(page.exists())
        self.assertNotIn("2026-12-07-2200.html", (self.output / "index.html").read_text())

    def test_day_month_order_and_noon(self):
        self.note("7.12.26_12-00_pm.txt")
        date = read_entries(self.root)[0][0]
        self.assertEqual((date.month, date.day, date.hour), (12, 7, 12))

    def test_invalid_dates_names_empty_notes_and_duplicates(self):
        for name, text in [("31.2.26_10:00_pm.txt", "x"), ("7.12.26_00:00_am.txt", "x"), ("note.txt", "x"), ("7.12.26_10:00_pm.txt", " ")]:
            with self.subTest(name=name):
                path = self.note(name, text)
                with self.assertRaises(ValueError):
                    build(self.root, self.output)
                path.unlink()
        self.note("7.12.26_10:00_pm.txt")
        self.note("07.12.26_10-00_PM.txt")
        with self.assertRaisesRegex(ValueError, "same date and time"):
            build(self.root, self.output)

    def test_empty_notebook(self):
        build(self.root, self.output)
        self.assertIn("nothing here yet.", (self.output / "index.html").read_text())

    def test_build_without_html_comments(self):
        import re
        source = self.root / "index.html"
        source.write_text(re.sub(r"<!--.*?-->", "", source.read_text(), flags=re.S))
        self.note("7.12.26_10:00_pm.txt", "a thought without comments")
        build(self.root, self.output)
        self.assertIn("2026-12-07-2200.html", (self.output / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
