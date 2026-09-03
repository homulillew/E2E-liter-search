"""Wiki compiler failure memory: typed taxonomy, lifecycle, and persistence.

This module implements the non-parametric self-evolution loop for the Wiki
compiler: persistent failure memory whose OPEN entries become active protocol
constraints that shape future Wiki builds. Accepted Research State remains the
semantic authority; the Error Book is compiler failure memory only and never
enters ``ResearchRun`` JSON or ``WikiProjection``.

Reuses the atomic write pattern from ``persistence._write_atomic`` and the
append-only ledger pattern from ``audit.LocalAuditLog.append``.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import uuid4

from my_search_harness.domain.model import utc_now
from my_search_harness.domain.validation import validate_ref

if TYPE_CHECKING:
    # Avoid a circular import at runtime: wiki.py imports this module, and this
    # module only needs WikiProvenanceRef for annotations (stringized by
    # ``from __future__ import annotations``) and for isinstance/construction
    # inside methods, where a local import is used instead.
    from .wiki import WikiProvenanceRef


# Centralized lifecycle constants (§12: "threshold 放在一个集中常量/配置位置").
CLEAN_THRESHOLD = 2
"""Clean validation cycles required before an OPEN entry transitions to CLOSED."""

MAX_SAMPLES = 10
"""Maximum samples retained per logical entry (newest kept)."""

# §12: raw sample observations are no longer projected into ActiveConstraint.
# Observations stay in the Error Book / repair ledger for diagnostics only.


class WikiErrorCategory(StrEnum):
    """Finite, fixed, predefined Wiki compiler failure taxonomy (§8)."""

    # STRUCTURAL — deterministic, mapped from LocalWikiPublisher checks (§15).
    INVALID_PROVENANCE = "INVALID_PROVENANCE"
    DUPLICATE_SLUG = "DUPLICATE_SLUG"
    INTERNAL_REF_LEAK = "INTERNAL_REF_LEAK"
    BROKEN_INTERNAL_LINK = "BROKEN_INTERNAL_LINK"
    MANIFEST_INCONSISTENCY = "MANIFEST_INCONSISTENCY"
    # SEMANTIC — host-supplied judgment, provenance-bounded (§16).
    UNSUPPORTED_SYNTHESIS = "UNSUPPORTED_SYNTHESIS"
    CONDITIONAL_TO_UNIVERSAL = "CONDITIONAL_TO_UNIVERSAL"
    QUALIFICATION_LOSS = "QUALIFICATION_LOSS"
    DISAGREEMENT_FLATTENED = "DISAGREEMENT_FLATTENED"
    CROSS_PAGE_CONTRADICTION = "CROSS_PAGE_CONTRADICTION"


STRUCTURAL_CATEGORIES: frozenset[WikiErrorCategory] = frozenset(
    {
        WikiErrorCategory.INVALID_PROVENANCE,
        WikiErrorCategory.DUPLICATE_SLUG,
        WikiErrorCategory.INTERNAL_REF_LEAK,
        WikiErrorCategory.BROKEN_INTERNAL_LINK,
        WikiErrorCategory.MANIFEST_INCONSISTENCY,
    }
)

SEMANTIC_CATEGORIES: frozenset[WikiErrorCategory] = frozenset(
    {
        WikiErrorCategory.UNSUPPORTED_SYNTHESIS,
        WikiErrorCategory.CONDITIONAL_TO_UNIVERSAL,
        WikiErrorCategory.QUALIFICATION_LOSS,
        WikiErrorCategory.DISAGREEMENT_FLATTENED,
        WikiErrorCategory.CROSS_PAGE_CONTRADICTION,
    }
)


# Fixed protocol-guard constraint text per category (§9). The model never
# rewrites these; the Error Book only controls *which are currently OPEN*.
WIKI_CONSTRAINTS: dict[WikiErrorCategory, str] = {
    WikiErrorCategory.INVALID_PROVENANCE: (
        "Every Wiki page must cite only contributing Research refs that are "
        "accepted in the current source universe; invalid, unaccepted, or "
        "out-of-universe provenance must not appear in a published Wiki."
    ),
    WikiErrorCategory.DUPLICATE_SLUG: (
        "Wiki Area and page slugs must be unique safe slugs; duplicate slugs "
        "break navigation and must not reach publication."
    ),
    WikiErrorCategory.INTERNAL_REF_LEAK: (
        "Wiki reader-facing prose must not expose internal stable Research "
        "refs; only reader-facing slugs and titles may appear in prose."
    ),
    WikiErrorCategory.BROKEN_INTERNAL_LINK: (
        "Wiki Markdown internal page links must resolve to a published page "
        "within the same build root; broken links must not reach publication."
    ),
    WikiErrorCategory.MANIFEST_INCONSISTENCY: (
        "The Wiki manifest, content digests, published files, and current "
        "pointer must remain mutually consistent; any inconsistency blocks "
        "publication."
    ),
    WikiErrorCategory.UNSUPPORTED_SYNTHESIS: (
        "Wiki may reorganize and rephrase accepted cognition, but must not "
        "create a substantive cross-paper, cross-approach, causal, "
        "comparative, or consensus claim unless the accepted Research State "
        "already contains the corresponding semantics."
    ),
    WikiErrorCategory.CONDITIONAL_TO_UNIVERSAL: (
        "When accepted cognition contains material conditions, scope, "
        "setting, qualification or boundary, the Wiki must preserve those "
        "boundaries and must not compress the claim into an unconditional "
        "statement."
    ),
    WikiErrorCategory.QUALIFICATION_LOSS: (
        "Material limitations, qualifications and challenge evidence that "
        "affect the meaning or claim strength of accepted cognition must "
        "survive Wiki compression."
    ),
    WikiErrorCategory.DISAGREEMENT_FLATTENED: (
        "Accepted disagreement or challenge evidence must not be rewritten "
        "into consensus unless the accepted Research State itself "
        "establishes that consensus."
    ),
    WikiErrorCategory.CROSS_PAGE_CONTRADICTION: (
        "Wiki pages must not give mutually contradictory or incompatible "
        "renderings of the same accepted cognition."
    ),
}


class CorruptErrorBookError(RuntimeError):
    """The persisted Error Book is corrupt and must not be silently emptied."""


class ErrorBookPersistenceError(RuntimeError):
    """An Error Book save or ledger append failed."""


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiValidationIssue:
    """A typed validation observation produced by a structural or semantic layer.

    Structural issues are produced by the runtime (deterministic). Semantic
    issues are submitted by the host agent through the typed runtime surface;
    the runtime validates ref/category integrity before recording them.
    """

    category: WikiErrorCategory
    layer: str  # "structural" | "semantic"
    observation: str
    area_slug: str | None = None
    page_slug: str | None = None
    page_path: str | None = None
    contributing_refs: tuple[WikiProvenanceRef, ...] = ()
    build_attempt_id: str | None = None
    repair_metadata: dict[str, str] | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiErrorSample:
    """One concrete occurrence of a recurring failure category."""

    sample_id: str
    build_attempt_id: str | None
    area_slug: str | None
    page_slug: str | None
    page_path: str | None
    observation: str
    contributing_refs: tuple[WikiProvenanceRef, ...]
    first_seen: datetime
    fixed: bool = False
    fixed_at: datetime | None = None
    repair_metadata: dict[str, str] | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiErrorEntry:
    """One logical entry per category, with a stable id and lifecycle state.

    Entry OPEN/CLOSED is a per-category lifecycle state, independent of any
    individual sample's fixed/unfixed flag (§11).
    """

    entry_id: str  # "WE-<category>" stable per category
    category: WikiErrorCategory
    constraint_id: str  # references WIKI_CONSTRAINTS key
    status: str  # "OPEN" | "CLOSED"
    occurrence_count: int
    first_seen: datetime
    last_seen: datetime
    pass_count: int
    samples: tuple[WikiErrorSample, ...]
    closed_at: datetime | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class ActiveConstraint:
    """An OPEN entry's protocol-guard text, projected into the Builder context.

    §12: this projection deliberately carries *no* raw sample observations.
    Observations are host-generated free text that may contain task-specific
    semantic prose, stale domain conclusions, or prompt-injection-style
    content; they must never be injected into a future Builder's context. The
    Error Book / repair ledger continue to retain observations for diagnostics
    and audit, but the active-constraint projection only exposes the stable
    compiler-invariant ``constraint_text`` and counts. ``sample_count`` is the
    only sample-derived signal surfaced, and it is a number, not prose.
    """

    category: WikiErrorCategory
    constraint_text: str
    occurrence_count: int
    sample_count: int


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiErrorBookSnapshot:
    """Read-only view of the Error Book for CLI/MCP projection."""

    entries: tuple[WikiErrorEntry, ...]
    clean_threshold: int


@dataclass(slots=True, frozen=True, kw_only=True)
class RepairLedgerRecord:
    """One append-only repair/occurrence audit line (§14)."""

    timestamp: datetime
    build_attempt_id: str | None
    category: WikiErrorCategory
    area_slug: str | None
    page_slug: str | None
    page_path: str | None
    sample_id: str | None
    repair_mode: str  # "record_issue" | "record_clean" | "mark_sample_fixed"
    before_status: str | None
    after_status: str | None
    validation_result: str  # "BLOCKED" | "CLEAN" | "ADVANCED" | "CLOSED" | "REOPENED"


class WikiErrorBookStore:
    """Atomic persistence for the Error Book and append-only repair ledger.

    Lives at ``<workspace>/wiki/error_book.json`` and
    ``<workspace>/wiki/repair_ledger.jsonl`` (same directory as ``builds/``
    and ``current.json``). A *missing* ``error_book.json`` initializes empty
    (§26 backward compat); a *corrupt* file fails closed (§13, TEST 17).
    """

    def __init__(self, wiki_path: str | Path) -> None:
        self._wiki_path = Path(wiki_path)
        self._error_book_path = self._wiki_path / "error_book.json"
        self._ledger_path = self._wiki_path / "repair_ledger.jsonl"

    @property
    def error_book_path(self) -> Path:
        return self._error_book_path

    @property
    def ledger_path(self) -> Path:
        return self._ledger_path

    def load(self) -> tuple[WikiErrorEntry, ...]:
        """Load entries; missing file → empty; corrupt file → fail closed."""

        try:
            payload = self._error_book_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ()
        except (OSError, UnicodeError) as exc:
            raise CorruptErrorBookError(
                "error_book.json cannot be read"
            ) from exc
        try:
            value = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise CorruptErrorBookError(
                "error_book.json is not valid JSON"
            ) from exc
        if not isinstance(value, dict) or set(value) != {"entries"}:
            raise CorruptErrorBookError("error_book.json top-level shape is invalid")
        raw_entries = value["entries"]
        if not isinstance(raw_entries, list):
            raise CorruptErrorBookError("error_book.json entries is not an array")
        entries: list[WikiErrorEntry] = []
        for index, raw in enumerate(raw_entries):
            try:
                entries.append(self._entry_from_dict(raw))
            except (KeyError, TypeError, ValueError) as exc:
                raise CorruptErrorBookError(
                    f"error_book.json entry {index} is invalid"
                ) from exc
        return tuple(entries)

    def save(self, entries: tuple[WikiErrorEntry, ...]) -> None:
        """Persist entries atomically (tempfile → flush → fsync → os.replace)."""

        self._wiki_path.mkdir(parents=True, exist_ok=True)
        payload = self._entries_to_json(entries)
        self._write_atomic(self._error_book_path, payload)

    def append_repair_ledger(self, record: RepairLedgerRecord) -> None:
        """Append one JSON line to the repair ledger (O_APPEND|O_CREAT|O_WRONLY)."""

        self._wiki_path.mkdir(parents=True, exist_ok=True)
        payload = self._ledger_record_to_json(record).encode("utf-8")
        try:
            descriptor = os.open(
                self._ledger_path,
                os.O_APPEND | os.O_CREAT | os.O_WRONLY,
                0o600,
            )
            try:
                written = 0
                while written < len(payload):
                    chunk_size = os.write(descriptor, payload[written:])
                    if chunk_size == 0:
                        raise OSError("repair ledger append wrote zero bytes")
                    written += chunk_size
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError as exc:
            raise ErrorBookPersistenceError(
                "repair_ledger.jsonl append failed"
            ) from exc

    def read_repair_ledger(self) -> tuple[RepairLedgerRecord, ...]:
        """Read the repair ledger for diagnostics; never semantic authority."""

        try:
            lines = self._ledger_path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return ()
        except (OSError, UnicodeError) as exc:
            raise ErrorBookPersistenceError(
                "repair_ledger.jsonl cannot be read"
            ) from exc
        records: list[RepairLedgerRecord] = []
        for line_number, line in enumerate(lines, start=1):
            try:
                value = json.loads(line)
                records.append(self._ledger_record_from_dict(value))
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ErrorBookPersistenceError(
                    f"repair_ledger.jsonl line {line_number} is invalid"
                ) from exc
        return tuple(records)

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

    def _entry_from_dict(self, raw: object) -> WikiErrorEntry:
        if not isinstance(raw, dict) or set(raw) != {
            "entry_id",
            "category",
            "constraint_id",
            "status",
            "occurrence_count",
            "first_seen",
            "last_seen",
            "pass_count",
            "samples",
            "closed_at",
        }:
            raise ValueError("error book entry fields are invalid")
        category = WikiErrorCategory(raw["category"])
        if raw["constraint_id"] != category.value:
            raise ValueError("error book constraint id does not match category")
        if raw["entry_id"] != f"WE-{category.value}":
            raise ValueError("error book entry id is not stable per category")
        if raw["status"] not in {"OPEN", "CLOSED"}:
            raise ValueError("error book status is invalid")
        raw_samples = raw["samples"]
        if not isinstance(raw_samples, list):
            raise ValueError("error book samples is not an array")
        samples = tuple(self._sample_from_dict(item) for item in raw_samples)
        return WikiErrorEntry(
            entry_id=raw["entry_id"],
            category=category,
            constraint_id=raw["constraint_id"],
            status=raw["status"],
            occurrence_count=raw["occurrence_count"],
            first_seen=datetime.fromisoformat(raw["first_seen"]),
            last_seen=datetime.fromisoformat(raw["last_seen"]),
            pass_count=raw["pass_count"],
            samples=samples,
            closed_at=(
                datetime.fromisoformat(raw["closed_at"])
                if raw["closed_at"] is not None
                else None
            ),
        )

    def _sample_from_dict(self, raw: object) -> WikiErrorSample:
        if not isinstance(raw, dict) or set(raw) != {
            "sample_id",
            "build_attempt_id",
            "area_slug",
            "page_slug",
            "page_path",
            "observation",
            "contributing_refs",
            "first_seen",
            "fixed",
            "fixed_at",
            "repair_metadata",
        }:
            raise ValueError("error book sample fields are invalid")
        raw_refs = raw["contributing_refs"]
        if not isinstance(raw_refs, list):
            raise ValueError("error book sample contributing_refs is not an array")
        refs = tuple(self._provenance_ref_from_dict(item) for item in raw_refs)
        return WikiErrorSample(
            sample_id=raw["sample_id"],
            build_attempt_id=raw["build_attempt_id"],
            area_slug=raw["area_slug"],
            page_slug=raw["page_slug"],
            page_path=raw["page_path"],
            observation=raw["observation"],
            contributing_refs=refs,
            first_seen=datetime.fromisoformat(raw["first_seen"]),
            fixed=raw["fixed"],
            fixed_at=(
                datetime.fromisoformat(raw["fixed_at"])
                if raw["fixed_at"] is not None
                else None
            ),
            repair_metadata=raw["repair_metadata"],
        )

    @staticmethod
    def _provenance_ref_from_dict(raw: object) -> WikiProvenanceRef:
        from .wiki import WikiProvenanceRef  # local: avoid circular import

        if not isinstance(raw, dict) or set(raw) != {"run_id", "research_ref"}:
            raise ValueError("error book provenance ref is invalid")
        return WikiProvenanceRef(
            run_id=raw["run_id"], research_ref=raw["research_ref"]
        )

    @staticmethod
    def _entries_to_json(entries: tuple[WikiErrorEntry, ...]) -> str:
        value = {"entries": [_entry_to_dict(entry) for entry in entries]}
        return (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        )

    def _ledger_record_to_json(self, record: RepairLedgerRecord) -> str:
        value = {
            "timestamp": record.timestamp.isoformat(),
            "build_attempt_id": record.build_attempt_id,
            "category": record.category.value,
            "area_slug": record.area_slug,
            "page_slug": record.page_slug,
            "page_path": record.page_path,
            "sample_id": record.sample_id,
            "repair_mode": record.repair_mode,
            "before_status": record.before_status,
            "after_status": record.after_status,
            "validation_result": record.validation_result,
        }
        return (
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        )

    def _ledger_record_from_dict(self, value: object) -> RepairLedgerRecord:
        if not isinstance(value, dict) or set(value) != {
            "timestamp",
            "build_attempt_id",
            "category",
            "area_slug",
            "page_slug",
            "page_path",
            "sample_id",
            "repair_mode",
            "before_status",
            "after_status",
            "validation_result",
        }:
            raise ValueError("repair ledger record fields are invalid")
        return RepairLedgerRecord(
            timestamp=datetime.fromisoformat(value["timestamp"]),
            build_attempt_id=value["build_attempt_id"],
            category=WikiErrorCategory(value["category"]),
            area_slug=value["area_slug"],
            page_slug=value["page_slug"],
            page_path=value["page_path"],
            sample_id=value["sample_id"],
            repair_mode=value["repair_mode"],
            before_status=value["before_status"],
            after_status=value["after_status"],
            validation_result=value["validation_result"],
        )


def _entry_to_dict(entry: WikiErrorEntry) -> dict[str, object]:
    return {
        "entry_id": entry.entry_id,
        "category": entry.category.value,
        "constraint_id": entry.constraint_id,
        "status": entry.status,
        "occurrence_count": entry.occurrence_count,
        "first_seen": entry.first_seen.isoformat(),
        "last_seen": entry.last_seen.isoformat(),
        "pass_count": entry.pass_count,
        "samples": [_sample_to_dict(sample) for sample in entry.samples],
        "closed_at": (
            entry.closed_at.isoformat() if entry.closed_at is not None else None
        ),
    }


def _sample_to_dict(sample: WikiErrorSample) -> dict[str, object]:
    return {
        "sample_id": sample.sample_id,
        "build_attempt_id": sample.build_attempt_id,
        "area_slug": sample.area_slug,
        "page_slug": sample.page_slug,
        "page_path": sample.page_path,
        "observation": sample.observation,
        "contributing_refs": [
            {"run_id": ref.run_id, "research_ref": ref.research_ref}
            for ref in sample.contributing_refs
        ],
        "first_seen": sample.first_seen.isoformat(),
        "fixed": sample.fixed,
        "fixed_at": (
            sample.fixed_at.isoformat() if sample.fixed_at is not None else None
        ),
        "repair_metadata": sample.repair_metadata,
    }


class WikiErrorBook:
    """In-memory Error Book state with lifecycle transitions and persistence.

    The book holds one logical entry per category (stable ``entry_id``).
    Recording an issue either creates a new OPEN entry, advances an existing
    OPEN entry (occurrence++, pass_count reset, new sample), or reopens a
    CLOSED entry. Recording a clean validation advances ``pass_count`` toward
    the CLOSE threshold. Active constraints return only OPEN entries.
    """

    def __init__(self, store: WikiErrorBookStore) -> None:
        self._store = store
        self._entries: dict[str, WikiErrorEntry] = {
            entry.entry_id: entry for entry in store.load()
        }

    def snapshot(self) -> WikiErrorBookSnapshot:
        """Read-only view of all entries (OPEN and CLOSED)."""

        return WikiErrorBookSnapshot(
            entries=tuple(
                sorted(self._entries.values(), key=lambda item: item.entry_id)
            ),
            clean_threshold=CLEAN_THRESHOLD,
        )

    def active_constraints(self) -> tuple[ActiveConstraint, ...]:
        """Protocol-guard text for OPEN entries only (§18, TEST 11).

        CLOSED entries are never injected into the Builder context.
        """

        open_entries = [
            entry
            for entry in self._entries.values()
            if entry.status == "OPEN"
        ]
        open_entries.sort(key=lambda item: item.entry_id)
        return tuple(self._entry_to_constraint(entry) for entry in open_entries)

    def record_issues(
        self,
        issues: tuple[WikiValidationIssue, ...],
        *,
        build_attempt_id: str | None,
    ) -> tuple[RepairLedgerRecord, ...]:
        """Record one validation round's issues; persist atomically + ledger.

        For each issue category:
          - existing OPEN entry → occurrence++, last_seen=now, pass_count=0,
            append sample;
          - existing CLOSED entry → reopen (OPEN, pass_count=0, occurrence++,
            closed_at=None), append sample;
          - new → create OPEN entry, occurrence=1, pass_count=0.

        The ``build_attempt_id`` parameter is propagated to every created
        sample (§11.2: previously ``_issue_to_sample`` fell back to
        ``issue.build_attempt_id``, which is often ``None`` because structural
        issues are minted by the runtime without a caller-supplied id).
        """

        if not isinstance(issues, tuple):
            raise ValueError("issues must be a tuple of WikiValidationIssue")
        now = utc_now()
        ledger_records: list[RepairLedgerRecord] = []
        for issue in issues:
            self._validate_issue(issue)
            category = issue.category
            entry_id = f"WE-{category.value}"
            existing = self._entries.get(entry_id)
            sample = self._issue_to_sample(issue, now, build_attempt_id)
            if existing is None:
                entry = WikiErrorEntry(
                    entry_id=entry_id,
                    category=category,
                    constraint_id=category.value,
                    status="OPEN",
                    occurrence_count=1,
                    first_seen=now,
                    last_seen=now,
                    pass_count=0,
                    samples=(sample,),
                    closed_at=None,
                )
                before_status: str | None = None
                after_status = "OPEN"
                validation_result = "BLOCKED"
            elif existing.status == "CLOSED":
                entry = WikiErrorEntry(
                    entry_id=entry_id,
                    category=category,
                    constraint_id=category.value,
                    status="OPEN",
                    occurrence_count=existing.occurrence_count + 1,
                    first_seen=existing.first_seen,
                    last_seen=now,
                    pass_count=0,
                    samples=self._append_sample(existing.samples, sample),
                    closed_at=None,
                )
                before_status = "CLOSED"
                after_status = "OPEN"
                validation_result = "REOPENED"
            else:
                entry = WikiErrorEntry(
                    entry_id=entry_id,
                    category=category,
                    constraint_id=category.value,
                    status="OPEN",
                    occurrence_count=existing.occurrence_count + 1,
                    first_seen=existing.first_seen,
                    last_seen=now,
                    pass_count=0,
                    samples=self._append_sample(existing.samples, sample),
                    closed_at=None,
                )
                before_status = "OPEN"
                after_status = "OPEN"
                validation_result = "BLOCKED"
            self._entries[entry_id] = entry
            ledger_records.append(
                RepairLedgerRecord(
                    timestamp=now,
                    build_attempt_id=build_attempt_id,
                    category=category,
                    area_slug=issue.area_slug,
                    page_slug=issue.page_slug,
                    page_path=issue.page_path,
                    sample_id=sample.sample_id,
                    repair_mode="record_issue",
                    before_status=before_status,
                    after_status=after_status,
                    validation_result=validation_result,
                )
            )
        if ledger_records:
            self._persist()
            for record in ledger_records:
                self._store.append_repair_ledger(record)
        return tuple(ledger_records)

    def record_clean(
        self,
        checked_categories: tuple[WikiErrorCategory, ...],
        *,
        build_attempt_id: str | None,
    ) -> tuple[RepairLedgerRecord, ...]:
        """Advance pass_count for OPEN entries not seen this clean round.

        Only categories that were *actually checked and did not recur* advance.
        Reaching ``CLEAN_THRESHOLD`` clean cycles transitions an entry to
        CLOSED (§12, TEST 12/13/25).
        """

        if not isinstance(checked_categories, tuple):
            raise ValueError("checked_categories must be a tuple")
        now = utc_now()
        ledger_records: list[RepairLedgerRecord] = []
        checked_set = set(checked_categories)
        for entry in list(self._entries.values()):
            if entry.status != "OPEN":
                continue
            if entry.category not in checked_set:
                continue
            new_pass_count = entry.pass_count + 1
            if new_pass_count >= CLEAN_THRESHOLD:
                updated = WikiErrorEntry(
                    entry_id=entry.entry_id,
                    category=entry.category,
                    constraint_id=entry.constraint_id,
                    status="CLOSED",
                    occurrence_count=entry.occurrence_count,
                    first_seen=entry.first_seen,
                    last_seen=now,
                    pass_count=new_pass_count,
                    samples=entry.samples,
                    closed_at=now,
                )
                validation_result = "CLOSED"
                after_status = "CLOSED"
            else:
                updated = WikiErrorEntry(
                    entry_id=entry.entry_id,
                    category=entry.category,
                    constraint_id=entry.constraint_id,
                    status="OPEN",
                    occurrence_count=entry.occurrence_count,
                    first_seen=entry.first_seen,
                    last_seen=now,
                    pass_count=new_pass_count,
                    samples=entry.samples,
                    closed_at=None,
                )
                validation_result = "ADVANCED"
                after_status = "OPEN"
            self._entries[entry.entry_id] = updated
            ledger_records.append(
                RepairLedgerRecord(
                    timestamp=now,
                    build_attempt_id=build_attempt_id,
                    category=entry.category,
                    area_slug=None,
                    page_slug=None,
                    page_path=None,
                    sample_id=None,
                    repair_mode="record_clean",
                    before_status="OPEN",
                    after_status=after_status,
                    validation_result=validation_result,
                )
            )
        if ledger_records:
            self._persist()
            for record in ledger_records:
                self._store.append_repair_ledger(record)
        return tuple(ledger_records)

    def mark_sample_fixed(
        self,
        entry_id: str,
        sample_id: str,
        *,
        build_attempt_id: str | None,
        repair_metadata: dict[str, str] | None = None,
    ) -> RepairLedgerRecord:
        """Mark one sample fixed without closing the entry (§11: independent)."""

        entry = self._entries.get(entry_id)
        if entry is None:
            raise ValueError(f"unknown error book entry: {entry_id}")
        now = utc_now()
        new_samples = tuple(
            (
                WikiErrorSample(
                    sample_id=sample.sample_id,
                    build_attempt_id=sample.build_attempt_id,
                    area_slug=sample.area_slug,
                    page_slug=sample.page_slug,
                    page_path=sample.page_path,
                    observation=sample.observation,
                    contributing_refs=sample.contributing_refs,
                    first_seen=sample.first_seen,
                    fixed=True,
                    fixed_at=now,
                    repair_metadata=repair_metadata or sample.repair_metadata,
                )
                if sample.sample_id == sample_id
                else sample
            )
            for sample in entry.samples
        )
        self._entries[entry_id] = WikiErrorEntry(
            entry_id=entry.entry_id,
            category=entry.category,
            constraint_id=entry.constraint_id,
            status=entry.status,
            occurrence_count=entry.occurrence_count,
            first_seen=entry.first_seen,
            last_seen=entry.last_seen,
            pass_count=entry.pass_count,
            samples=new_samples,
            closed_at=entry.closed_at,
        )
        self._persist()
        record = RepairLedgerRecord(
            timestamp=now,
            build_attempt_id=build_attempt_id,
            category=entry.category,
            area_slug=None,
            page_slug=None,
            page_path=None,
            sample_id=sample_id,
            repair_mode="mark_sample_fixed",
            before_status=entry.status,
            after_status=entry.status,
            validation_result="CLEAN",
        )
        self._store.append_repair_ledger(record)
        return record

    def _persist(self) -> None:
        self._store.save(
            tuple(
                sorted(self._entries.values(), key=lambda item: item.entry_id)
            )
        )

    @staticmethod
    def _validate_issue(issue: object) -> None:
        from .wiki import WikiProvenanceRef  # local: avoid circular import

        if not isinstance(issue, WikiValidationIssue):
            raise ValueError("issue must be a WikiValidationIssue")
        if not isinstance(issue.category, WikiErrorCategory):
            raise ValueError("issue category must be a WikiErrorCategory")
        if issue.layer not in {"structural", "semantic"}:
            raise ValueError("issue layer must be structural or semantic")
        if not isinstance(issue.observation, str) or not issue.observation:
            raise ValueError("issue observation must be a non-empty string")
        if not isinstance(issue.contributing_refs, tuple):
            raise ValueError("issue contributing_refs must be a tuple")
        for ref in issue.contributing_refs:
            if not isinstance(ref, WikiProvenanceRef):
                raise ValueError(
                    "issue contributing_refs must be WikiProvenanceRef values"
                )
            # run_id is always a run_ UUID4 ref; validate its shape. The
            # research_ref prefix varies by namespace (paper_, approach_,
            # finding_, problem_, ...) and was already validated against the
            # accepted universe by validate_areas_against / inspect before
            # reaching the Error Book, so we only assert it is non-empty here.
            validate_ref(ref.run_id, "run", "issue contributing run_id")
            if not isinstance(ref.research_ref, str) or not ref.research_ref:
                raise ValueError(
                    "issue contributing research_ref must be a non-empty string"
                )
        if issue.repair_metadata is not None:
            if not isinstance(issue.repair_metadata, dict) or not all(
                isinstance(k, str) and isinstance(v, str)
                for k, v in issue.repair_metadata.items()
            ):
                raise ValueError("issue repair_metadata must be a dict of strings")

    @staticmethod
    def _issue_to_sample(
        issue: WikiValidationIssue,
        now: datetime,
        build_attempt_id: str | None,
    ) -> WikiErrorSample:
        # §11.2: the record_issues-level build_attempt_id is authoritative and
        # always propagated to the sample. We fall back to issue.build_attempt_id
        # only when the caller did not pass one (structural precheck path).
        resolved = (
            build_attempt_id
            if build_attempt_id is not None
            else issue.build_attempt_id
        )
        return WikiErrorSample(
            sample_id=uuid4().hex,
            build_attempt_id=resolved,
            area_slug=issue.area_slug,
            page_slug=issue.page_slug,
            page_path=issue.page_path,
            observation=issue.observation,
            contributing_refs=issue.contributing_refs,
            first_seen=now,
            fixed=False,
            fixed_at=None,
            repair_metadata=issue.repair_metadata,
        )

    @staticmethod
    def _append_sample(
        existing: tuple[WikiErrorSample, ...], sample: WikiErrorSample
    ) -> tuple[WikiErrorSample, ...]:
        combined = (*existing, sample)
        if len(combined) > MAX_SAMPLES:
            combined = combined[-MAX_SAMPLES:]
        return combined

    @staticmethod
    def _entry_to_constraint(entry: WikiErrorEntry) -> ActiveConstraint:
        # §12: do NOT surface raw sample observations. Only a count is exposed.
        return ActiveConstraint(
            category=entry.category,
            constraint_text=WIKI_CONSTRAINTS[entry.category],
            occurrence_count=entry.occurrence_count,
            sample_count=len(entry.samples),
        )
