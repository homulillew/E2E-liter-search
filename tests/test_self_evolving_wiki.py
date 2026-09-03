"""Self-Evolving LLM-Wiki correction loop tests (TEST 1-35).

Covers Loop B (Wiki Compiler Self-Correction): persistent Error Book,
typed taxonomy, lifecycle (OPEN/CLOSED/reopen), structural + semantic
validation, active-constraint injection, atomic persistence, repair
ledger, and the hard authority boundaries (Error Book never enters
ResearchRun JSON or WikiProjection; existing Wiki prose is not a semantic
source; full rebuild preserved).

All tests are deterministic and offline: fake providers, no LLM, no
network. Semantic validation is exercised through typed
``submit_semantic_validation`` calls with host-supplied issues.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness_support as support  # noqa: E402

from my_search_harness.domain.model import (  # noqa: E402
    CompletionVerdict,
    GroundedStatement,
    PaperAnalysis,
)
from my_search_harness.runtime.commands import (  # noqa: E402
    PutApproachFamily,
    PutLandscapeFinding,
    PutOpenProblem,
    PutPaperAnalysis,
    ResearchMutationBatch,
)
from my_search_harness.runtime.wiki import (  # noqa: E402
    LocalWikiPublisher,
    WikiAreaDraft,
    WikiBuildError,
    WikiPageDraft,
    WikiProvenanceRef,
    WikiSourceRun,
)
from my_search_harness.runtime.wiki_error_book import (  # noqa: E402
    CLEAN_THRESHOLD,
    CorruptErrorBookError,
    WikiErrorBook,
    WikiErrorBookSnapshot,
    WikiErrorBookStore,
    WikiErrorCategory,
    WikiErrorEntry,
    WikiValidationIssue,
    WIKI_CONSTRAINTS,
)


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------


def _drive_run_to_delivery(runtime: "support.LocalV1Runtime") -> tuple[str, str, str, str]:
    """Drive a fresh run to DELIVERY with CompletionPassBasis.

    Returns ``(run_id, approach_ref, finding_ref, problem_ref)`` so tests
    can build Wiki pages that reference accepted Research objects.
    """

    run_id = support.create_run(runtime, mission="wiki self-evolution test")
    revision = support.initial_revision(runtime, run_id)
    revision = support.retain_two_papers(runtime, run_id, revision)

    view = runtime.researcher.view(run_id)
    paper_refs = tuple(paper.ref for paper in view.papers.items)

    # Deep-read each retained paper so a PaperAnalysis can be synthesized.
    assignments = []
    for paper_ref in paper_refs:
        assignment = runtime.researcher.create_reading_assignment(
            run_id, revision, paper_ref, focus="analysis"
        )
        assignments.append(assignment)
        runtime.deep_reader.submit_result(
            assignment.assignment_ref, support.make_deep_read_result()
        )

    puts: list = []
    for assignment in assignments:
        stored = runtime.researcher.get_reading_result(
            run_id, assignment.assignment_ref
        )
        understanding = stored.result.paper_understanding
        puts.append(
            PutPaperAnalysis(
                paper_ref=assignment.paper_ref,
                analysis=PaperAnalysis(
                    summary=understanding.summary,
                    relevance_to_run=understanding.relevance_to_current_question,
                    contributions=understanding.contributions,
                    key_results=understanding.key_results,
                    limitations=understanding.limitations,
                ),
            )
        )
    puts.append(
        PutApproachFamily(
            name="Test Approach",
            core_idea="a representative core idea",
            representative_paper_refs=frozenset(paper_refs),
            approach_ref="@approach",
        )
    )
    puts.append(
        PutLandscapeFinding(
            statement="A test landscape finding with material conditions.",
            approach_refs=frozenset({"@approach"}),
            finding_ref="@finding",
        )
    )
    puts.append(
        PutOpenProblem(
            statement="An open problem statement.",
            approach_refs=frozenset({"@approach"}),
            problem_ref="@problem",
        )
    )
    result = runtime.researcher.apply_research_mutation(
        run_id, revision, ResearchMutationBatch(puts=tuple(puts))
    )
    revision = result.state_revision
    approach_ref = result.created_refs["@approach"]
    finding_ref = result.created_refs["@finding"]
    problem_ref = result.created_refs["@problem"]

    completion = runtime.researcher.request_completion_check(
        run_id, revision, "wiki self-evolution test"
    )
    runtime.completion_checker.submit_completion_check(
        run_id,
        completion.state_revision,
        completion.completion_check_ref,
        CompletionVerdict.PASS,
        ("test requirements met",),
    )
    return run_id, approach_ref, finding_ref, problem_ref


def _make_clean_areas(
    run_id: str, approach_ref: str, finding_ref: str, problem_ref: str
) -> tuple[WikiAreaDraft, ...]:
    """A structurally and semantically clean Wiki draft for one run."""

    page_finding = WikiPageDraft(
        slug="key-finding",
        title="Key Finding",
        markdown=(
            "# Key Finding\n\nThe accepted finding describes a material condition. "
            "It remains conditional on the studied setting."
        ),
        contributing_refs=(
            WikiProvenanceRef(run_id=run_id, research_ref=finding_ref),
        ),
    )
    page_approach = WikiPageDraft(
        slug="approach",
        title="Approach",
        markdown="# Approach\n\nThe representative approach is described here.",
        contributing_refs=(
            WikiProvenanceRef(run_id=run_id, research_ref=approach_ref),
        ),
    )
    area = WikiAreaDraft(
        slug="landscape",
        title="Landscape",
        scope="The research landscape for this run.",
        pages=(page_finding, page_approach),
    )
    return (area,)


def _make_source_runs(runtime: "support.LocalV1Runtime", run_id: str) -> tuple[WikiSourceRun, ...]:
    return runtime.wiki.project().source_runs


def _semantic_issue(
    category: WikiErrorCategory,
    run_id: str,
    research_ref: str,
    *,
    observation: str = "semantic violation",
    area_slug: str = "landscape",
    page_slug: str = "key-finding",
) -> WikiValidationIssue:
    return WikiValidationIssue(
        category=category,
        layer="semantic",
        observation=observation,
        area_slug=area_slug,
        page_slug=page_slug,
        page_path=f"areas/{area_slug}/{page_slug}.md",
        contributing_refs=(
            WikiProvenanceRef(run_id=run_id, research_ref=research_ref),
        ),
    )


# ---------------------------------------------------------------------------
# TEST 1-2: backward compatibility + only accepted runs project
# ---------------------------------------------------------------------------


class BackwardCompatibilityTests(support.TempWorkspaceTestCase):
    """TEST 1-2: old workspace without error_book works; only accepted runs project."""

    def test_old_workspace_without_error_book_works(self) -> None:  # TEST 1
        # A fresh workspace has no error_book.json. The Wiki service must
        # still project, query, and publish without an Error Book.
        run_id, _, _, _ = _drive_run_to_delivery(self.runtime)
        projection = self.runtime.wiki.project()
        self.assertTrue(all(r.run_id == run_id for r in projection.source_runs))
        # No Error Book file yet.
        self.assertFalse(
            (self.workspace / "wiki" / "error_book.json").exists()
        )

    def test_only_accepted_runs_project(self) -> None:  # TEST 2
        # A run still in RESEARCH (not DELIVERY/CLOSED) is absent from the
        # Wiki projection. Only CompletionPassBasis-bearing runs appear.
        run_id = support.create_run(self.runtime, mission="unaccepted run")
        projection = self.runtime.wiki.project()
        self.assertFalse(
            any(r.run_id == run_id for r in projection.source_runs)
        )


# ---------------------------------------------------------------------------
# TEST 3-6: structural validation + invalid draft does not move pointer
# ---------------------------------------------------------------------------


class StructuralValidationTests(support.TempWorkspaceTestCase):
    """TEST 3-6: structural issue categories + invalid draft doesn't publish."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.areas = _make_clean_areas(
            self.run_id, self.approach_ref, self.finding_ref, self.problem_ref
        )
        self.source_runs = _make_source_runs(self.runtime, self.run_id)

    def test_invalid_provenance_caught(self) -> None:  # TEST 3
        bad_ref = WikiProvenanceRef(
            run_id=self.run_id, research_ref="paper_deadbeef-dead-dead-dead-deadbeefdead"
        )
        bad_page = WikiPageDraft(
            slug="bad",
            title="Bad",
            markdown="# Bad\n\nreferences a non-accepted ref.",
            contributing_refs=(bad_ref,),
        )
        bad_area = WikiAreaDraft(
            slug="bad-area", title="Bad", scope="bad", pages=(bad_page,)
        )
        issues = LocalWikiPublisher.collect_structural_issues(
            (bad_area,), self.runtime.wiki.project()
        )
        categories = {issue.category for issue in issues}
        self.assertIn(WikiErrorCategory.INVALID_PROVENANCE, categories)

    def test_duplicate_slug_caught(self) -> None:  # TEST 4
        page_a = WikiPageDraft(
            slug="dup", title="A", markdown="# A", contributing_refs=(
                WikiProvenanceRef(run_id=self.run_id, research_ref=self.finding_ref),
            )
        )
        page_b = WikiPageDraft(
            slug="dup", title="B", markdown="# B", contributing_refs=(
                WikiProvenanceRef(run_id=self.run_id, research_ref=self.approach_ref),
            )
        )
        dup_area = WikiAreaDraft(
            slug="dup-area", title="Dup", scope="dup", pages=(page_a, page_b)
        )
        issues = LocalWikiPublisher.collect_structural_issues(
            (dup_area,), self.runtime.wiki.project()
        )
        categories = {issue.category for issue in issues}
        self.assertIn(WikiErrorCategory.DUPLICATE_SLUG, categories)

    def test_internal_ref_leak_caught(self) -> None:  # TEST 5
        # Markdown exposing a raw internal stable ref (matching the
        # _INTERNAL_REF regex) must be flagged as INTERNAL_REF_LEAK.
        leaky = WikiPageDraft(
            slug="leak",
            title="Leak",
            markdown=(
                "# Leak\n\nSee finding_12345678-1234-4321-8765-abcdef123456 for detail."
            ),
            contributing_refs=(
                WikiProvenanceRef(run_id=self.run_id, research_ref=self.finding_ref),
            ),
        )
        leaky_area = WikiAreaDraft(
            slug="leak-area", title="Leak", scope="leak", pages=(leaky,)
        )
        issues = LocalWikiPublisher.collect_structural_issues(
            (leaky_area,), self.runtime.wiki.project()
        )
        categories = {issue.category for issue in issues}
        self.assertIn(WikiErrorCategory.INTERNAL_REF_LEAK, categories)

    def test_invalid_draft_does_not_move_pointer(self) -> None:  # TEST 6
        # Publish a clean build first so a current pointer exists.
        self.runtime.wiki.submit_semantic_validation(
            "attempt-1", self.areas, ()
        )
        self.runtime.wiki.publish(self.source_runs, self.areas)
        manifest_before = self.runtime.wiki.query("Finding").page_hits

        # Now attempt to publish an invalid draft. It must raise and the
        # published pointer must not move.
        bad_ref = WikiProvenanceRef(
            run_id=self.run_id, research_ref="paper_deadbeef-dead-dead-dead-deadbeefdead"
        )
        bad_page = WikiPageDraft(
            slug="bad", title="Bad", markdown="# Bad",
            contributing_refs=(bad_ref,),
        )
        bad_area = WikiAreaDraft(
            slug="bad-area", title="Bad", scope="bad", pages=(bad_page,)
        )
        with self.assertRaises(WikiBuildError):
            self.runtime.wiki.publish(self.source_runs, (bad_area,))
        # The published Wiki is unchanged.
        manifest_after = self.runtime.wiki.query("Finding").page_hits
        self.assertEqual(manifest_before, manifest_after)


