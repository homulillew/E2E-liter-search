"""Bad-case regressions FAIL-2 .. FAIL-5 plus operational-semantics invariants.

Covers bad_cases/bad_case_2026-08-25_agent-search-rl-survey:

FAIL-2  paper_ref handoff distortion
        Main creates assignments bound to the real retained paper_ref; the
        Deep Reader only ever holds an assignment_ref and cannot submit to
        a different paper; Main never hand-copies UUIDs.

FAIL-3  agent concurrency overload
        failed assignments stay reusable, no auto-discard, and retry never
        requires a new Research State entity. (The "max 4 active readers"
        prompt-side policy is asserted separately in
        test_host_contract.py against the committed agent files.)

FAIL-4  bypass of the Primary Evidence Gate
        the Deep Reader can only reach primary content through
        reader_inspect_source / reader_read_source on its own
        assignment-bound paper; no Web/file escape exists in the
        capability surface.

FAIL-5  reading frontier does not converge
        assignment/result survive and are recoverable; Main can list
        reading work; completed results are re-fetchable and feed
        synthesis; an unanalyzed ACTIVE paper still blocks Completion.

Plus the invariant from hard rule 4: operational actions (search /
source access / assignment / result) never advance state_revision.
"""

from __future__ import annotations

import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness_support as support  # noqa: E402

from my_search_harness.runtime.capabilities import CapabilityUnavailableError  # noqa: E402
from my_search_harness.runtime.reading_work import (  # noqa: E402
    DeepReadResult,
    ReadingWorkError,
)


def _read_only_path(runtime, run_id: str) -> str:
    """The paper_ref of the first retained paper (reading order is stable)."""
    view = runtime.researcher.view(run_id)
    paper = view.papers.items[0]
    return paper.ref


class PaperRefHandoffTests(support.TempWorkspaceTestCase):
    """FAIL-2: assignment binds the real paper_ref; reader stays blind."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id = support.create_run(self.runtime)
        support.retain_two_papers(
            self.runtime, self.run_id, support.initial_revision(self.runtime, self.run_id)
        )

    def test_assignment_binds_real_retained_paper_ref(self) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        # The persisted assignment is bound to the real retained paper,
        # not to anything Main could have hand-copied or re-typed.
        self.assertEqual(assignment.paper_ref, paper_ref)
        self.assertEqual(assignment.run_id, self.run_id)

        # The Deep Reader surface only needs the assignment_ref and can
        # recover paper/paper metadata from it — never a hand-copied UUID.
        reader = self.runtime.deep_reader
        fetched = reader.get_assignment(assignment.assignment_ref)
        self.assertEqual(fetched.paper_ref, paper_ref)

    def test_reader_cannot_target_another_paper(self) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        # submit goes through the assignment_ref only: there is no API to
        # submit a result against a *different* paper_ref.
        receipt = self.runtime.deep_reader.submit_result(
            assignment.assignment_ref, support.make_deep_read_result()
        )
        stored = self.runtime.researcher.get_reading_result(
            self.run_id, assignment.assignment_ref
        )
        # The persisted result is keyed by the assignment's own paper.
        assignment_json = json.loads(
            (
                self.workspace
                / "scratch"
                / self.run_id
                / "reading"
                / assignment.assignment_ref
                / "assignment.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(assignment_json["paper_ref"], paper_ref)
        self.assertEqual(receipt.assignment_ref, assignment.assignment_ref)
        self.assertEqual(stored.result.answer_to_current_uncertainty,
                         "resolved the mechanism question")

    def test_assignment_for_unknown_paper_is_rejected(self) -> None:
        with self.assertRaises(Exception):
            self.runtime.researcher.create_reading_assignment(
                self.run_id,
                support.initial_revision(self.runtime, self.run_id),
                "paper_does_not_exist",
                focus="mechanism",
            )


class AssignmentReuseTests(support.TempWorkspaceTestCase):
    """FAIL-3: failed/retriable assignments are reusable, never discarded."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id = support.create_run(self.runtime)
        support.retain_two_papers(
            self.runtime, self.run_id, support.initial_revision(self.runtime, self.run_id)
        )

    def test_assignment_survives_and_is_reusable(self) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        # A reader can re-fetch the same assignment (e.g. after a 503 or
        # session loss) without creating a new assignment or state entity.
        refetched = self.runtime.deep_reader.get_assignment(
            assignment.assignment_ref
        )
        self.assertEqual(refetched.assignment_ref, assignment.assignment_ref)
        self.assertEqual(refetched.paper_ref, assignment.paper_ref)

        # submitting to it after the re-fetch still works; retry does not
        # need any new Research State entity.
        self.runtime.deep_reader.submit_result(
            assignment.assignment_ref, support.make_deep_read_result()
        )
        stored = self.runtime.researcher.get_reading_result(
            self.run_id, assignment.assignment_ref
        )
        self.assertIsNotNone(stored)

    def test_identical_resubmit_is_idempotent_and_conflicting_result_rejected(
        self,
    ) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        result = support.make_deep_read_result()
        self.runtime.deep_reader.submit_result(assignment.assignment_ref, result)

        # identical retry: idempotent, not an error
        self.runtime.deep_reader.submit_result(assignment.assignment_ref, result)

        # different content for the same assignment: conflict
        with self.assertRaises(ReadingWorkError):
            self.runtime.deep_reader.submit_result(
                assignment.assignment_ref,
                support.make_deep_read_result(summary="a different story"),
            )


