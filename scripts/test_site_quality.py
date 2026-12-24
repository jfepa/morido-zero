"""Static site regression tests. No network, form submission or publication."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re
import unittest
from urllib.parse import urlparse, unquote
from update_seo import ROOT, BASE, PAGES


class Node:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []
    @property
    def text(self):
        return ''.join(x.text if isinstance(x, Node) else x for x in self.children)
    def nodes(self, tag=None):
        for child in self.children:
            if isinstance(child, Node):
                if tag is None or child.tag == tag:
                    yield child
                yield from child.nodes(tag)


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.root = Node()
        self.stack = [self.root]
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs)
        self.stack[-1].children.append(n)
        if tag not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.stack.append(n)
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
    def handle_data(self, data):
        self.stack[-1].children.append(data)


def document(path):
    return Document(path.read_text(encoding='utf-8')).root


def luminance(color):
    values = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    values = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in values]
    return sum(c*w for c, w in zip(values, (.2126, .7152, .0722)))


class SiteQualityTests(unittest.TestCase):
    def test_links_resolve_to_existing_files_and_fragment_ids(self):
        for page in PAGES:
            path = ROOT / page['path']
            doc = document(path)
            ids = [n.attrs['id'] for n in doc.nodes() if 'id' in n.attrs]
            self.assertEqual(len(ids), len(set(ids)), page['path'])
            self.assertEqual(len(list(doc.nodes('h1'))), 1, page['path'])
            for node in doc.nodes('a'):
                href = node.attrs.get('href', '')
                parsed = urlparse(href)
                if parsed.scheme in ('mailto', 'tel') or (parsed.netloc and not href.startswith(BASE)):
                    continue
                if href.startswith(BASE):
                    parsed = urlparse(href[len(BASE):])
                    target = ROOT / unquote(parsed.path)
                else:
                    target = path.parent / unquote(parsed.path) if parsed.path else path
                if target.is_dir():
                    target = target / 'index.html'
                self.assertTrue(target.is_file(), (page['path'], href))
                if parsed.fragment:
                    targets = [n.attrs.get('id') for n in document(target).nodes()]
                    self.assertIn(unquote(parsed.fragment), targets, (page['path'], href))

    def test_consultation_has_independent_contact_choices_and_login_notice(self):
        doc = document(ROOT/'index.html')
        form = next(n for n in doc.nodes() if n.attrs.get('id') == 'form')
        links = [n.attrs.get('href', '') for n in form.nodes('a')]
        self.assertIn('tel:0428512076', links)
        self.assertIn('mailto:info@jfepa.org', links)
        self.assertTrue(any('docs.google.com/forms/' in x and 'viewform' in x for x in links))
        self.assertIn('Googleへのログイン画面が表示される場合', form.text)
        self.assertIn('緊急通報窓口ではありません', form.text)
        self.assertIn('共同利用', form.text)
        frame = next(form.nodes('iframe'))
        self.assertTrue(frame.attrs.get('title'))
        self.assertEqual(frame.attrs.get('loading'), 'lazy')
        embedded = next(form.nodes('details'))
        self.assertNotIn('open', embedded.attrs)
        self.assertIn('Googleフォームを表示する', next(embedded.nodes('summary')).text)

    def test_faq_structured_data_matches_visible_copy(self):
        doc = document(ROOT/'index.html')
        faq = next(n for n in doc.nodes() if n.attrs.get('id') == 'faq')
        visible = list(faq.nodes('article'))
        schema = [json.loads(n.text) for n in doc.nodes('script') if n.attrs.get('type') == 'application/ld+json']
        faq_schema = next(x for x in schema if x.get('@type') == 'FAQPage')
        self.assertEqual(len(visible), len(faq_schema['mainEntity']))
        for article, question in zip(visible, faq_schema['mainEntity']):
            self.assertEqual(next(article.nodes('h3')).text.strip(), question['name'])
            self.assertEqual(next(article.nodes('p')).text.strip(), question['acceptedAnswer']['text'])
        organization = next(x for x in schema if x.get('@type') == 'NGO')
        self.assertNotIn('富士宮市', organization['description'])

    def test_no_monetary_marketing_or_categorical_performance_promises(self):
        for page in PAGES:
            doc = document(ROOT/page['path'])
            body = next(doc.nodes('body'))
            visible = body.text
            for term in ('無料', 'コスト', '費用', '予算', '罰金', '負債', '改善命令をクリア', '最適な解決策', '厳格な法令基準をクリア', '所有者が全責任'):
                self.assertNotIn(term, visible, (page['path'], term))
            self.assertIsNone(re.search(r'[0-9０-９一二三四五六七八九十百千万億]+円', visible))

    def test_shared_accessibility_styles_are_linked(self):
        for page in PAGES:
            doc = document(ROOT/page['path'])
            links = [n.attrs.get('href', '') for n in doc.nodes('link') if n.attrs.get('rel') == 'stylesheet']
            self.assertTrue(any(x.endswith('assets/site-quality.css') for x in links), page['path'])
        css = (ROOT/'assets/site-quality.css').read_text()
        self.assertIn(':focus-visible', css)
        self.assertIn('prefers-reduced-motion', css)
        self.assertIn('scroll-margin-top', css)

    def test_action_text_contrast_meets_normal_text_threshold(self):
        foreground = luminance('#142820')
        for background in ('#f28c28', '#d96f00'):
            self.assertGreaterEqual((luminance(background)+.05)/(foreground+.05), 4.5)


if __name__ == '__main__':
    unittest.main()
