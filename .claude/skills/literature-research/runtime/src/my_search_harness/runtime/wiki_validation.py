"""Persistent Wiki validation attempts: typed state, digests, and storage.

This module hardens the Self-Evolving Wiki compiler loop (§4-§7):

* **Problem B** — the old in-memory ``_clean_semantic_attempts`` set broke
  cross-process certification. A clean semantic validation is now a *persistent*
  ``WikiValidationAttempt`` stored at
  ``<workspace>/wiki/validation_attempts/<attempt-id>.json``.
* **Problem C** — the old ``submit_semantic_validation`` took a caller-supplied
  ``attempt_id``, which was forgeable. The Runtime now mints an opaque
  ``attempt_id`` in ``prepare_wiki_validation`` and the Validator can only
  submit against an existing, persisted attempt.

Each attempt binds together:

* the **exact draft** (``areas`` snapshot + ``draft_digest``), and
* the **exact accepted semantic source universe** (``projection_digest``,
  computed from ``WikiProjection.source_runs`` + ``WikiProjection.runs`` and
  *excluding* ``existing_layout`` prose).

If the accepted source universe changes (a new Completion PASS Run, or
accepted Research cognition mutates), the old CLEAN certificate is **stale**
and publish is rejected (§7). This prevents TOCTOU where Draft A is validated
but Draft B is published.

The module never enters ``ResearchRun`` JSON or ``WikiProjection`` (§24).
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from my_search_harness.domain.model import utc_now

if TYPE_CHECKING:
    from .wiki import (
        WikiAreaDraft,
        WikiPageDraft,
        WikiProjection,
        WikiProvenanceRef,
        WikiSourceRun,
    )


class WikiValidationAttemptStatus(StrEnum):
    """Lifecycle of one validation attempt (§5.1)."""

    STRUCTURAL_BLOCKED = "STRUCTURAL_BLOCKED"
    PENDING_SEMANTIC = "PENDING_SEMANTIC"
    SEMANTIC_BLOCKED = "SEMANTIC_BLOCKED"
    CLEAN = "CLEAN"
    PUBLISHED = "PUBLISHED"
    STALE = "STALE"


class CorruptValidationAttemptError(RuntimeError):
    """A persisted validation attempt is corrupt; fail closed (§21, §16)."""


class WikiValidationAttemptNotFoundError(KeyError):
    """No persisted attempt exists for the given attempt_id (TEST D/E)."""


@dataclass(slots=True, frozen=True, kw_only=True)
class RecordedErrorSample:
    """A sample recorded against an attempt, for repair lineage (§11)."""

    entry_id: str
    sample_id: str
    category: str  # WikiErrorCategory value


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiPageBinding:
    """Exact page identity + provenance captured at prepare time (§8)."""

    page_path: str
    area_slug: str
    page_slug: str
    contributing_refs: tuple  # tuple[WikiProvenanceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiValidationAttempt:
    """One persistent validation attempt binding an exact draft to a projection.

    The ``areas`` tuple is the exact draft snapshot; publish consumes this
    stored draft directly (not a caller-resubmitted draft) to eliminate the
    validate-Draft-A / publish-Draft-B TOCTOU (§6).
    """

    attempt_id: str
    created_at: datetime
    status: WikiValidationAttemptStatus
    draft_digest: str
    projection_digest: str
    source_runs: tuple  # tuple[WikiSourceRun, ...]
    areas: tuple  # tuple[WikiAreaDraft, ...] — exact draft snapshot
    page_bindings: tuple[WikiPageBinding, ...]
    repair_of_attempt_id: str | None = None
    recorded_error_samples: tuple[RecordedErrorSample, ...] = ()
    published_at: datetime | None = None


# ---------------------------------------------------------------------------
# Canonical digest computation (§5.2 draft_digest, §5.3 projection_digest)
# ---------------------------------------------------------------------------


def compute_draft_digest(areas: "tuple[WikiAreaDraft, ...]") -> str:
    """Canonical SHA-256 of the exact draft (§5.2).

    Area: slug, title, scope. Page: slug, title, markdown, contributing_refs.
    Deterministic sort: areas by slug, pages by slug within area, refs by
    (run_id, research_ref).
    """

    payload = json.dumps(
        [
            {
                "slug": area.slug,
                "title": area.title,
                "scope": area.scope,
                "pages": [
                    {
                        "slug": page.slug,
                        "title": page.title,
                        "markdown": page.markdown,
                        "contributing_refs": [
                            {"run_id": ref.run_id, "research_ref": ref.research_ref}
                            for ref in sorted(
                                page.contributing_refs,
                                key=lambda r: (r.run_id, r.research_ref),
                            )
                        ],
                    }
                    for page in sorted(area.pages, key=lambda item: item.slug)
                ],
            }
            for area in sorted(areas, key=lambda item: item.slug)
        ],
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_projection_digest(projection: "WikiProjection") -> str:
    """Canonical SHA-256 of the authoritative Wiki input (§5.3).

    Binds ``WikiProjection.source_runs`` + ``WikiProjection.runs`` (approaches,
    findings, open_problems, papers). **Excludes** ``existing_layout`` — old
    Wiki prose is layout continuity only, never semantic authority. If the
    accepted source universe changes, old CLEAN certificates become stale.
    """

    payload = json.dumps(
        {
            "source_runs": [
                {
                    "run_id": sr.run_id,
                    "completion_check_ref": sr.completion_check_ref,
                }
                for sr in sorted(projection.source_runs, key=lambda r: r.run_id)
            ],
            "runs": [
                {
                    "run_id": run.run_id,
                    "completion_check_ref": run.completion_check_ref,
                    "approaches": [
                        {
                            "ref": a.ref,
                            "name": a.name,
                            "core_idea": a.core_idea,
                            "representative_paper_refs": sorted(
                                a.representative_paper_refs
                            ),
                        }
                        for a in sorted(run.approaches, key=lambda x: x.ref)
                    ],
                    "findings": [
                        {
                            "ref": f.ref,
                            "statement": f.statement,
                            "approach_refs": sorted(f.approach_refs),
                            "sources": [
                                {"paper_ref": s.paper_ref, "relation": s.relation}
                                for s in sorted(
                                    f.sources,
                                    key=lambda s: (s.paper_ref, s.relation),
                                )
                            ],
                        }
                        for f in sorted(run.findings, key=lambda x: x.ref)
                    ],
                    "open_problems": [
                        {
                            "ref": p.ref,
                            "statement": p.statement,
                            "approach_refs": sorted(p.approach_refs),
                            "sources": [
                                {"paper_ref": s.paper_ref, "relation": s.relation}
                                for s in sorted(
                                    p.sources,
                                    key=lambda s: (s.paper_ref, s.relation),
                                )
                            ],
                        }
                        for p in sorted(run.open_problems, key=lambda x: x.ref)
                    ],
                    "papers": [
                        {
                            "ref": p.ref,
                            "title": p.title,
                            "authors": list(p.authors),
                            "publication_year": p.publication_year,
                            "publication_date": p.publication_date,
                            "doi": p.doi,
                            "arxiv_id": p.arxiv_id,
                            "canonical_url": p.canonical_url,
                            "research_status": p.research_status,
                            "has_analysis": p.has_analysis,
                        }
                        for p in sorted(run.papers, key=lambda x: x.ref)
                    ],
                }
                for run in sorted(projection.runs, key=lambda r: r.run_id)
            ],
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_page_bindings(
    areas: "tuple[WikiAreaDraft, ...]",
) -> tuple[WikiPageBinding, ...]:
    """Derive exact page bindings from a draft for page-local provenance (§8)."""

    bindings: list[WikiPageBinding] = []
    for area in sorted(areas, key=lambda item: item.slug):
        for page in sorted(area.pages, key=lambda item: item.slug):
            bindings.append(
                WikiPageBinding(
                    page_path=f"areas/{area.slug}/{page.slug}.md",
                    area_slug=area.slug,
                    page_slug=page.slug,
                    contributing_refs=page.contributing_refs,
                )
            )
    return tuple(bindings)


# ---------------------------------------------------------------------------
# Persistent store (§21: atomic; §16: corrupt -> fail closed)
# ---------------------------------------------------------------------------


class WikiValidationAttemptStore:
    """Atomic persistence for validation attempts.

    Lives at ``<workspace>/wiki/validation_attempts/<attempt-id>.json``. A
    *missing* file raises ``WikiValidationAttemptNotFoundError`` (the caller
    cannot fabricate an attempt_id and submit CLEAN -- TEST D/E). A *corrupt*
    file raises ``CorruptValidationAttemptError`` (fail closed, §16/§21).
    """

    def __init__(self, wiki_path: str | Path) -> None:
        self._wiki_path = Path(wiki_path)
        self._attempts_dir = self._wiki_path / "validation_attempts"

    @property
    def attempts_dir(self) -> Path:
        return self._attempts_dir

    def load(self, attempt_id: str) -> WikiValidationAttempt:
        """Load one attempt; missing -> NotFound; corrupt -> fail closed."""

        if not isinstance(attempt_id, str) or not attempt_id:
            raise ValueError("attempt_id must be a non-empty string")
        path = self._attempts_dir / f"{attempt_id}.json"
        try:
            payload = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise WikiValidationAttemptNotFoundError(
                f"no validation attempt: {attempt_id}"
            ) from exc
        except (OSError, UnicodeError) as exc:
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} cannot be read"
            ) from exc
        try:
            value = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} is not valid JSON"
            ) from exc
        return self._attempt_from_dict(value, attempt_id)

    def save(self, attempt: WikiValidationAttempt) -> None:
        """Persist one attempt atomically (tempfile -> flush -> fsync -> replace)."""

        self._attempts_dir.mkdir(parents=True, exist_ok=True)
        path = self._attempts_dir / f"{attempt.attempt_id}.json"
        payload = self._attempt_to_json(attempt)
        self._write_atomic(path, payload)

    def list_attempts(self) -> tuple[str, ...]:
        """List persisted attempt ids (diagnostics only, never authority)."""

        if not self._attempts_dir.is_dir():
            return ()
        return tuple(
            sorted(
                path.stem
                for path in self._attempts_dir.glob("*.json")
                if path.is_file()
            )
        )

    @staticmethod
    def _write_atomic(path: Path, payload: str) -> None:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                prefix=f".{path.name}.",
                suffix=".tmp",
                dir=path.parent,
                delete=False,
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, path)
        except BaseException:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise

    def _attempt_from_dict(
        self, value: object, attempt_id: str
    ) -> WikiValidationAttempt:
        from .wiki import WikiAreaDraft, WikiPageDraft, WikiProvenanceRef, WikiSourceRun

        if not isinstance(value, dict) or set(value) != {
            "attempt_id",
            "created_at",
            "status",
            "draft_digest",
            "projection_digest",
            "source_runs",
            "areas",
            "page_bindings",
            "repair_of_attempt_id",
            "recorded_error_samples",
            "published_at",
        }:
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} top-level shape is invalid"
            )
        if value["attempt_id"] != attempt_id:
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} id mismatch"
            )
        try:
            status = WikiValidationAttemptStatus(value["status"])
        except ValueError as exc:
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} status is invalid"
            ) from exc
        raw_source_runs = value["source_runs"]
        if not isinstance(raw_source_runs, list):
            raise CorruptValidationAttemptError(
                f"validation attempt {attempt_id} source_runs is not an array"
            )
        source_runs = tuple(
            WikiSourceRun(
                run_id=sr["run_id"],
                completion_check_ref=sr["completion_check_ref"],
            )
            for sr in raw_source_runs
        )
        areas = tuple(
            WikiAreaDraft(
                slug=area["slug"],
                title=area["title"],
                scope=area["scope"],
                pages=tuple(
                    WikiPageDraft(
                        slug=page["slug"],
                        title=page["title"],
                        markdown=page["markdown"],
                        contributing_refs=tuple(
                            WikiProvenanceRef(
                                run_id=ref["run_id"],
                                research_ref=ref["research_ref"],
                            )
                            for ref in page["contributing_refs"]
                        ),
                    )
                    for page in area["pages"]
                ),
            )
            for area in value["areas"]
        )
        page_bindings = tuple(
            WikiPageBinding(
                page_path=binding["page_path"],
                area_slug=binding["area_slug"],
                page_slug=binding["page_slug"],
                contributing_refs=tuple(
                    WikiProvenanceRef(
                        run_id=ref["run_id"],
                        research_ref=ref["research_ref"],
                    )
                    for ref in binding["contributing_refs"]
                ),
            )
            for binding in value["page_bindings"]
        )
        recorded = tuple(
            RecordedErrorSample(
                entry_id=sample["entry_id"],
                sample_id=sample["sample_id"],
                category=sample["category"],
            )
            for sample in value["recorded_error_samples"]
        )
        return WikiValidationAttempt(
            attempt_id=value["attempt_id"],
            created_at=datetime.fromisoformat(value["created_at"]),
            status=status,
            draft_digest=value["draft_digest"],
            projection_digest=value["projection_digest"],
            source_runs=source_runs,
            areas=areas,
            page_bindings=page_bindings,
            repair_of_attempt_id=value["repair_of_attempt_id"],
            recorded_error_samples=recorded,
            published_at=(
                datetime.fromisoformat(value["published_at"])
                if value["published_at"] is not None
                else None
            ),
        )

    @staticmethod
    def _attempt_to_json(attempt: WikiValidationAttempt) -> str:
        def _ref(ref: object) -> dict[str, str]:
            return {"run_id": ref.run_id, "research_ref": ref.research_ref}  # type: ignore[attr-defined]

        value = {
            "attempt_id": attempt.attempt_id,
            "created_at": attempt.created_at.isoformat(),
            "status": attempt.status.value,
            "draft_digest": attempt.draft_digest,
            "projection_digest": attempt.projection_digest,
            "source_runs": [
                {"run_id": sr.run_id, "completion_check_ref": sr.completion_check_ref}
                for sr in attempt.source_runs
            ],
            "areas": [
                {
                    "slug": area.slug,
                    "title": area.title,
                    "scope": area.scope,
                    "pages": [
                        {
                            "slug": page.slug,
                            "title": page.title,
                            "markdown": page.markdown,
                            "contributing_refs": [_ref(ref) for ref in page.contributing_refs],
                        }
                        for page in area.pages
                    ],
                }
                for area in attempt.areas
            ],
            "page_bindings": [
                {
                    "page_path": binding.page_path,
                    "area_slug": binding.area_slug,
                    "page_slug": binding.page_slug,
                    "contributing_refs": [_ref(ref) for ref in binding.contributing_refs],
                }
                for binding in attempt.page_bindings
            ],
            "repair_of_attempt_id": attempt.repair_of_attempt_id,
            "recorded_error_samples": [
                {
                    "entry_id": sample.entry_id,
                    "sample_id": sample.sample_id,
                    "category": sample.category,
                }
                for sample in attempt.recorded_error_samples
            ],
            "published_at": (
                attempt.published_at.isoformat()
                if attempt.published_at is not None
                else None
            ),
        }
        return (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        )


def mark_attempt_status(
    attempt: WikiValidationAttempt,
    status: WikiValidationAttemptStatus,
    *,
    published_at: datetime | None = None,
    extra_samples: tuple[RecordedErrorSample, ...] = (),
) -> WikiValidationAttempt:
    """Return a new attempt with updated status and merged recorded samples."""

    merged = tuple(
        sorted(
            (*attempt.recorded_error_samples, *extra_samples),
            key=lambda s: (s.entry_id, s.sample_id),
        )
    )
    return replace(
        attempt,
        status=status,
        recorded_error_samples=merged,
        published_at=published_at,
    )
