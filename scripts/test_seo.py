#!/usr/bin/env python3
"""Offline regression tests. Run: python3 -m unittest discover -s scripts -p 'test_*.py' -v"""
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
import struct
import unittest
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from update_seo import ROOT, BASE, IMAGE, IMAGE_ALT, PAGES, update_page, sitemap


class Head(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.meta = defaultdict(list)
        self.canonicals = []
        self.titles = []
        self.in_title = False
        self.feed(text.split("</head>", 1)[0])

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("name", attrs.get("property", ""))].append(attrs.get("content", ""))
        elif tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        elif tag == "title":
            self.in_title = True
            self.titles.append("")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.titles[-1] += data


class SEOTests(unittest.TestCase):
    def test_all_pages_have_unique_relevant_metadata(self):
        titles, descriptions = [], []
        for page in PAGES:
            with self.subTest(page=page["path"]):
                text = (ROOT / page["path"]).read_text(encoding="utf-8")
                head = Head(text)
                self.assertEqual(head.titles, [page["title"]])
                self.assertEqual(head.meta["description"], [page["description"]])
                self.assertEqual(head.canonicals, [page["url"]])
                self.assertEqual(head.meta["og:url"], [page["url"]])
                self.assertEqual(head.meta["og:type"], [page["type"]])
                self.assertEqual(head.meta["og:locale"], ["ja_JP"])
                self.assertEqual(head.meta["robots"], ["index, follow, max-image-preview:large"])
                self.assertIn('<html lang="ja">', text)
                titles.append(page["title"])
                descriptions.append(page["description"])
        self.assertEqual(len(set(titles)), len(PAGES))
        self.assertEqual(len(set(descriptions)), len(PAGES))

    def test_social_cards_match_search_copy(self):
        for page in PAGES:
            with self.subTest(page=page["path"]):
                head = Head((ROOT / page["path"]).read_text(encoding="utf-8"))
                for key in ("og:title", "twitter:title"):
                    self.assertEqual(head.meta[key], [page["title"]])
                for key in ("og:description", "twitter:description"):
                    self.assertEqual(head.meta[key], [page["description"]])
                for key in ("og:image", "twitter:image", "og:image:secure_url"):
                    self.assertEqual(head.meta[key], [IMAGE])
                for key in ("og:image:alt", "twitter:image:alt"):
                    self.assertEqual(head.meta[key], [IMAGE_ALT])
                self.assertEqual(head.meta["twitter:card"], ["summary_large_image"])
                self.assertEqual(head.meta["og:image:type"], ["image/png"])
                self.assertEqual(head.meta["og:image:width"], ["1200"])
                self.assertEqual(head.meta["og:image:height"], ["630"])

    def test_shared_image_exists_at_declared_dimensions(self):
        data = (ROOT / "assets/ogp.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (1200, 630))
        self.assertEqual(urlparse(IMAGE).scheme, "https")

    def test_sitemap_contains_all_and_only_public_canonical_pages(self):
        data = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        root = ET.fromstring(data)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locations = [node.text for node in root.findall("s:url/s:loc", ns)]
        self.assertEqual(locations, [page["url"] for page in PAGES])
        self.assertEqual(len(set(locations)), len(PAGES))
        for url in locations:
            self.assertTrue(url.startswith(BASE))
            self.assertNotIn("#", url)
            self.assertNotIn("?", url)
        self.assertEqual(data, sitemap())
        self.assertFalse(root.findall("s:url/s:lastmod", ns), "Do not invent modification dates")

    def test_generator_is_idempotent_and_preserves_styles_and_body(self):
        for page in PAGES:
            with self.subTest(page=page["path"]):
                before = (ROOT / page["path"]).read_text(encoding="utf-8")
                after = update_page(before, page)
                self.assertEqual(after, before)
                self.assertEqual(before.split("<style>", 1)[1], after.split("<style>", 1)[1])

    def test_new_metadata_does_not_make_financial_or_outcome_promises(self):
        for page in PAGES:
            with self.subTest(page=page["path"]):
                copy = page["title"] + page["description"]
                for word in ("無料", "コスト", "費用", "必ず解決", "法令に適合した", "安全な再生資源"):
                    self.assertNotIn(word, copy)

    def test_project_robots_advertises_absolute_sitemap(self):
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Sitemap: " + BASE + "sitemap.xml", robots)
        self.assertNotIn("Disallow: /", robots)


if __name__ == "__main__":
    unittest.main()