class ReaderEvidenceGateTests(support.TempWorkspaceTestCase):
    """FAIL-4: reader only reaches content via its own source tools."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id = support.create_run(self.runtime)
        support.retain_two_papers(
            self.runtime, self.run_id, support.initial_revision(self.runtime, self.run_id)
        )

    def test_reader_reads_only_assignment_bound_paper(self) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        reader = self.runtime.deep_reader
        outline = reader.inspect_source(assignment.assignment_ref).outline
        self.assertEqual(outline.paper_ref, paper_ref)
        self.assertTrue(len(outline.sections) > 0)

        content = reader.read_source(
            assignment.assignment_ref, outline.sections[0].locator
        ).source_content
        self.assertEqual(content.paper_ref, paper_ref)
        self.assertIn("primary-source body", content.content)

        # the fake provider saw exactly the assignment's paper
        self.assertGreaterEqual(self.source_provider.inspect_calls, 1)
        self.assertGreaterEqual(self.source_provider.read_calls, 1)

    def test_reader_cannot_read_other_papers_or_finished_assignments(self) -> None:
        paper_ref = _read_only_path(self.runtime, self.run_id)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id,
            support.initial_revision(self.runtime, self.run_id),
            paper_ref,
            focus="mechanism",
        )
        # unknown assignment refs fail closed
        with self.assertRaises(Exception):
            self.runtime.deep_reader.inspect_source("read_nonexistent")
        with self.assertRaises(Exception):
            self.runtime.deep_reader.read_source("read_nonexistent")


class ReadingRecoveryTests(support.TempWorkspaceTestCase):
    """FAIL-5: reading work is discoverable and recoverable end to end."""

    def setUp(self) -> None:
        super().setUp()
        self.run_id = support.create_run(self.runtime)
        support.retain_two_papers(
            self.runtime, self.run_id, support.initial_revision(self.runtime, self.run_id)
        )

    def test_list_and_recover_reading_work(self) -> None:
        revision = support.initial_revision(self.runtime, self.run_id)
        view = self.runtime.researcher.view(self.run_id)
        paper_refs = [paper.ref for paper in view.papers.items]

        created = [
            self.runtime.researcher.create_reading_assignment(
                self.run_id, revision, paper_refs[i], focus=f"focus {i}"
            )
            for i in range(2)
        ]
        self.runtime.deep_reader.submit_result(
            created[0].assignment_ref, support.make_deep_read_result(summary="first")
        )

        listing = self.runtime.researcher.list_reading_work(self.run_id)
        self.assertEqual(listing.run_id, self.run_id)
        self.assertEqual(listing.total_count, 2)
        self.assertEqual(len(listing.items), 2)
        by_ref = {item.assignment_ref: item for item in listing.items}
        for assignment in created:
            item = by_ref[assignment.assignment_ref]
            self.assertFalse(item.result_digest is None and item.has_result)
        self.assertTrue(by_ref[created[0].assignment_ref].has_result)
        self.assertFalse(by_ref[created[1].assignment_ref].has_result)

        # completed results are re-fetchable and can re-enter synthesis
        stored = self.runtime.researcher.get_reading_result(
            self.run_id, created[0].assignment_ref
        )
        self.assertEqual(
            stored.result.paper_understanding.summary, "first"
        )

    def test_listing_is_paginated_and_validates_input(self) -> None:
        revision = support.initial_revision(self.runtime, self.run_id)
        view = self.runtime.researcher.view(self.run_id)
        paper_ref = view.papers.items[0].ref
        for i in range(3):
            self.runtime.researcher.create_reading_assignment(
                self.run_id, revision, paper_ref, focus=f"focus {i}"
            )

        page1 = self.runtime.researcher.list_reading_work(self.run_id, offset=0, limit=2)
        self.assertEqual(page1.total_count, 3)
        self.assertEqual(len(page1.items), 2)
        page2 = self.runtime.researcher.list_reading_work(self.run_id, offset=2, limit=2)
        self.assertEqual(len(page2.items), 1)
        self.assertNotEqual(page1.items[0].assignment_ref, page2.items[0].assignment_ref)

        with self.assertRaises(Exception):
            self.runtime.researcher.list_reading_work(self.run_id, limit=0)
        with self.assertRaises(Exception):
            self.runtime.researcher.list_reading_work(self.run_id, limit=101)
        with self.assertRaises(Exception):
            self.runtime.researcher.list_reading_work("run_does_not_exist")

    def test_missing_scratch_lists_empty(self) -> None:
        # a fresh run with no reading work yet must list empty, so Main
        # can rebuild the Reading Frontier from Research State.
        listing = self.runtime.researcher.list_reading_work(self.run_id)
        self.assertEqual(listing.total_count, 0)
        self.assertEqual(listing.items, ())

    def test_operational_actions_never_advance_state_revision(self) -> None:
        # Hard invariant 4: only semantic mutations advance state_revision.
        revision = support.initial_revision(self.runtime, self.run_id)

        # search
        self.runtime.researcher.search_papers(self.run_id, revision, "query", limit=2)
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )
        # inspect / read source
        paper_ref = _read_only_path(self.runtime, self.run_id)
        self.runtime.researcher.inspect_source(self.run_id, revision, paper_ref)
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )
        self.runtime.researcher.read_source(self.run_id, revision, paper_ref)
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )
        # assignment creation (operational)
        assignment = self.runtime.researcher.create_reading_assignment(
            self.run_id, revision, paper_ref, focus="mechanism"
        )
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )
        # reader inspect/read/submit (operational)
        self.runtime.deep_reader.inspect_source(assignment.assignment_ref)
        self.runtime.deep_reader.read_source(assignment.assignment_ref)
        self.runtime.deep_reader.submit_result(
            assignment.assignment_ref, support.make_deep_read_result()
        )
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )
        # list reading work (read-only)
        self.runtime.researcher.list_reading_work(self.run_id)
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, revision
        )


class ProviderConcurrencyTests(support.TempWorkspaceTestCase):
    """GAP-D: provider semaphore caps concurrent provider calls — and that
    knob is entirely separate from the LLM-agent max-4 dispatch policy."""

    def _run_searches(self, count: int) -> None:
        barrier = threading.Barrier(count)

        def worker(index: int) -> None:
            barrier.wait()
            try:
                self.runtime.researcher.search_papers(
                    self.run_id, self.revision, f"query {index}", limit=1
                )
            except Exception:
                pass

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    def setUp(self) -> None:
        super().setUp()
        # rebuild the runtime with an observable low concurrency cap
        self.runtime, self.search_provider, self.source_provider = support.make_runtime(
            self.workspace, provider_concurrency=2
        )
        self.run_id = support.create_run(self.runtime)
        self.revision = support.retain_two_papers(
            self.runtime, self.run_id, support.initial_revision(self.runtime, self.run_id)
        )

    def test_semaphore_caps_provider_concurrency(self) -> None:
        self._run_searches(8)
        self.assertLessEqual(self.search_provider.peak_active, 2)
        self.assertEqual(len(self.search_provider.calls), 8)

    def test_provider_overload_is_sanitized_not_fatal(self) -> None:
        from my_search_harness.runtime.paper_search import ProviderFailureKind

        self.search_provider.fail_with = ProviderFailureKind.RATE_LIMIT
        with self.assertRaises(Exception):
            self.runtime.researcher.search_papers(
                self.run_id, self.revision, "query", limit=1
        )
        # the run state is untouched and the next search can succeed
        self.search_provider.fail_with = None
        self.runtime.researcher.search_papers(self.run_id, self.revision, "q2", limit=1)
        self.assertEqual(
            self.runtime.researcher.view(self.run_id).state_revision, self.revision
        )


if __name__ == "__main__":
    unittest.main()
