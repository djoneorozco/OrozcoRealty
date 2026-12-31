"""Regression checks for the Webflow export pipeline. No network or credentials."""
import tempfile
import unittest
from pathlib import Path

import webflow


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("CNAME", "theorozcorealty.com")
        self.write("index.html", '<link href="css/orozcorealty.webflow.css"><script src="js/webflow.js"></script>')
        self.write(webflow.MAIN_CSS, "body { margin: 0; }")
        self.write(webflow.MAIN_JS, "// Webflow")
        for image in webflow.MILITARY_IMAGES:
            self.write(image, "fixture")

    def write(self, name, data):
        file = self.root / name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(data)

    def test_versions_are_stable_and_follow_content(self):
        self.write("buy/second.html", '<script src="../js/webflow.js"></script>')
        with self.assertRaisesRegex(ValueError, "preparation"):
            webflow.process(self.root, check=True)
        webflow.process(self.root)
        self.assertEqual(webflow.process(self.root, check=True), set())
        before = (self.root / "index.html").read_text()
        self.write(webflow.MAIN_JS, "// Updated Webflow")
        self.assertEqual(webflow.process(self.root), {"index.html", "buy/second.html"})
        after = (self.root / "index.html").read_text()
        self.assertNotEqual(before, after)
        self.assertEqual(before.split("<script")[0], after.split("<script")[0])
        self.assertIn(after.split("js/webflow.js?")[1], (self.root / "buy/second.html").read_text())

    def test_prepare_restores_only_referenced_tracked_images(self):
        from unittest.mock import patch

        tracked = "images/exported-hero-p-500.webp"
        unreferenced = "images/unused-old-image.webp"
        self.write("new-page.html", f'<img src="{tracked}">')

        def git_fixture(command, cwd):
            self.assertEqual(cwd, webflow.ROOT)
            if command[:2] == ["git", "ls-tree"]:
                return (tracked + "\n" + unreferenced + "\n").encode()
            if command == ["git", "show", "HEAD:" + tracked]:
                return b"original-image"
            raise AssertionError(f"Unexpected git operation: {command}")

        with patch.object(webflow.subprocess, "check_output", side_effect=git_fixture):
            changes = webflow.process(self.root, check=False)
        self.assertIn(tracked, changes)
        self.assertEqual((self.root / tracked).read_bytes(), b"original-image")
        self.assertFalse((self.root / unreferenced).exists())
        self.assertEqual(webflow.process(self.root, check=True), set())

    def test_missing_image_blocks_check(self):
        (self.root / webflow.MILITARY_IMAGES[0]).unlink()
        with self.assertRaisesRegex(ValueError, "Military-New-Home"):
            webflow.process(self.root, check=True)

    def test_unknown_link_does_not_partially_rewrite_pages(self):
        source = '<a href="/new-or-missing">Missing</a><img srcset="images/unavailable.png 800w">'
        self.write("extra.html", source)
        with self.assertRaises(ValueError) as failure:
            webflow.process(self.root)
        self.assertIn("new-or-missing", str(failure.exception))
        self.assertIn("unavailable.png", str(failure.exception))
        self.assertNotIn("?v=", (self.root / "index.html").read_text())

    def test_image_aliases_and_known_links(self):
        self.write("images/Tab One.avif", "fixture")
        self.write("utilities/contact-orozco-realty.html", "Contact")
        self.write("military/pcs-support.html", '<section id="pcs1-find"></section>')
        self.write("extra.html", '<img src="images/Tab-One.avif"><a href="/contact-us/contact-us">Contact Us</a>'
                   '<a href="/military/air-force-pcs-support#pcs1-find">Snapshot</a>')
        webflow.process(self.root)
        result = (self.root / "extra.html").read_text()
        self.assertIn("Tab%20One.avif", result)
        self.assertIn(webflow.CONTACT, result)
        self.assertIn(webflow.PCS + "#pcs1-find", result)
        self.assertEqual(webflow.process(self.root, check=True), set())

    def test_missing_fragment(self):
        self.write("extra.html", '<a href="/index.html#nonexistent">Example</a>')
        with self.assertRaisesRegex(ValueError, "index.html#nonexistent"):
            webflow.process(self.root)

    def test_contact_button_repair_preserves_elena(self):
        def action(label):
            return ('<div data-fh="link" class="torfh-secondary"><div class="caption">'
                    + label + '</div><div class="arrow">→</div></div>')
        fixed = webflow.fix_hero(action("Contact Us") + action("Ask Elena"))
        self.assertIn('href="' + webflow.CONTACT + '"', fixed)
        self.assertIn(action("Ask Elena"), fixed)
        self.assertEqual(fixed, webflow.fix_hero(fixed))


if __name__ == "__main__":
    unittest.main()
