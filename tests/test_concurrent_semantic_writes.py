"""FAIL-1 regression: concurrent semantic writers never corrupt State.

Bad case (bad_cases/bad_case_2026-08-25_agent-search-rl-survey): several
agents raced on ``os.replace``-based state.json writes and the surviving
file was truncated/corrupt JSON. The fixes to lock in:

1. Only legal outcomes survive: one writer commits, the others get
   ``RevisionConflictError`` — never a corrupted or half-written file.
2. The persisted state.json always decodes as valid JSON afterwards.
3. Works on Windows: no POSIX-rename assumptions, atomic replace with a
   unique tempfile per write.
"""

from __future__ import annotations

import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness_support as support  # noqa: E402

from my_search_harness.runtime.persistence import RevisionConflictError  # noqa: E402


class ConcurrentSemanticWriterTests(support.TempWorkspaceTestCase):
    def test_concurrent_revisions_produce_one_commit_and_conflicts(self) -> None:
        run_id = support.create_run(self.runtime)
        revision = support.retain_two_papers(
            self.runtime, run_id, support.initial_revision(self.runtime, run_id)
        )

        results: list[object] = []
        errors: list[BaseException] = []
        lock = threading.Lock()

        def writer(index: int) -> None:
            try:
                outcome = self.runtime.researcher.retain_papers(
                    run_id,
                    revision,
                    (
                        support.PaperSearchHit(
                            title=f"Race paper {index}",
                            authors=("Racer",),
                            publication_year=2024,
                            arxiv_id=f"2401.99{index:03d}",
                        ),
                    ),
                )
                with lock:
                    results.append(outcome)
            except RevisionConflictError as exc:
                with lock:
                    errors.append(exc)
            except BaseException as exc:  # any other failure fails the test
                with lock:
                    errors.append(exc)

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(results), 1, "exactly one writer must commit")
        conflict_count = sum(
            1 for exc in errors if isinstance(exc, RevisionConflictError)
        )
        self.assertEqual(
            conflict_count,
            len(threads) - 1,
            "all losing writers must raise RevisionConflictError",
        )
        for exc in errors:
            self.assertIsInstance(exc, RevisionConflictError)

        # The final state file must decode cleanly and carry the winner.
        state_path = self.workspace / "runs" / run_id / "state.json"
        payload = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertIn("state_revision", json.dumps(payload))
        reloaded = self.runtime.researcher.view(run_id)
        self.assertEqual(reloaded.state_revision, revision + 1)

    def test_state_json_survives_many_sequential_and_parallel_writes(self) -> None:
        run_id = support.create_run(self.runtime)
        revision = support.initial_revision(self.runtime, run_id)
        for wave in range(5):
            barrier = threading.Barrier(4)
            outcomes: dict[str, int] = {"ok": 0, "conflict": 0}
            lock = threading.Lock()

            def writer(index: int) -> None:
                barrier.wait()
                try:
                    self.runtime.researcher.retain_papers(
                        run_id,
                        revision,
                        (
                            support.PaperSearchHit(
                                title=f"w{wave}p{index}",
                                authors=("W",),
                                publication_year=2024,
                                arxiv_id=f"2401.9{wave}{index}9",
                            ),
                        ),
                    )
                    kind = "ok"
                except RevisionConflictError:
                    kind = "conflict"
                with lock:
                    outcomes[kind] += 1

            threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual(outcomes["ok"], 1)
            self.assertEqual(outcomes["conflict"], 3)
            revision += 1
            state_path = self.workspace / "runs" / run_id / "state.json"
            json.loads(state_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
