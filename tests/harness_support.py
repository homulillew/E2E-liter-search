"""Regression test harness for the literature-research runtime.

These tests are deterministic and offline: providers are in-process fakes,
no DeepXiv token or LLM quota is consumed, and every case runs on a
temporary workspace. Run with the skill venv interpreter:

    .claude/skills/literature-research/.venv/Scripts/python.exe -m unittest \
        discover -s tests -v        (Windows)

    .claude/skills/literature-research/.venv/bin/python -m unittest \
        discover -s tests -v        (POSIX)

The suite uses only the standard-library ``unittest`` plus dependencies the
production runtime already requires (filelock, mcp SDK for adapter tests).
"""

from __future__ import annotations

import sys
import tempfile
import threading
import unittest
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SKILL = _REPO_ROOT / ".claude" / "skills" / "literature-research"
_RUNTIME_SRC = _SKILL / "runtime" / "src"

if str(_RUNTIME_SRC) not in sys.path:
    sys.path.insert(0, str(_RUNTIME_SRC))

from my_search_harness.domain.model import PaperSource, SourceLocator  # noqa: E402
from my_search_harness.runtime.local_runtime import LocalV1Runtime  # noqa: E402
from my_search_harness.runtime.paper_search import (  # noqa: E402
    PaperSearchPage,
    PaperSearchHit,
    PaperSearchProvider,
    PaperSearchProviderError,
    ProviderFailureKind,
)
from my_search_harness.runtime.reading_work import (  # noqa: E402
    DeepReadResult,
    PaperUnderstanding,
)
from my_search_harness.runtime.source_access import (  # noqa: E402
    SourceAccessProvider,
    SourceContent,
    SourceAccessProviderError,
    SourceAccessFailureKind,
    SourceOutline,
    SourceOutlineEntry,
)


class FakePaperSearchProvider(PaperSearchProvider):
    """Deterministic offline provider with observable concurrency."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, int]] = []
        self.active = 0
        self.peak_active = 0
        self._lock = threading.Lock()
        self.fail_with: ProviderFailureKind | None = None

    def search(
        self,
        query: str,
        *,
        limit: int,
        offset: int = 0,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> PaperSearchPage:
        with self._lock:
            self.calls.append((query, limit, offset))
            self.active += 1
            self.peak_active = max(self.peak_active, self.active)
        try:
            if self.fail_with is not None:
                raise PaperSearchProviderError(
                    self.fail_with, f"fake failure: {self.fail_with.value}"
                )
            hits = tuple(
                PaperSearchHit(
                    title=f"{query} candidate {offset + index}",
                    authors=("Fake Author",),
                    publication_year=2025,
                    arxiv_id=f"2501.{offset + index:05d}",
                )
                for index in range(min(limit, 3))
            )
            return PaperSearchPage(total_count=3, hits=hits)
        finally:
            with self._lock:
                self.active -= 1


class FakeSourceAccessProvider(SourceAccessProvider):
    """Deterministic offline source provider with observable concurrency."""

    def __init__(self) -> None:
        self.inspect_calls = 0
        self.read_calls = 0
        self.active = 0
        self.peak_active = 0
        self._lock = threading.Lock()

    def _enter(self) -> None:
        with self._lock:
            self.active += 1
            self.peak_active = max(self.peak_active, self.active)

    def _exit(self) -> None:
        with self._lock:
            self.active -= 1

    def validate_inspect(self, source: PaperSource) -> None:
        return None

    def validate_read(
        self,
        source: PaperSource,
        locator: SourceLocator | None,
    ) -> None:
        return None

    def inspect_source(
        self,
        paper_ref: str,
        source: PaperSource,
    ) -> SourceOutline:
        self._enter()
        try:
            self.inspect_calls += 1
            return SourceOutline(
                paper_ref=paper_ref,
                sections=(
                    SourceOutlineEntry(
                        title="Method",
                        locator=SourceLocator(kind="section", value="method"),
                    ),
                    SourceOutlineEntry(
                        title="Results",
                        locator=SourceLocator(kind="section", value="results"),
                    ),
                ),
                total_tokens=1200,
            )
        finally:
            self._exit()

    def read_source(
        self,
        paper_ref: str,
        source: PaperSource,
        locator: SourceLocator | None,
    ) -> SourceContent:
        self._enter()
        try:
            self.read_calls += 1
            return SourceContent(
                paper_ref=paper_ref,
                content=f"primary-source body of {paper_ref}",
                locator=locator,
            )
        finally:
            self._exit()


def make_runtime(tmp_root: Path, *, provider_concurrency: int = 4) -> tuple[
    LocalV1Runtime, FakePaperSearchProvider, FakeSourceAccessProvider
]:
    """Build a fully fake-provider runtime on a temporary workspace."""

    search = FakePaperSearchProvider()
    source = FakeSourceAccessProvider()
    runtime = LocalV1Runtime(
        tmp_root,
        paper_search_provider=search,
        source_access_provider=source,
        provider_concurrency=provider_concurrency,
    )
    return runtime, search, source


def create_run(runtime: LocalV1Runtime, mission: str = "map the field") -> str:
    from my_search_harness.runtime.commands import CreateRunRequest

    result = runtime.researcher.create_run(
        CreateRunRequest(
            mission=mission,
            requirements=("cover major routes",),
            scope="fake scope",
            deliverable_description="survey report",
            required_artifacts=frozenset(),
        )
    )
    return result.run_id


def initial_revision(runtime: LocalV1Runtime, run_id: str) -> int:
    return runtime.researcher.view(run_id).state_revision


def retain_two_papers(runtime: LocalV1Runtime, run_id: str, expected: int) -> int:
    """Retain two fake papers; returns the new state_revision."""

    result = runtime.researcher.retain_papers(
        run_id,
        expected,
        (
            PaperSearchHit(
                title="Paper A",
                authors=("Author A",),
                publication_year=2024,
                arxiv_id="2401.00001",
            ),
            PaperSearchHit(
                title="Paper B",
                authors=("Author B",),
                publication_year=2024,
                arxiv_id="2401.00002",
            ),
        ),
    )
    return result.state_revision


def make_deep_read_result(summary: str = "paper-local understanding") -> DeepReadResult:
    return DeepReadResult(
        paper_understanding=PaperUnderstanding(
            summary=summary,
            relevance_to_current_question="directly relevant to the contract",
            contributions=(),
            key_results=(),
            limitations=(),
            material_conditions=(),
        ),
        answer_to_current_uncertainty="resolved the mechanism question",
        unexpected_discoveries=(),
        unresolved_source_limits=(),
    )


class TempWorkspaceTestCase(unittest.TestCase):
    """Base case that provisions a temp workspace per test."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.workspace = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.runtime, self.search_provider, self.source_provider = make_runtime(
            self.workspace
        )
