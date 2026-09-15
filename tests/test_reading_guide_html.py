"""The website follows authored information roles, independently of headings."""
from __future__ import annotations

import re
import unittest
from dataclasses import replace
from html.parser import HTMLParser

import harness_support as support
from test_html_report import fixture_view, Elements
from test_reading_guide import fixture_guide
from my_search_harness.runtime.citations import DeterministicCitationRenderer
from my_search_harness.runtime.html_report import DeterministicHtmlRenderer, HtmlReportError
from my_search_harness.runtime.reporting import CitationReference, ReportManuscript


class TextSurface(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.text = []
        self.skip = False
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


class ReadingGuideHtmlTests(unittest.TestCase):
    def render(self, guide=None):
        view = fixture_view()
        guide = fixture_guide() if guide is None else guide
        manuscript = ReportManuscript(reading_guide=guide, citations=(
            CitationReference(citation_id="demo", paper_ref=view.papers[0].ref),
        ))
        markdown = DeterministicCitationRenderer().render(view, manuscript)
        return DeterministicHtmlRenderer().render(view, manuscript, markdown)

    def test_six_sections_preserve_roles_and_empty_groups(self):
        output = self.render()
        tags = Elements(output).elements
        sections = [a["id"] for tag, a in tags if tag == "section" and a.get("class") == "guide-section"]
        self.assertEqual(sections, ["evolution", "paths", "basics", "review", "order", "lookup"])
        self.assertEqual(sum(a.get("class") == "empty-group" for _, a in tags), 2)
        self.assertEqual(sum(a.get("class") == "paper-note prose" for _, a in tags), 1)
        self.assertFalse(any(a.get("id") == "references" for _, a in tags))
        self.assertIn('data-copy-target="lookup-paths"', output)

    def test_every_authored_field_reaches_the_reader(self):
        guide = fixture_guide()
        output = self.render(guide)
        text = "".join(TextSurface(output).text)
        for value in (
            guide.title, guide.intro, guide.evolution[0].period, guide.evolution[0].title,
            guide.evolution[0].summary, guide.changes[0].title, guide.changes[0].summary,
            guide.paths[0].title, guide.paths[0].logic, guide.paths[0].papers[0].label,
            guide.paths[0].papers[0].focus, guide.paths[0].papers[0].note,
            guide.paths[0].papers[0].details, guide.reading_steps[0].title,
            guide.reading_steps[0].purpose,
        ):
            self.assertIn(value, text)
        self.assertIn('href="https://example.org/code"', output)
        self.assertIn('class="section-disclosure" open', output)
        self.assertIn('<details class="paper-evidence">', output)

    def test_cross_path_notes_and_aliases_survive_with_one_stable_anchor(self):
        guide = fixture_guide()
        first = guide.paths[0]
        another = replace(first, path_id="other", title="另一条路径", papers=(
            replace(first.papers[0], label="SECOND_ALIAS_SENTINEL", note="同一论文在此解释另一种用途。"),
        ))
        output = self.render(replace(guide, paths=(first, another)))
        self.assertIn(first.papers[0].note, output)
        self.assertIn("同一论文在此解释另一种用途。", output)
        self.assertIn("SECOND_ALIAS_SENTINEL", output)
        tags = Elements(output).elements
        cards = [a for _, a in tags if "paper-card" in a.get("class", "").split()]
        self.assertEqual(len(cards), 2)
        self.assertEqual(len({a["data-paper-key"] for a in cards}), 1)
        self.assertEqual(sum(a.get("id", "").startswith("paper-") for _, a in tags), 1)
        targets = {a["id"] for _, a in tags if "id" in a}
        self.assertTrue(all(a["href"][1:] in targets for _, a in tags if a.get("href", "").startswith("#")))

    def test_nested_content_uses_safe_markdown_and_offline_math(self):
        guide = fixture_guide()
        card = replace(guide.paths[0].papers[0], note=r"保留 $\alpha^2$ 和 **条件**。",
            details="|甲|乙|\n|---|---|\n|1|2|\n\n<script>alert(1)</script>")
        guide = replace(guide, paths=(replace(guide.paths[0], papers=(card,)),))
        output = self.render(guide)
        tags = Elements(output).elements
        self.assertEqual(sum(tag == "script" for tag, _ in tags), 1)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", output)
        self.assertIn("<strong>条件</strong>", output)
        self.assertIn("<table>", output)
        self.assertIn("<svg", output)

    def test_markdown_digest_binding_and_deterministic_template(self):
        self.assertEqual(self.render(), self.render())
        view = fixture_view()
        manuscript = ReportManuscript(reading_guide=fixture_guide(), citations=(
            CitationReference(citation_id="demo", paper_ref=view.papers[0].ref),
        ))
        with self.assertRaises(HtmlReportError):
            DeterministicHtmlRenderer().render(view, manuscript, "unreviewed text")


if __name__ == "__main__":
    unittest.main()
