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

    def test_doom_theme_only_applies_to_selected_note(self):
        shutil.copy2(ROOT / "notebook/themes.json", self.root / "notebook/themes.json")
        shutil.copytree(ROOT / "notebook/assets", self.root / "notebook/assets")
        self.note("15.12.26_10:31_pm.txt", "ALL CAPS\n\n- MFDOOM")
        self.note("14.12.26_10:31_pm.txt", "also thinking about MFDOOM")
        build(self.root, self.output)
        special = (self.output / "notebook/2026-12-15-2231.html").read_text()
        ordinary = (self.output / "notebook/2026-12-14-2231.html").read_text()
        self.assertIn('<body class="doom">', special)
        self.assertIn('href="assets/doom.css"', special)
        self.assertIn('src="assets/doom-player.js"', special)
        self.assertIn('class="doom-backdrop" aria-hidden="true"', special)
        self.assertIn('class="doom-mask"', special)
        self.assertIn('<p>ALL CAPS</p>', special)
        self.assertNotIn('class="doom"', ordinary)
        self.assertNotIn('doom-mask', ordinary)
        self.assertNotIn('assets/doom.css', ordinary)
        self.assertNotIn('assets/doom-player.js', ordinary)
        self.assertNotIn('{{', ordinary)
        self.assertTrue((self.output / "notebook/assets/doom-mask.svg").exists())
        self.assertTrue((self.output / "notebook/assets/all-caps.m4a").exists())
        homepage = (self.output / "index.html").read_text()
        self.assertEqual(homepage.count(' data-doom-entry'), 1)
        self.assertIn('src="notebook/assets/doom-player.js"', homepage)

    def test_sunrise_theme_has_no_doom_player(self):
        shutil.copy2(ROOT / "notebook/themes.json", self.root / "notebook/themes.json")
        shutil.copytree(ROOT / "notebook/assets", self.root / "notebook/assets")
        self.note("14.12.26_12:34_pm.txt", "the world getting its light back")
        build(self.root, self.output)
        page = (self.output / "notebook/2026-12-14-1234.html").read_text()
        self.assertIn('<body class="sunrise">', page)
        self.assertIn('href="assets/sunrise.css"', page)
        self.assertIn('class="sunrise-sun"', page)
        self.assertNotIn('doom-player.js', page)
        self.assertNotIn('doom-mask', page)
        self.assertTrue((self.output / "notebook/assets/sunrise.css").exists())
        self.assertNotIn('data-doom-entry', (self.output / "index.html").read_text())

    def test_build_without_html_comments(self):
        import re
        source = self.root / "index.html"
        source.write_text(re.sub(r"<!--.*?-->", "", source.read_text(), flags=re.S))
        self.note("7.12.26_10:00_pm.txt", "a thought without comments")
        build(self.root, self.output)
        self.assertIn("2026-12-07-2200.html", (self.output / "index.html").read_text())

    def test_blog_markdown_images_and_homepage_link(self):
        folder = self.root / "blogs"
        folder.mkdir()
        shutil.copy2(ROOT / "blogs/style.css", folder / "style.css")
        shutil.copy2(ROOT / "scripts/blog.html", self.root / "scripts/blog.html")
        assets = folder / "assets"
        assets.mkdir()
        (assets / "register.png").write_bytes(b"reference image")
        post = folder / "2026-12-10-test-spi.md"
        post.write_text('# SPI & FIFO\n\nSet `SPIRXHALF`.\n\n```c\nif (bits < 256) {}\n```\n\n![Register diagram](assets/register.png)')
        build(self.root, self.output)
        home = (self.output / "index.html").read_text()
        self.assertIn('href="blogs/2026-12-10-test-spi.html"', home)
        self.assertIn('id="astra-writings-list"', home)
        page = (self.output / "blogs/2026-12-10-test-spi.html").read_text()
        self.assertIn('<code>SPIRXHALF</code>', page)
        self.assertIn('<pre><code class="language-c">if (bits &lt; 256) {}', page)
        self.assertIn('src="assets/register.png"', page)
        self.assertIn('<title>SPI &amp; FIFO</title>', page)
        self.assertIn('../index.html#writings', page)
        self.assertTrue((self.output / "blogs/assets/register.png").exists())
        post.unlink()
        build(self.root, self.output)
        self.assertNotIn('blogs/2026-12-10-test-spi.html', (self.output / "index.html").read_text())
        self.assertFalse((self.output / "blogs/2026-12-10-test-spi.html").exists())


if __name__ == "__main__":
    unittest.main()