# ---------------------------------------------------------------------------
# TEST 7-11: Error Book lifecycle + active constraints
# ---------------------------------------------------------------------------


class ErrorBookLifecycleTests(support.TempWorkspaceTestCase):
    """TEST 7-11: OPEN creation, recurrence, samples, sample-fixed, active constraints."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.ref = WikiProvenanceRef(
            run_id=self.run_id, research_ref=self.finding_ref
        )

    def _issue(self, category: WikiErrorCategory, **kwargs) -> WikiValidationIssue:
        return WikiValidationIssue(
            category=category,
            layer="structural",
            observation="test observation",
            contributing_refs=(self.ref,),
            **kwargs,
        )

    def test_open_entry_created_on_first_occurrence(self) -> None:  # TEST 7
        self.runtime.wiki.publish  # ensure service exists
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (self._issue(WikiErrorCategory.INVALID_PROVENANCE),),
            build_attempt_id="b1",
        )
        snap = error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.INVALID_PROVENANCE
        )
        self.assertEqual(entry.status, "OPEN")
        self.assertEqual(entry.occurrence_count, 1)
        self.assertEqual(entry.pass_count, 0)
        self.assertEqual(len(entry.samples), 1)

    def test_recurrence_updates_same_entry(self) -> None:  # TEST 8
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (self._issue(WikiErrorCategory.DUPLICATE_SLUG),),
            build_attempt_id="b1",
        )
        error_book.record_issues(
            (self._issue(WikiErrorCategory.DUPLICATE_SLUG),),
            build_attempt_id="b2",
        )
        snap = error_book.snapshot()
        entries = [
            e for e in snap.entries if e.category is WikiErrorCategory.DUPLICATE_SLUG
        ]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry.occurrence_count, 2)
        self.assertEqual(entry.pass_count, 0)
        self.assertEqual(len(entry.samples), 2)

    def test_samples_are_independent_occurrences(self) -> None:  # TEST 9
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (self._issue(WikiErrorCategory.INTERNAL_REF_LEAK),),
            build_attempt_id="b1",
        )
        error_book.record_issues(
            (self._issue(WikiErrorCategory.INTERNAL_REF_LEAK),),
            build_attempt_id="b2",
        )
        snap = error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.INTERNAL_REF_LEAK
        )
        ids = {s.sample_id for s in entry.samples}
        self.assertEqual(len(ids), 2)

    def test_sample_fixed_does_not_close_entry(self) -> None:  # TEST 10
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (self._issue(WikiErrorCategory.INVALID_PROVENANCE),),
            build_attempt_id="b1",
        )
        snap = error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.INVALID_PROVENANCE
        )
        sample_id = entry.samples[0].sample_id
        error_book.mark_sample_fixed(
            f"WE-{WikiErrorCategory.INVALID_PROVENANCE.value}",
            sample_id,
            build_attempt_id="b2",
        )
        snap2 = error_book.snapshot()
        entry2 = next(
            e for e in snap2.entries if e.category is WikiErrorCategory.INVALID_PROVENANCE
        )
        self.assertEqual(entry2.status, "OPEN")
        fixed_sample = next(s for s in entry2.samples if s.sample_id == sample_id)
        self.assertTrue(fixed_sample.fixed)

    def test_active_constraints_are_open_only(self) -> None:  # TEST 11
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (self._issue(WikiErrorCategory.INVALID_PROVENANCE),),
            build_attempt_id="b1",
        )
        # Close it by recording CLEAN_THRESHOLD clean rounds.
        for _ in range(CLEAN_THRESHOLD):
            error_book.record_clean(
                (WikiErrorCategory.INVALID_PROVENANCE,), build_attempt_id="b-clean"
            )
        # Record a different OPEN issue.
        error_book.record_issues(
            (self._issue(WikiErrorCategory.DUPLICATE_SLUG),),
            build_attempt_id="b2",
        )
        active = error_book.active_constraints()
        active_categories = {c.category for c in active}
        self.assertIn(WikiErrorCategory.DUPLICATE_SLUG, active_categories)
        self.assertNotIn(WikiErrorCategory.INVALID_PROVENANCE, active_categories)


# ---------------------------------------------------------------------------
# TEST 12-14: pass_count, CLOSE at threshold, reopen
# ---------------------------------------------------------------------------


class CloseAndReopenTests(support.TempWorkspaceTestCase):
    """TEST 12-14: pass_count increment, CLOSE at threshold, reopen on recurrence."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, _, self.finding_ref, _ = _drive_run_to_delivery(self.runtime)
        self.ref = WikiProvenanceRef(
            run_id=self.run_id, research_ref=self.finding_ref
        )
        self.error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]

    def test_pass_count_increments_on_clean(self) -> None:  # TEST 12
        self.error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="occurrence",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b1",
        )
        self.error_book.record_clean(
            (WikiErrorCategory.INVALID_PROVENANCE,), build_attempt_id="c1"
        )
        snap = self.error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.INVALID_PROVENANCE
        )
        self.assertEqual(entry.pass_count, 1)
        self.assertEqual(entry.status, "OPEN")

    def test_entry_closes_at_threshold(self) -> None:  # TEST 13
        self.error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.DUPLICATE_SLUG,
                    layer="structural",
                    observation="occurrence",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b1",
        )
        for _ in range(CLEAN_THRESHOLD):
            self.error_book.record_clean(
                (WikiErrorCategory.DUPLICATE_SLUG,), build_attempt_id="c"
            )
        snap = self.error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.DUPLICATE_SLUG
        )
        self.assertEqual(entry.status, "CLOSED")
        self.assertIsNotNone(entry.closed_at)

    def test_closed_entry_reopens_on_recurrence(self) -> None:  # TEST 14
        self.error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INTERNAL_REF_LEAK,
                    layer="structural",
                    observation="occurrence",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b1",
        )
        for _ in range(CLEAN_THRESHOLD):
            self.error_book.record_clean(
                (WikiErrorCategory.INTERNAL_REF_LEAK,), build_attempt_id="c"
            )
        # Recurrence after closure reopens the entry.
        self.error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INTERNAL_REF_LEAK,
                    layer="structural",
                    observation="recurrence",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b2",
        )
        snap = self.error_book.snapshot()
        entry = next(
            e for e in snap.entries if e.category is WikiErrorCategory.INTERNAL_REF_LEAK
        )
        self.assertEqual(entry.status, "OPEN")
        self.assertEqual(entry.occurrence_count, 2)
        self.assertEqual(entry.pass_count, 0)
        self.assertIsNone(entry.closed_at)


