"""Certified Markdown/HTML publication, provenance and failure recovery."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_support as support  # noqa: E402
from test_reading_guide import fixture_guide  # noqa: E402

from my_search_harness.domain.model import (  # noqa: E402
    ArtifactKind,
    CompletionPassBasis,
    CompletionVerdict,
    PaperAnalysis,
)
from my_search_harness.runtime.artifacts import (  # noqa: E402
    ArtifactValidationError,
    LocalArtifactStore,
)
from my_search_harness.runtime.certified_delivery import (  # noqa: E402
    CertifiedDeliveryError,
)
from my_search_harness.runtime.commands import (  # noqa: E402
    CreateRunRequest,
    PutPaperAnalysis,
    ResearchMutationBatch,
)
from my_search_harness.runtime.citations import DeterministicCitationRenderer  # noqa: E402
from my_search_harness.runtime.reporting import (  # noqa: E402
    BlindReadResult,
    DeliveryEvidenceAccess,
    IntegrityDisposition,
    ReportBrief,
    ReportManuscript,
    ReportPipeline,
    ReportReviewResult,
    ResearchIntegrityReview,
    CitationReference,
    ReportPipelineError,
)
from my_search_harness.runtime.reading_guide import reading_guide_from_mapping, reading_guide_markdown  # noqa: E402


HTML = "<!doctype html><html lang='zh-CN'><body>已审查的报告。</body></html>\n"
MARKDOWN = "# 调研报告\n\n## 主要方法\n\n已审查的报告。\n"


class HtmlArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = LocalArtifactStore(self.root)
        self.run_id = f"run_{uuid4()}"
        self.basis = CompletionPassBasis(completion_check_ref=f"check_{uuid4()}")

    def _write(self, html_content: str | None = HTML):
        return self.store.write_report(
            self.run_id, MARKDOWN, self.basis, 3, "a" * 64, "b" * 64,
            html_content=html_content,
        )

    def _validate(self):
        return self.store.validate_report(self.run_id, self.basis, 3)

    def test_both_files_share_the_certified_snapshot(self) -> None:
        result = self._write()
        validated = self._validate()
        self.assertEqual(validated, result)
        self.assertEqual(result.path.read_text(encoding="utf-8"), MARKDOWN)
        self.assertEqual(result.html_path.read_text(encoding="utf-8"), HTML)
        self.assertEqual(
            result.html_content_sha256, hashlib.sha256(HTML.encode()).hexdigest()
        )

    def test_missing_or_modified_html_invalidates_report(self) -> None:
        for change in ("missing", "modified"):
            with self.subTest(change=change):
                result = self._write()
                if change == "missing":
                    result.html_path.unlink()
                else:
                    result.html_path.write_text("unreviewed claims", encoding="utf-8")
                with self.assertRaisesRegex(ArtifactValidationError, "report HTML"):
                    self._validate()

    def test_legacy_markdown_metadata_remains_readable(self) -> None:
        result = self._write(html_content=None)
        self.assertIsNone(result.html_path)
        self.assertIsNone(self._validate().html_content_sha256)
        metadata = json.loads(result.path.with_suffix(".meta.json").read_text())
        self.assertNotIn("html_content_sha256", metadata)

    def test_explicit_invalid_html_digest_cannot_downgrade_to_legacy(self) -> None:
        result = self._write()
        metadata_path = result.path.with_suffix(".meta.json")
        original = json.loads(metadata_path.read_text())
        for invalid in (None, "", "wrong", 42):
            with self.subTest(invalid=invalid):
                metadata_path.write_text(
                    json.dumps({**original, "html_content_sha256": invalid}),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(ArtifactValidationError, "html_content_sha256"):
                    self._validate()

    def test_failed_html_replacement_leaves_no_valid_metadata(self) -> None:
        # Even identical Markdown must not preserve an earlier valid receipt.
        self._write(html_content=None)
        atomic_write = self.store._write_atomic

        def fail_html(path: Path, payload: bytes) -> None:
            if path.name == "report.html":
                raise OSError("simulated disk failure")
            atomic_write(path, payload)

        with patch.object(self.store, "_write_atomic", side_effect=fail_html):
            with self.assertRaisesRegex(OSError, "disk failure"):
                self._write()
        with self.assertRaisesRegex(ArtifactValidationError, "metadata is missing"):
            self._validate()
        # Retrying the same certified publication repairs the complete artifact.
        self._write()
        self.assertIsNotNone(self._validate().html_path)

    def test_invalid_input_preserves_existing_artifacts(self) -> None:
        original = self._write()
        with self.assertRaisesRegex(ArtifactValidationError, "non-empty"):
            self._write(html_content=" ")
        self.assertEqual(self._validate(), original)

    def test_legacy_republication_removes_stale_html(self) -> None:
        original = self._write()
        self._write(html_content=None)
        self.assertFalse(original.html_path.exists())
        self.assertIsNone(self._validate().html_path)


class CertifiedHtmlDeliveryTests(support.TempWorkspaceTestCase):
    def setUp(self) -> None:
        super().setUp()
        created = self.runtime.researcher.create_run(
            CreateRunRequest(
                mission="展示已完成的调研",
                requirements=("说明主要方法",),
                scope="测试范围",
                deliverable_description="中文调研报告",
                required_artifacts=frozenset({ArtifactKind.REPORT}),
            )
        )
        self.run_id = created.run_id
        revision = support.initial_revision(self.runtime, self.run_id)
        revision = support.retain_two_papers(self.runtime, self.run_id, revision)
        puts = []
        for paper in self.runtime.researcher.view(self.run_id).papers.items:
            assignment = self.runtime.researcher.create_reading_assignment(
                self.run_id, revision, paper.ref, focus="主要方法"
            )
            self.runtime.deep_reader.submit_result(
                assignment.assignment_ref, support.make_deep_read_result()
            )
            puts.append(
                PutPaperAnalysis(
                    paper_ref=paper.ref,
                    analysis=PaperAnalysis(
                        summary="已完成原文分析。", relevance_to_run="用于方法比较。",
                        contributions=(), key_results=(), limitations=(),
                    ),
                )
            )
        revision = self.runtime.researcher.apply_research_mutation(
            self.run_id, revision, ResearchMutationBatch(puts=tuple(puts))
        ).state_revision
        completion = self.runtime.researcher.request_completion_check(
            self.run_id, revision, "test research complete"
        )
        self.runtime.completion_checker.submit_completion_check(
            self.run_id, completion.state_revision, completion.completion_check_ref,
            CompletionVerdict.PASS, ("test requirements met",),
        )
        self.revision = self.runtime.delivery.view(self.run_id).state_revision
        self.certified = self.runtime.certified_report_delivery
        self.session_directory = self.workspace / "runs" / self.run_id / "delivery"
        self.session_path = self.session_directory / "report_session.json"

        construction = self.runtime.report_constructor.get_input(self.run_id)
        self.runtime.report_constructor.submit_brief(
            self.run_id, construction.input_digest,
            ReportBrief(
                audience="相关领域研究者", promise="理解主要方法", frame="方法比较",
                arc="先说明问题，再解释方法", focus="实现与适用条件",
            ),
        )
        authoring = self.runtime.report_authoring.get_input(self.run_id)
        with self.assertRaisesRegex(ReportPipelineError, "require reading_guide"):
            self.runtime.report_authoring.submit_manuscript(
                self.run_id, authoring.input_digest, ReportManuscript(markdown=MARKDOWN),
            )
        self.guide = fixture_guide()
        manuscript = ReportManuscript(
            reading_guide=self.guide,
            citations=(CitationReference(citation_id="demo", paper_ref=paper.ref),),
        )
        self.runtime.report_authoring.submit_manuscript(
            self.run_id, authoring.input_digest, manuscript,
        )
        blind = self.runtime.blind_reader.get_input(self.run_id)
        for text in (self.guide.paths[0].logic, self.guide.paths[0].papers[0].note,
                     self.guide.paths[0].papers[0].focus, self.guide.paths[0].papers[0].details,
                     self.guide.reading_steps[0].purpose):
            self.assertIn(text, blind.reader_surface)
        self.assertIn("<summary>扩展细节（默认折叠）</summary>", blind.reader_surface)
        self.assertIn("</details>", blind.reader_surface)
        self.runtime.blind_reader.submit(
            self.run_id, blind.input_digest,
            BlindReadResult(
                received_understanding="已理解主要方法及其适用范围。",
                manuscript_digest=blind.manuscript_digest,
            ),
        )
        check = self.runtime.brief_check_reader.get_input(self.run_id)
        self.runtime.brief_check_reader.submit(
            self.run_id, check.input_digest,
            ReportReviewResult(
                blind_read_digest=check.blind_read_digest,
                brief_digest=check.brief_digest,
                manuscript_digest=check.manuscript_digest,
                repair_target=None,
            ),
        )
        integrity = self.runtime.integrity_reviewer.get_input(self.run_id)
        self.runtime.integrity_reviewer.submit(
            self.run_id, integrity.input_digest,
            ResearchIntegrityReview(disposition=IntegrityDisposition.PASS),
        )

    def _render(self):
        # The HTML renderer itself has separate content/browser tests; isolate
        # this test to receipt binding and the actual publication authority.
        renderer = Mock()
        renderer.render.return_value = HTML
        module = types.ModuleType("my_search_harness.runtime.html_report")
        module.DeterministicHtmlRenderer = Mock(return_value=renderer)
        with patch.dict(sys.modules, {module.__name__: module}):
            result = self.runtime.delivery_orchestrator.render_certified(self.run_id)
        renderer.render.assert_called_once()
        self.assertEqual(renderer.render.call_args.args[2], result.content)
        return result

    def _publish(self):
        return self.runtime.delivery_orchestrator.publish_certified(
            self.run_id, self.revision
        )

    def _mutate_session(self, change) -> None:
        session = json.loads(self.session_path.read_text(encoding="utf-8"))
        change(session)
        self.session_path.write_text(json.dumps(session), encoding="utf-8")

    def test_reviewed_manuscript_publishes_both_files_and_validates(self) -> None:
        rendered = self._render()
        self.assertEqual(rendered.html_content_sha256, hashlib.sha256(HTML.encode()).hexdigest())
        result = self._publish()
        self.assertEqual(result.html_path.read_text(encoding="utf-8"), HTML)
        self.assertEqual(result.path.read_text(encoding="utf-8"), rendered.content)
        self.assertEqual(result.html_content_sha256, rendered.html_content_sha256)
        self.runtime.delivery_orchestrator.validate(self.run_id)
        result.html_path.unlink()
        with self.assertRaisesRegex(ArtifactValidationError, "HTML is missing"):
            self.runtime.delivery_orchestrator.validate(self.run_id)

    def test_modified_or_missing_rendered_html_cannot_publish(self) -> None:
        for change in ("modified", "missing"):
            with self.subTest(change=change):
                self._render()
                path = self.session_directory / "rendered_report.html"
                if change == "missing":
                    path.unlink()
                else:
                    path.write_text("changed after certification", encoding="utf-8")
                with self.assertRaises(CertifiedDeliveryError):
                    self._publish()
                self.assertFalse(
                    (self.workspace / "runs" / self.run_id / "artifacts" / "report.meta.json").exists()
                )

    def test_legacy_render_receipt_requires_rerender_without_rebuilding_brief(self) -> None:
        self._render()
        self._mutate_session(lambda value: value["rendered"].pop("html_content_sha256"))
        with self.assertRaisesRegex(CertifiedDeliveryError, "render-certified-report again"):
            self._publish()
        self._render()
        self.assertIsNotNone(self._publish().html_path)

    def test_html_receipt_does_not_override_manuscript_version_binding(self) -> None:
        self._render()
        def change_note(value):
            manuscript = value["manuscript"]
            manuscript["reading_guide"]["paths"][0]["papers"][0]["note"] = "Unreviewed card note"
            manuscript["markdown"] = reading_guide_markdown(reading_guide_from_mapping(manuscript["reading_guide"]))

        self._mutate_session(change_note)
        with self.assertRaisesRegex(CertifiedDeliveryError, "Manuscript digest is stale"):
            self._publish()

    def test_published_html_keeps_reader_and_integrity_checks_required(self) -> None:
        self._render()
        self._mutate_session(lambda value: value.update(reader_pass=None))
        with self.assertRaises(CertifiedDeliveryError):
            self._publish()

    def test_synchronous_compatibility_pipeline_also_publishes_html(self) -> None:
        pipeline = ReportPipeline(
            self.runtime.delivery,
            constructor=Mock(), writer=Mock(), reviewer_factory=Mock(), reviser=Mock(),
            integrity_reviewer=Mock(), citation_renderer=DeterministicCitationRenderer(),
            construction_guide="test", writing_guide="test", review_guide="test",
            integrity_guide="test",
        )
        session = json.loads(self.session_path.read_text(encoding="utf-8"))
        _, manuscript, reader_pass, integrity_pass = self.certified._require_certified(
            self.run_id, session
        )
        module = types.ModuleType("my_search_harness.runtime.html_report")
        renderer = Mock()
        renderer.render.return_value = HTML
        module.DeterministicHtmlRenderer = Mock(return_value=renderer)
        with patch.dict(sys.modules, {module.__name__: module}):
            result = pipeline._render_and_publish(
                self.run_id, self.runtime.delivery.view(self.run_id), manuscript,
                DeliveryEvidenceAccess(self.runtime.delivery, self.run_id, self.revision),
                reader_pass, integrity_pass,
            )
        self.assertEqual(result.html_path.read_text(encoding="utf-8"), HTML)
        self.runtime.delivery_orchestrator.validate(self.run_id)


if __name__ == "__main__":
    unittest.main()
