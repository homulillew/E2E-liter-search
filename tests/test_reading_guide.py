"""One authored structure drives review, citations and both delivery formats."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
import unittest
from dataclasses import asdict, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_support as support  # noqa: E402

from my_search_harness.runtime.certified_delivery import _manuscript_from  # noqa: E402
from my_search_harness.runtime.reading_guide import (  # noqa: E402
    GuideChange, GuideMilestone, GuidePaperCard, GuidePath, GuideReadingStep,
    ReadingGuide, ReadingGuideError, reading_guide_from_mapping,
    reading_guide_markdown, validate_reading_guide,
)
from my_search_harness.runtime.reporting import (  # noqa: E402
    CitationReference, ReportManuscript, ReportPipelineError, manuscript_digest,
    require_reading_guide,
)


def fixture_guide() -> ReadingGuide:
    return ReadingGuide(
        title="从示范学习到可验证奖励", intro="说明两种训练信号各自负责什么。",
        evolution=(GuideMilestone(
            period="早期阶段", title="从示范中学习", summary="先学习任务格式和基本行为。",
            citation_ids=("demo",),
        ),),
        changes=(GuideChange(
            title="训练信号的变化", summary="评价答案时保留适用任务和验证器的条件。",
            citation_ids=("demo",),
        ),),
        paths=(GuidePath(
            path_id="demonstrations", title="从示范中学习", logic="先理解示范的作用，再判断其覆盖范围。",
            papers=(GuidePaperCard(
                citation_id="demo", label="示范学习", note="通过示范学习任务行为，效果取决于示范覆盖范围。",
                focus="关注数据筛选与评价任务。", details="进一步核对测试任务与训练示范是否重叠。",
                code_url="https://example.org/code",
            ),),
        ),),
        basics=(), reviews=(),
        reading_steps=(GuideReadingStep(
            title="理解训练信号", purpose="读完后应能解释示范对行为学习的作用。", citation_ids=("demo",),
        ),),
    )


def fixture_manuscript() -> ReportManuscript:
    return ReportManuscript(
        reading_guide=fixture_guide(),
        citations=(CitationReference(citation_id="demo", paper_ref="paper_example"),),
    )


class ReadingGuideTests(unittest.TestCase):
    def test_every_authored_prose_field_is_visible_in_review_markdown(self) -> None:
        guide = fixture_guide()
        markdown = reading_guide_markdown(guide)
        self.assertEqual(
            [line for line in markdown.splitlines() if line.startswith("## ")],
            ["## 演进脉络", "## 发展路径与必读论文", "## 基础打底论文", "## 综述与博客",
             "## 推荐阅读顺序", "## 链接速查表"],
        )
        for value in (guide.title, guide.intro, guide.evolution[0].period,
                      guide.evolution[0].title, guide.evolution[0].summary,
                      guide.changes[0].title, guide.changes[0].summary,
                      guide.paths[0].title, guide.paths[0].logic,
                      guide.paths[0].papers[0].label, guide.paths[0].papers[0].note,
                      guide.paths[0].papers[0].focus, guide.paths[0].papers[0].details,
                      guide.paths[0].papers[0].code_url,
                      guide.reading_steps[0].title, guide.reading_steps[0].purpose):
            self.assertIn(value, markdown)
        self.assertIn("{{cite:demo}}", markdown)
        self.assertIn("{{paper:demo|示范学习}}", markdown)
        self.assertEqual(markdown.count("本次调研未收录此类材料。"), 2)

    def test_persisted_guide_round_trips_without_digest_changes(self) -> None:
        original = fixture_manuscript()
        stored = json.loads(json.dumps(asdict(original)))
        restored = _manuscript_from(stored)
        self.assertEqual(original, restored)
        self.assertEqual(manuscript_digest(original), manuscript_digest(restored))

    def test_review_surface_marks_collapsed_details_and_keeps_note_and_code_visible(self) -> None:
        guide = fixture_guide()
        card = guide.paths[0].papers[0]
        markdown = reading_guide_markdown(guide)
        before, folded = markdown.split("<details>", 1)
        contents, after = folded.split("</details>", 1)
        self.assertIn("<summary>扩展细节（默认折叠）</summary>", contents)
        self.assertIn(card.details, contents)
        self.assertIn(card.note, before)
        self.assertIn(f"[代码]({card.code_url})", before)
        self.assertLess(before.index(card.note), before.index(card.code_url))
        self.assertNotIn(card.note, contents)
        self.assertNotIn(card.code_url, contents)
        self.assertNotIn(card.details, after)

    def test_legacy_snapshot_digest_is_unchanged(self) -> None:
        manuscript = ReportManuscript(markdown="# Existing report\n")
        expected = hashlib.sha256(json.dumps(
            {"markdown": manuscript.markdown, "citations": []},
            sort_keys=True, ensure_ascii=False,
        ).encode()).hexdigest()
        self.assertEqual(manuscript_digest(manuscript), expected)
        self.assertEqual(_manuscript_from({"markdown": manuscript.markdown}), manuscript)
        with self.assertRaisesRegex(ReportPipelineError, "require reading_guide"):
            require_reading_guide(manuscript)

    def test_all_card_and_navigation_changes_invalidate_manuscript_digest(self) -> None:
        original = fixture_manuscript()
        for name in ("note", "focus", "details", "label", "code_url"):
            with self.subTest(name=name):
                card = replace(original.reading_guide.paths[0].papers[0], **{
                    name: "https://example.org/revised" if name == "code_url" else "已经修改的表达。",
                })
                guide = replace(original.reading_guide, paths=(
                    replace(original.reading_guide.paths[0], papers=(card,)),
                ))
                changed = ReportManuscript(reading_guide=guide, citations=original.citations)
                self.assertNotEqual(manuscript_digest(original), manuscript_digest(changed))
        renamed = replace(original.reading_guide, paths=(
            replace(original.reading_guide.paths[0], path_id="new_path"),
        ))
        changed = ReportManuscript(reading_guide=renamed, citations=original.citations)
        self.assertEqual(original.markdown, changed.markdown)
        self.assertNotEqual(manuscript_digest(original), manuscript_digest(changed))

    def test_guide_cannot_be_submitted_with_a_different_review_body(self) -> None:
        with self.assertRaisesRegex(ValueError, "canonical reading_guide"):
            ReportManuscript(
                markdown="A different summary.", reading_guide=fixture_guide(),
                citations=fixture_manuscript().citations,
            )

    def test_a_paper_can_appear_in_multiple_paths(self) -> None:
        guide = fixture_guide()
        guide = replace(guide, paths=(*guide.paths, replace(guide.paths[0], path_id="transfer")))
        validate_reading_guide(guide, ("demo",))
        self.assertEqual(reading_guide_markdown(guide).count(guide.paths[0].papers[0].note), 2)

    def test_invalid_nested_shapes_and_references_are_rejected(self) -> None:
        original = json.loads(json.dumps(asdict(fixture_guide())))
        mutations = (
            lambda guide: guide.update(unreviewed_summary="extra"),
            lambda guide: guide.update(paths=[]),
            lambda guide: guide.update(evolution=[]),
            lambda guide: guide.update(changes=[]),
            lambda guide: guide.update(reading_steps=[]),
            lambda guide: guide.update(title=" "),
            lambda guide: guide.update(title="Title\n\n## Unplanned section"),
            lambda guide: guide.update(paths="not an array"),
            lambda guide: guide["paths"][0].update(papers=[]),
            lambda guide: guide["paths"][0]["papers"][0].update(note=" "),
            lambda guide: guide["paths"][0]["papers"][0].update(note=5),
            lambda guide: guide["paths"][0]["papers"][0].update(label="bad|label"),
            lambda guide: guide["paths"][0]["papers"][0].update(extra="hidden"),
            lambda guide: guide["paths"][0]["papers"][0].update(code_url="javascript:alert(1)"),
            lambda guide: guide["paths"][0]["papers"].append(guide["paths"][0]["papers"][0]),
            lambda guide: guide["paths"].append(guide["paths"][0]),
            lambda guide: guide["reading_steps"][0].update(citation_ids=["missing"]),
            lambda guide: guide["evolution"][0].update(citation_ids=["missing"]),
            lambda guide: guide["changes"][0].update(citation_ids=["missing"]),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(case=index):
                guide = copy.deepcopy(original)
                mutate(guide)
                with self.assertRaises(ReadingGuideError):
                    reading_guide_from_mapping(guide)

    def test_guide_and_citation_declarations_must_share_card_targets(self) -> None:
        with self.assertRaisesRegex(ReadingGuideError, "undeclared"):
            validate_reading_guide(fixture_guide(), ())
        with self.assertRaisesRegex(ReadingGuideError, "must have paper cards"):
            validate_reading_guide(fixture_guide(), ("demo", "extra"))

    def test_mcp_schema_exposes_the_fixed_nested_structure(self) -> None:
        from my_search_harness.runtime.mcp_adapter import ReportManuscriptInput

        schema = ReportManuscriptInput.model_json_schema()
        self.assertIn("reading_guide", schema["required"])
        self.assertEqual(set(schema["$defs"]["ReadingGuideInput"]["required"]), {
            "title", "intro", "evolution", "changes", "paths", "basics", "reviews", "reading_steps",
        })
        self.assertFalse(schema["$defs"]["GuidePaperCardInput"]["additionalProperties"])
        self.assertIn("note", schema["$defs"]["GuidePaperCardInput"]["properties"])
        payload = json.loads(json.dumps(asdict(fixture_manuscript())))
        payload.pop("markdown")
        self.assertEqual(ReportManuscriptInput.model_validate(payload).domain(), fixture_manuscript())
        payload["reading_guide"]["reading_steps"][0]["citation_ids"] = ["unknown"]
        with self.assertRaises(ValueError):
            ReportManuscriptInput.model_validate(payload)

    def test_cli_accepts_structured_guide_and_rejects_unknown_nested_fields(self) -> None:
        path = support._SKILL / "scripts" / "harness.py"
        spec = importlib.util.spec_from_file_location("reading_guide_cli_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        payload = json.loads(json.dumps(asdict(fixture_manuscript())))
        payload.pop("markdown")
        self.assertEqual(module._manuscript(payload), fixture_manuscript())
        payload["reading_guide"]["paths"][0]["extra"] = "hidden"
        with self.assertRaises(module.AdapterInputError):
            module._manuscript(payload)


if __name__ == "__main__":
    unittest.main()