# ---------------------------------------------------------------------------
# TEST 15-18: persistence + corrupt-file fail-closed + repair ledger
# ---------------------------------------------------------------------------


class PersistenceTests(support.TempWorkspaceTestCase):
    """TEST 15-18: save/reload, atomic persistence, corrupt fails closed, ledger append-only."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, _, self.finding_ref, _ = _drive_run_to_delivery(self.runtime)
        self.ref = WikiProvenanceRef(
            run_id=self.run_id, research_ref=self.finding_ref
        )

    def test_save_and_reload_preserves_state(self) -> None:  # TEST 15
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="persist me",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b1",
        )
        # Reload from disk into a fresh WikiErrorBook on the same store path.
        store = WikiErrorBookStore(self.workspace / "wiki")
        reloaded = WikiErrorBook(store)
        snap = reloaded.snapshot()
        entry = next(
            (e for e in snap.entries if e.category is WikiErrorCategory.INVALID_PROVENANCE),
            None,
        )
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry.occurrence_count, 1)
        self.assertEqual(entry.status, "OPEN")

    def test_atomic_persistence_does_not_corrupt(self) -> None:  # TEST 16
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        for i in range(5):
            error_book.record_issues(
                (
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation=f"occurrence {i}",
                        contributing_refs=(self.ref,),
                    ),
                ),
                build_attempt_id=f"b{i}",
            )
        # The on-disk JSON must be valid and parseable.
        raw = (self.workspace / "wiki" / "error_book.json").read_text(encoding="utf-8")
        payload = json.loads(raw)
        self.assertIn("entries", payload)

    def test_corrupt_error_book_fails_closed(self) -> None:  # TEST 17
        # Write a corrupt error_book.json and confirm a fresh store raises
        # CorruptErrorBookError rather than silently initializing empty.
        wiki_dir = self.workspace / "wiki"
        wiki_dir.mkdir(parents=True, exist_ok=True)
        (wiki_dir / "error_book.json").write_text("{not valid json", encoding="utf-8")
        store = WikiErrorBookStore(wiki_dir)
        with self.assertRaises(CorruptErrorBookError):
            store.load()

    def test_repair_ledger_is_append_only(self) -> None:  # TEST 18
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="first",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b1",
        )
        ledger_path = self.workspace / "wiki" / "repair_ledger.jsonl"
        first_lines = ledger_path.read_text(encoding="utf-8").splitlines()
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="second",
                    contributing_refs=(self.ref,),
                ),
            ),
            build_attempt_id="b2",
        )
        second_lines = ledger_path.read_text(encoding="utf-8").splitlines()
        # Append-only: the first lines are still present and unchanged.
        self.assertEqual(second_lines[: len(first_lines)], first_lines)
        self.assertGreater(len(second_lines), len(first_lines))


# ---------------------------------------------------------------------------
# TEST 19-24: semantic validation boundary
# ---------------------------------------------------------------------------


class SemanticValidationTests(support.TempWorkspaceTestCase):
    """TEST 19-24: semantic issues bind page+refs; categories block publish; repair→revalidate→publish."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.areas = _make_clean_areas(
            self.run_id, self.approach_ref, self.finding_ref, self.problem_ref
        )
        self.source_runs = _make_source_runs(self.runtime, self.run_id)

    def test_semantic_issue_binds_page_and_refs(self) -> None:  # TEST 19
        # A semantic issue must carry page + contributing_refs from the draft.
        issue = _semantic_issue(
            WikiErrorCategory.CONDITIONAL_TO_UNIVERSAL,
            self.run_id,
            self.finding_ref,
        )
        self.assertEqual(issue.layer, "semantic")
        self.assertEqual(issue.area_slug, "landscape")
        self.assertEqual(issue.page_slug, "key-finding")
        self.assertTrue(issue.contributing_refs)

    def test_conditional_to_universal_blocks_publish(self) -> None:  # TEST 20
        issue = _semantic_issue(
            WikiErrorCategory.CONDITIONAL_TO_UNIVERSAL,
            self.run_id,
            self.finding_ref,
        )
        result = self.runtime.wiki.submit_semantic_validation(
            "attempt-blocked", self.areas, (issue,)
        )
        self.assertEqual(result.status, "BLOCKED")
        self.assertGreaterEqual(result.recorded_issue_count, 1)
        with self.assertRaises(WikiBuildError):
            self.runtime.wiki.publish(self.source_runs, self.areas)

    def test_disagreement_flattened_blocks_publish(self) -> None:  # TEST 21
        issue = _semantic_issue(
            WikiErrorCategory.DISAGREEMENT_FLATTENED,
            self.run_id,
            self.finding_ref,
        )
        result = self.runtime.wiki.submit_semantic_validation(
            "attempt-blocked", self.areas, (issue,)
        )
        self.assertEqual(result.status, "BLOCKED")
        with self.assertRaises(WikiBuildError):
            self.runtime.wiki.publish(self.source_runs, self.areas)

    def test_unsupported_synthesis_blocks_publish(self) -> None:  # TEST 22
        issue = _semantic_issue(
            WikiErrorCategory.UNSUPPORTED_SYNTHESIS,
            self.run_id,
            self.finding_ref,
        )
        result = self.runtime.wiki.submit_semantic_validation(
            "attempt-blocked", self.areas, (issue,)
        )
        self.assertEqual(result.status, "BLOCKED")
        with self.assertRaises(WikiBuildError):
            self.runtime.wiki.publish(self.source_runs, self.areas)

    def test_correct_conditional_wiki_not_false_positive(self) -> None:  # TEST 23
        # The clean draft preserves the conditional; a clean semantic
        # validation must return CLEAN and authorize publish.
        result = self.runtime.wiki.submit_semantic_validation(
            "attempt-clean", self.areas, ()
        )
        self.assertEqual(result.status, "CLEAN")
        self.assertEqual(result.recorded_issue_count, 0)
        publish_result = self.runtime.wiki.publish(self.source_runs, self.areas)
        self.assertIsNotNone(publish_result.manifest)

    def test_semantic_repair_then_revalidate_then_publish(self) -> None:  # TEST 24
        # First attempt: blocked by a semantic issue.
        issue = _semantic_issue(
            WikiErrorCategory.CONDITIONAL_TO_UNIVERSAL,
            self.run_id,
            self.finding_ref,
        )
        blocked = self.runtime.wiki.submit_semantic_validation(
            "attempt-1", self.areas, (issue,)
        )
        self.assertEqual(blocked.status, "BLOCKED")
        # Repair: re-validate the same clean draft with no issues.
        clean = self.runtime.wiki.submit_semantic_validation(
            "attempt-2", self.areas, ()
        )
        self.assertEqual(clean.status, "CLEAN")
        # Now publish must succeed.
        publish_result = self.runtime.wiki.publish(self.source_runs, self.areas)
        self.assertIsNotNone(publish_result.manifest)


