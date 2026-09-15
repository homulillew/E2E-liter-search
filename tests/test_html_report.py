"""Deterministic presentation, source fidelity and executable-content boundaries."""
from __future__ import annotations

import dataclasses
import re
import unittest
from html.parser import HTMLParser
from unittest.mock import patch

import harness_support as support
from my_search_harness.domain.model import CompletionPassBasis, LifecycleMode, PaperResearchStatus, SourceLocator
from my_search_harness.runtime.context import ContractContext, DeliveryView, PaperIndexEntry
from my_search_harness.runtime.reporting import CitationReference, ReportManuscript
from my_search_harness.runtime.citations import DeterministicCitationRenderer
from my_search_harness.runtime.html_report import DeterministicHtmlRenderer, HtmlReportError


def fixture_view() -> DeliveryView:
    return DeliveryView(
        state_revision=1, lifecycle=LifecycleMode.DELIVERY,
        contract=ContractContext(contract_revision=1, mission="测试报告", requirements=(), scope="test",
            deliverable_description="test", required_artifacts=("REPORT",)),
        delivery_basis=CompletionPassBasis(completion_check_ref="check_00000001-0000-4000-8000-000000000000"),
        approach_families=(), findings=(), open_problems=(), open_gaps=(),
        papers=(PaperIndexEntry(ref="paper_00000001-0000-4000-8000-000000000000", title="Example Paper",
            authors=("Author One",), publication_year=2025, publication_date=None,
            doi=None, arxiv_id="2501.00001", canonical_url="https://example.org/paper",
            research_status=PaperResearchStatus.ACTIVE, retirement_reason=None, has_analysis=True),),
    )


class Elements(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.elements = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


class HtmlReportTests(unittest.TestCase):
    def render(self, text, *, view=None, cite=True):
        view = view or fixture_view()
        manuscript = ReportManuscript(markdown=text, citations=(CitationReference(
            citation_id="one", paper_ref=view.papers[0].ref,
            locator=SourceLocator(kind="section", value="4.2 <results>")),) if cite else ())
        markdown = DeterministicCitationRenderer().render(view, manuscript)
        return DeterministicHtmlRenderer().render(view, manuscript, markdown)

    def test_sections_citations_and_stable_paper_progress(self):
        output = self.render("# 标题\n\n导言。\n\n## 路线甲\n\n结论甲。{{cite:one}}\n\n## 路线乙\n\n结论乙。{{cite:one}}")
        tags = Elements(output).elements
        cards = [attrs for _, attrs in tags if attrs.get("class") == "paper-card"]
        self.assertEqual(len(cards), 3)
        self.assertEqual(len({card["data-paper-key"] for card in cards}), 1)
        self.assertIn("4.2 &lt;results&gt;", output)
        self.assertIn("结论甲。", output)
        self.assertIn("结论乙。", output)
        self.assertEqual(len([attrs for _, attrs in tags if attrs.get("id", "").startswith("paper-")]), 1)
        self.assertEqual(len([attrs for _, attrs in tags if attrs.get("class") == "report-section"]), 2)
        reordered = self.render("# 标题\n\n## 路线乙\n\n{{cite:one}}\n\n## 路线甲\n\n{{cite:one}}")
        other = [a["data-paper-key"] for _, a in Elements(reordered).elements if a.get("class") == "paper-card"]
        self.assertEqual(other, [card["data-paper-key"] for card in cards])

    def test_html_and_unsafe_urls_cannot_execute(self):
        view = fixture_view()
        view = dataclasses.replace(view, papers=(dataclasses.replace(view.papers[0],
            title='</h3><script>alert(1)</script>', canonical_url="javascript:alert(2)"),))
        output = self.render('# 标题\n\n## 内容\n\n<script>alert(3)</script>\n\n[bad](javascript:alert(4)) ![remote](https://example.org/p.png) {{cite:one}}', view=view)
        tags = Elements(output).elements
        self.assertEqual(sum(tag == "script" for tag, _ in tags), 1)
        self.assertFalse(any(tag in {"iframe", "img", "object"} for tag, _ in tags))
        self.assertFalse(any(attrs.get("href", "").startswith("javascript:") for _, attrs in tags))
        self.assertTrue(all(not name.startswith("on") for _, attrs in tags for name in attrs))
        self.assertIn("Content-Security-Policy", output)

    def test_commonmark_tables_code_and_empty_bibliography(self):
        output = self.render("正文 **重点**。\n\n|甲|乙|\n|---|---|\n|1|2|\n\n```html\n<script>literal()</script>\n```", cite=False)
        self.assertIn("<table>", output)
        self.assertIn("<strong>重点</strong>", output)
        self.assertIn("&lt;script&gt;literal()&lt;/script&gt;", output)
        self.assertIn("本报告未列出论文引用", output)

    def test_math_is_embedded_and_headings_keep_links(self):
        output = self.render(r"# 测试" + "\n\n" + r"## 公式 $\alpha^2$ 与 \[x+y\] {{cite:one}}" + "\n\n" + r"行内 \(a+b\)，以及 `$not_math$`。" + "\n\n$$z=1$$")
        summary = re.search(r'<span class="section-title">(.*?)</span><span class="section-count">', output, re.S).group(1)
        self.assertIn("<svg", summary)
        self.assertIn('href="#paper-', summary)
        self.assertIn("1 篇引用", output)
        self.assertIn("<code>$not_math$</code>", output)
        self.assertNotIn("cdn.jsdelivr", output)
        self.assertGreaterEqual(output.count("<svg"), 4)

    def test_deterministic_output_and_input_binding(self):
        text = "# 标题\n\n## 方法\n\n{{cite:one}}"
        self.assertEqual(self.render(text), self.render(text))
        with self.assertRaises(HtmlReportError):
            DeterministicHtmlRenderer().render(fixture_view(), ReportManuscript(markdown="safe"), "changed")

    def test_math_renderer_failure_is_explicit(self):
        # Citation preflight has its own Node dependency. Exercise HTML's
        # independent output stage after preflight, without a network call.
        from my_search_harness.runtime.html_report import _render_math
        from markdown_it.token import Token
        token = Token("math_inline", "math", 0)
        token.content = "x+y"
        with patch("my_search_harness.runtime.html_report.shutil.which", return_value=None):
            with self.assertRaises(HtmlReportError):
                _render_math([token])

    def test_math_macros_keep_occurrence_order_and_chinese_font_size(self):
        from my_search_harness.runtime.html_report import _render_math
        from markdown_it.token import Token
        tokens = []
        for expression in (r"\def\foo{1}", r"\foo", r"\def\foo{2}", r"\foo", r"\text{最终奖励}"):
            token = Token("math_inline", "math", 0)
            token.content = expression
            tokens.append(token)
        output = _render_math(tokens)
        self.assertNotEqual(output[id(tokens[1])], output[id(tokens[3])])
        self.assertIn('font-size="884px"', output[id(tokens[4])])
        self.assertIn("最", output[id(tokens[4])])

    def test_display_brackets_across_blank_lines_keep_math_and_following_text(self):
        output = self.render("# 数学\n\n## 推导\n\n\\[\nx\n\n+y\n\\]\n\n后续解释。", cite=False)
        self.assertIn('class="math-display"', output)
        self.assertIn("后续解释。", output)
        self.assertIn("<svg", output)


if __name__ == "__main__":
    unittest.main()