# ---------------------------------------------------------------------------
# TEST 25-26: clean build advances lifecycle + build_context API
# ---------------------------------------------------------------------------


class CleanBuildAndContextTests(support.TempWorkspaceTestCase):
    """TEST 25-26: clean build advances lifecycle; active constraint via build_context."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.areas = _make_clean_areas(
            self.run_id, self.approach_ref, self.finding_ref, self.problem_ref
        )
        self.source_runs = _make_source_runs(self.runtime, self.run_id)

    def test_clean_build_advances_lifecycle(self) -> None:  # TEST 25
        # Seed an OPEN structural entry, then do a full clean publish which
        # records a clean structural cycle and advances pass_count.
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.DUPLICATE_SLUG,
                    layer="structural",
                    observation="seed",
                    contributing_refs=(
                        WikiProvenanceRef(
                            run_id=self.run_id, research_ref=self.finding_ref
                        ),
                    ),
                ),
            ),
            build_attempt_id="seed",
        )
        self.runtime.wiki.submit_semantic_validation("attempt", self.areas, ())
        self.runtime.wiki.publish(self.source_runs, self.areas)
        snap = error_book.snapshot()
        entry = next(
            (e for e in snap.entries if e.category is WikiErrorCategory.DUPLICATE_SLUG),
            None,
        )
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry.pass_count, 1)

    def test_active_constraint_read_via_build_context(self) -> None:  # TEST 26
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="seed for context",
                    contributing_refs=(
                        WikiProvenanceRef(
                            run_id=self.run_id, research_ref=self.finding_ref
                        ),
                    ),
                ),
            ),
            build_attempt_id="seed",
        )
        context = self.runtime.wiki.build_context()
        active = context.active_constraints
        categories = {c.category for c in active}
        self.assertIn(WikiErrorCategory.INVALID_PROVENANCE, categories)
        # The constraint text must be the fixed protocol-guard text.
        constraint = next(c for c in active if c.category is WikiErrorCategory.INVALID_PROVENANCE)
        self.assertEqual(constraint.constraint_text, WIKI_CONSTRAINTS[WikiErrorCategory.INVALID_PROVENANCE])


# ---------------------------------------------------------------------------
# TEST 27-30: authority boundaries
# ---------------------------------------------------------------------------


class AuthorityBoundaryTests(support.TempWorkspaceTestCase):
    """TEST 27-30: WikiProjection has no Error Book field; Error Book never mutates ResearchRun; existing prose not semantic input; full rebuild preserved."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.areas = _make_clean_areas(
            self.run_id, self.approach_ref, self.finding_ref, self.problem_ref
        )
        self.source_runs = _make_source_runs(self.runtime, self.run_id)

    def test_wiki_projection_has_no_error_book_field(self) -> None:  # TEST 27
        from my_search_harness.runtime.wiki import WikiProjection

        projection = self.runtime.wiki.project()
        # WikiProjection dataclass fields must not include any Error Book.
        field_names = {f.name for f in projection.__dataclass_fields__.values()}
        self.assertNotIn("error_book", field_names)
        self.assertNotIn("active_constraints", field_names)
        self.assertEqual(
            field_names, {"source_runs", "runs", "existing_layout"}
        )

    def test_error_book_never_mutates_research_run(self) -> None:  # TEST 28
        # Record issues + clean cycles, then confirm the run's persisted
        # JSON has no Error Book artifacts and the state_revision is
        # unchanged by Error Book operations.
        error_book: WikiErrorBook = self.runtime.wiki._error_book  # type: ignore[attr-defined]
        revision_before = self.runtime.delivery.view(self.run_id).state_revision
        error_book.record_issues(
            (
                WikiValidationIssue(
                    category=WikiErrorCategory.INVALID_PROVENANCE,
                    layer="structural",
                    observation="must not touch the run",
                    contributing_refs=(
                        WikiProvenanceRef(
                            run_id=self.run_id, research_ref=self.finding_ref
                        ),
                    ),
                ),
            ),
            build_attempt_id="b1",
        )
        revision_after = self.runtime.delivery.view(self.run_id).state_revision
        self.assertEqual(revision_before, revision_after)
        # The run's persisted JSON (state.json) has no Error Book artifacts.
        run_dir = self.workspace / "runs" / self.run_id
        run_json = json.loads(
            (run_dir / "state.json").read_text(encoding="utf-8")
        )
        self.assertNotIn("error_book", run_json)
        self.assertNotIn("wiki_error_book", run_json)

    def test_existing_wiki_prose_not_semantic_input(self) -> None:  # TEST 29
        # Publish a clean build, then confirm semantic_validation_input
        # returns only page markdown + accepted object JSON behind the
        # page's contributing_refs — NOT previously-published Wiki prose.
        self.runtime.wiki.submit_semantic_validation("attempt", self.areas, ())
        self.runtime.wiki.publish(self.source_runs, self.areas)
        sv_input = self.runtime.wiki.semantic_validation_input(self.areas)
        # Each page's accepted_object_json comes from the Research State
        # (inspect), not from the published Wiki build directory.
        for page in sv_input.pages:
            for obj_json in page.accepted_object_json:
                obj = json.loads(obj_json)
                self.assertIn("ref", obj)
                self.assertIn("kind", obj)
                self.assertIn("value", obj)
                # The accepted object ref must be one of the page's
                # contributing_refs research_refs.
                page_refs = {
                    r.research_ref for r in page.contributing_refs
                }
                self.assertIn(obj["ref"], page_refs)

    def test_full_rebuild_preserved(self) -> None:  # TEST 30
        # Wiki publication is a full rebuild: publishing twice with the
        # same draft produces equivalent manifests, and the old build is
        # not incrementally patched.
        self.runtime.wiki.submit_semantic_validation("attempt", self.areas, ())
        first = self.runtime.wiki.publish(self.source_runs, self.areas)
        # Re-validate + re-publish.
        self.runtime.wiki.submit_semantic_validation("attempt-2", self.areas, ())
        second = self.runtime.wiki.publish(self.source_runs, self.areas)
        self.assertEqual(first.manifest.areas, second.manifest.areas)
        self.assertEqual(
            [p.path for p in first.manifest.pages],
            [p.path for p in second.manifest.pages],
        )


# ---------------------------------------------------------------------------
# TEST 31-33: wiki query/inspect/projection still work
# ---------------------------------------------------------------------------


class WikiObservationRegressionTests(support.TempWorkspaceTestCase):
    """TEST 31-33: wiki-query/inspect/projection still work after the new loop."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id, self.approach_ref, self.finding_ref, self.problem_ref = (
            _drive_run_to_delivery(self.runtime)
        )
        self.areas = _make_clean_areas(
            self.run_id, self.approach_ref, self.finding_ref, self.problem_ref
        )
        self.source_runs = _make_source_runs(self.runtime, self.run_id)

    def test_wiki_query_works(self) -> None:  # TEST 31
        self.runtime.wiki.submit_semantic_validation("attempt", self.areas, ())
        self.runtime.wiki.publish(self.source_runs, self.areas)
        result = self.runtime.wiki.query("Finding")
        self.assertTrue(any("finding" in h.title.lower() for h in result.page_hits))

    def test_wiki_inspect_works(self) -> None:  # TEST 32
        inspect_result = self.runtime.wiki.inspect(
            self.run_id, (self.finding_ref,)
        )
        self.assertTrue(
            any(obj.ref == self.finding_ref for obj in inspect_result.objects)
        )

    def test_wiki_projection_works(self) -> None:  # TEST 33
        projection = self.runtime.wiki.project()
        self.assertTrue(
            any(r.run_id == self.run_id for r in projection.runs)
        )
        run_proj = next(r for r in projection.runs if r.run_id == self.run_id)
        self.assertTrue(run_proj.findings)


# ---------------------------------------------------------------------------
# TEST 34-35: existing wiki + runtime tests don't regress
# ---------------------------------------------------------------------------


class NoRegressionTests(support.TempWorkspaceTestCase):
    """TEST 34-35: the new loop does not break existing wiki/runtime behavior."""

    def test_wiki_service_without_error_book_behaves_as_before(self) -> None:  # TEST 34
        # Construct a WikiService without an Error Book and confirm
        # publish still works (backward compat, §26).
        from my_search_harness.runtime.wiki import WikiService

        run_id, approach_ref, finding_ref, problem_ref = _drive_run_to_delivery(
            self.runtime
        )
        areas = _make_clean_areas(run_id, approach_ref, finding_ref, problem_ref)
        source_runs = _make_source_runs(self.runtime, run_id)
        # Build a service with no Error Book pointing at the same publisher.
        publisher = LocalWikiPublisher(self.workspace / "wiki")
        from my_search_harness.runtime.wiki import WikiProjectionService
        from my_search_harness.runtime.context import ContextProjectionService
        from my_search_harness.runtime.persistence import JsonResearchRunRepository

        repo = JsonResearchRunRepository(self.workspace / "runs")
        service = WikiService(
            WikiProjectionService(
                repo, ContextProjectionService(repo)
            ),
            publisher,
            error_book=None,
        )
        self.assertFalse(service.has_error_book)
        # Without an Error Book, publish does not require a clean semantic
        # validation attempt — it behaves exactly as before.
        result = service.publish(source_runs, areas)
        self.assertIsNotNone(result.manifest)

    def test_runtime_services_still_exposed(self) -> None:  # TEST 35
        # The runtime still exposes all the services the rest of the
        # system depends on, and the Wiki service carries the Error Book.
        self.assertTrue(self.runtime.wiki.has_error_book)
        self.assertIsNotNone(self.runtime.wiki.error_book_snapshot())
        self.assertIsNotNone(self.runtime.researcher)
        self.assertIsNotNone(self.runtime.completion_checker)
        self.assertIsNotNone(self.runtime.delivery)


if __name__ == "__main__":
    unittest.main()
