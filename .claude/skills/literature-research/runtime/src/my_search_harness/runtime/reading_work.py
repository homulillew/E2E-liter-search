"""Persist recoverable Deep Reader work products outside Research State."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

from filelock import FileLock

from my_search_harness.domain.model import GroundedStatement, SourceLocator
from my_search_harness.domain.validation import DomainValidationError, validate_ref


class ReadingWorkError(RuntimeError):
    """A reading assignment or result is invalid."""


class ReadingAssignmentNotFoundError(ReadingWorkError):
    """The assignment reference does not resolve to a persisted assignment."""


class ReadingResultNotFoundError(ReadingWorkError):
    """The assignment has no submitted result yet."""


class ReadingResultConflictError(ReadingWorkError):
    """A write-once result already exists with different content."""


@dataclass(slots=True, frozen=True, kw_only=True)
class ReadingAssignment:
    schema_version: int
    assignment_ref: str
    run_id: str
    paper_ref: str
    basis_revision: int
    focus: str
    context: str


@dataclass(slots=True, frozen=True, kw_only=True)
class PaperUnderstanding:
    summary: str
    relevance_to_current_question: str
    contributions: tuple[GroundedStatement, ...] = ()
    key_results: tuple[GroundedStatement, ...] = ()
    limitations: tuple[GroundedStatement, ...] = ()
    material_conditions: tuple[GroundedStatement, ...] = ()


@dataclass(slots=True, frozen=True, kw_only=True)
class DeepReadResult:
    paper_understanding: PaperUnderstanding
    answer_to_current_uncertainty: str
    unexpected_discoveries: tuple[str, ...] = ()
    unresolved_source_limits: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True, kw_only=True)
class StoredDeepReadResult:
    schema_version: int
    assignment_ref: str
    run_id: str
    paper_ref: str
    basis_revision: int
    result: DeepReadResult


@dataclass(slots=True, frozen=True, kw_only=True)
class DeepReadSubmissionReceipt:
    assignment_ref: str
    digest: str
    created: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class ReadingWorkSummary:
    """Bounded operational listing entry; never authoritative Research State."""

    assignment_ref: str
    run_id: str
    paper_ref: str
    basis_revision: int
    focus: str
    has_result: bool
    result_digest: str | None


@dataclass(slots=True, frozen=True, kw_only=True)
class ReadingWorkListing:
    """One bounded page of reading work for a single run."""

    run_id: str
    total_count: int
    offset: int
    limit: int
    items: tuple[ReadingWorkSummary, ...]


class ReadingWorkStore:
    """Own immutable assignment files and idempotent, write-once results."""

    _SCHEMA_VERSION = 1

    def __init__(self, scratch_root: str | Path) -> None:
        self._root = Path(scratch_root)
        self._root.mkdir(parents=True, exist_ok=True)

    def create_assignment(
        self,
        *,
        run_id: str,
        paper_ref: str,
        basis_revision: int,
        focus: str,
        context: str = "",
    ) -> ReadingAssignment:
        assignment = ReadingAssignment(
            schema_version=self._SCHEMA_VERSION,
            assignment_ref=f"read_{uuid4()}",
            run_id=run_id,
            paper_ref=paper_ref,
            basis_revision=basis_revision,
            focus=focus,
            context=context,
        )
        self._validate_assignment(assignment)
        directory = self._assignment_directory(run_id, assignment.assignment_ref)
        try:
            directory.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:  # UUID4 collision: fail closed, never overwrite.
            raise ReadingWorkError("reading assignment reference already exists") from exc
        self._write_atomic(
            directory / "assignment.json",
            self._assignment_to_dict(assignment),
        )
        return assignment

    def load_assignment(self, assignment_ref: str) -> ReadingAssignment:
        validate_ref(assignment_ref, "read", "assignment_ref")
        matches = tuple(self._root.glob(f"run_*/reading/{assignment_ref}"))
        if len(matches) != 1:
            raise ReadingAssignmentNotFoundError(
                f"reading assignment {assignment_ref!r} was not found"
            )
        try:
            value = self._read_json(matches[0] / "assignment.json")
            assignment = self._assignment_from_dict(value)
        except FileNotFoundError as exc:
            raise ReadingAssignmentNotFoundError(
                f"reading assignment {assignment_ref!r} was not found"
            ) from exc
        if assignment.assignment_ref != assignment_ref:
            raise ReadingWorkError("assignment path does not match assignment_ref")
        return assignment

    def submit_result(
        self,
        assignment_ref: str,
        result: DeepReadResult,
    ) -> DeepReadSubmissionReceipt:
        assignment = self.load_assignment(assignment_ref)
        self._validate_result(result)
        envelope = StoredDeepReadResult(
            schema_version=self._SCHEMA_VERSION,
            assignment_ref=assignment.assignment_ref,
            run_id=assignment.run_id,
            paper_ref=assignment.paper_ref,
            basis_revision=assignment.basis_revision,
            result=result,
        )
        value = self._stored_result_to_dict(envelope)
        digest = self._result_digest(value["result"])
        directory = self._assignment_directory(
            assignment.run_id,
            assignment.assignment_ref,
        )
        result_path = directory / "result.json"
        with FileLock(directory / ".result.lock"):
            if result_path.exists():
                existing = self._stored_result_from_dict(self._read_json(result_path))
                existing_value = self._stored_result_to_dict(existing)
                if self._result_digest(existing_value["result"]) != digest:
                    raise ReadingResultConflictError(
                        "a different result is already stored for this assignment"
                    )
                return DeepReadSubmissionReceipt(
                    assignment_ref=assignment_ref,
                    digest=digest,
                    created=False,
                )
            self._write_atomic(result_path, value)
        return DeepReadSubmissionReceipt(
            assignment_ref=assignment_ref,
            digest=digest,
            created=True,
        )

    def load_result(self, assignment_ref: str) -> StoredDeepReadResult:
        assignment = self.load_assignment(assignment_ref)
        path = self._assignment_directory(
            assignment.run_id,
            assignment.assignment_ref,
        ) / "result.json"
        try:
            stored = self._stored_result_from_dict(self._read_json(path))
        except FileNotFoundError as exc:
            raise ReadingResultNotFoundError(
                f"reading assignment {assignment_ref!r} has no result"
            ) from exc
        if (
            stored.assignment_ref != assignment.assignment_ref
            or stored.run_id != assignment.run_id
            or stored.paper_ref != assignment.paper_ref
            or stored.basis_revision != assignment.basis_revision
        ):
            raise ReadingWorkError("result envelope does not match its assignment")
        return stored

    def list_assignments(
        self,
        *,
        run_id: str,
        offset: int = 0,
        limit: int = 20,
    ) -> ReadingWorkListing:
        """Enumerate this run's persisted assignments in bounded pages.

        Operational recovery projection only: listing never advances
        ``state_revision`` and the full result stays behind ``load_result``.
        Entries are ordered by persisted assignment reference so pages are
        stable across listings of the same scratch tree.
        """

        validate_ref(run_id, "run", "run_id")
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ReadingWorkError("offset must be a non-negative integer")
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
            or limit > 100
        ):
            raise ReadingWorkError("limit must be an integer from 1 to 100")
        reading_root = self._root / run_id / "reading"
        assignment_dirs = (
            sorted(path for path in reading_root.glob("read_*") if path.is_dir())
            if reading_root.is_dir()
            else ()
        )
        page = assignment_dirs[offset : offset + limit]
        items: list[ReadingWorkSummary] = []
        for directory in page:
            try:
                assignment = self._assignment_from_dict(
                    self._read_json(directory / "assignment.json")
                )
            except ReadingWorkError:
                # A malformed assignment cannot be recovered through the
                # listing; fail closed for that entry without hiding its
                # neighbors from resume.
                continue
            if assignment.run_id != run_id:
                raise ReadingWorkError(
                    "assignment path does not match its persisted run_id"
                )
            has_result = (directory / "result.json").is_file()
            result_digest: str | None = None
            if has_result:
                try:
                    stored = self._stored_result_from_dict(
                        self._read_json(directory / "result.json")
                    )
                    result_digest = self._result_digest(
                        self._stored_result_to_dict(stored)["result"]
                    )
                except ReadingWorkError:
                    # Keep the boolean signal honest even when the stored
                    # result cannot be projected to a digest.
                    has_result = True
                    result_digest = None
            items.append(
                ReadingWorkSummary(
                    assignment_ref=assignment.assignment_ref,
                    run_id=assignment.run_id,
                    paper_ref=assignment.paper_ref,
                    basis_revision=assignment.basis_revision,
                    focus=assignment.focus,
                    has_result=has_result,
                    result_digest=result_digest,
                )
            )
        return ReadingWorkListing(
            run_id=run_id,
            total_count=len(assignment_dirs),
            offset=offset,
            limit=limit,
            items=tuple(items),
        )

    def _assignment_directory(self, run_id: str, assignment_ref: str) -> Path:
        validate_ref(run_id, "run", "run_id")
        validate_ref(assignment_ref, "read", "assignment_ref")
        return self._root / run_id / "reading" / assignment_ref

    @classmethod
    def _validate_assignment(cls, value: object) -> None:
        if not isinstance(value, ReadingAssignment):
            raise ReadingWorkError("assignment must be a ReadingAssignment")
        if value.schema_version != cls._SCHEMA_VERSION:
            raise ReadingWorkError("assignment has an unsupported schema version")
        try:
            validate_ref(value.assignment_ref, "read", "assignment_ref")
            validate_ref(value.run_id, "run", "assignment.run_id")
            validate_ref(value.paper_ref, "paper", "assignment.paper_ref")
        except DomainValidationError as exc:
            raise ReadingWorkError(str(exc)) from exc
        if (
            not isinstance(value.basis_revision, int)
            or isinstance(value.basis_revision, bool)
            or value.basis_revision < 1
        ):
            raise ReadingWorkError("assignment basis_revision must be positive")
        if not isinstance(value.focus, str) or not value.focus.strip():
            raise ReadingWorkError("assignment focus must be a non-empty string")
        if not isinstance(value.context, str):
            raise ReadingWorkError("assignment context must be a string")

    @staticmethod
    def _validate_statement(value: object, path: str) -> None:
        if not isinstance(value, GroundedStatement):
            raise ReadingWorkError(f"{path} must contain GroundedStatement values")
        if not isinstance(value.statement, str) or not value.statement.strip():
            raise ReadingWorkError(f"{path}.statement must be non-empty")
        if not isinstance(value.locators, tuple):
            raise ReadingWorkError(f"{path}.locators must be a tuple")
        for locator in value.locators:
            if (
                not isinstance(locator, SourceLocator)
                or not isinstance(locator.kind, str)
                or not locator.kind.strip()
                or not isinstance(locator.value, str)
                or not locator.value.strip()
            ):
                raise ReadingWorkError(f"{path}.locators contains an invalid locator")

    @classmethod
    def _validate_result(cls, value: object) -> None:
        if not isinstance(value, DeepReadResult):
            raise ReadingWorkError("result must be a DeepReadResult")
        understanding = value.paper_understanding
        if not isinstance(understanding, PaperUnderstanding):
            raise ReadingWorkError("paper_understanding has the wrong type")
        for name, text in (
            ("summary", understanding.summary),
            (
                "relevance_to_current_question",
                understanding.relevance_to_current_question,
            ),
            (
                "answer_to_current_uncertainty",
                value.answer_to_current_uncertainty,
            ),
        ):
            if not isinstance(text, str) or not text.strip():
                raise ReadingWorkError(f"{name} must be a non-empty string")
        for name in (
            "contributions",
            "key_results",
            "limitations",
            "material_conditions",
        ):
            statements = getattr(understanding, name)
            if not isinstance(statements, tuple):
                raise ReadingWorkError(f"paper_understanding.{name} must be a tuple")
            for index, statement in enumerate(statements):
                cls._validate_statement(
                    statement,
                    f"paper_understanding.{name}[{index}]",
                )
        for name in ("unexpected_discoveries", "unresolved_source_limits"):
            items = getattr(value, name)
            if not isinstance(items, tuple) or not all(
                isinstance(item, str) and bool(item.strip()) for item in items
            ):
                raise ReadingWorkError(f"{name} must contain non-empty strings")

    @staticmethod
    def _statement_to_dict(statement: GroundedStatement) -> dict[str, object]:
        return {
            "statement": statement.statement,
            "locators": [
                {"kind": locator.kind, "value": locator.value}
                for locator in statement.locators
            ],
        }

    @staticmethod
    def _statement_from_dict(value: object, path: str) -> GroundedStatement:
        if not isinstance(value, dict) or set(value) != {"statement", "locators"}:
            raise ReadingWorkError(f"{path} has unexpected fields")
        locators_value = value["locators"]
        if not isinstance(locators_value, list):
            raise ReadingWorkError(f"{path}.locators must be a list")
        locators: list[SourceLocator] = []
        for index, locator in enumerate(locators_value):
            if not isinstance(locator, dict) or set(locator) != {"kind", "value"}:
                raise ReadingWorkError(
                    f"{path}.locators[{index}] has unexpected fields"
                )
            locators.append(
                SourceLocator(kind=locator["kind"], value=locator["value"])
            )
        return GroundedStatement(
            statement=value["statement"],
            locators=tuple(locators),
        )

    @classmethod
    def _result_to_dict(cls, result: DeepReadResult) -> dict[str, object]:
        understanding = result.paper_understanding
        return {
            "paper_understanding": {
                "summary": understanding.summary,
                "relevance_to_current_question": (
                    understanding.relevance_to_current_question
                ),
                "contributions": [
                    cls._statement_to_dict(item) for item in understanding.contributions
                ],
                "key_results": [
                    cls._statement_to_dict(item) for item in understanding.key_results
                ],
                "limitations": [
                    cls._statement_to_dict(item) for item in understanding.limitations
                ],
                "material_conditions": [
                    cls._statement_to_dict(item)
                    for item in understanding.material_conditions
                ],
            },
            "answer_to_current_uncertainty": result.answer_to_current_uncertainty,
            "unexpected_discoveries": list(result.unexpected_discoveries),
            "unresolved_source_limits": list(result.unresolved_source_limits),
        }

    @classmethod
    def _result_from_dict(cls, value: object) -> DeepReadResult:
        expected = {
            "paper_understanding",
            "answer_to_current_uncertainty",
            "unexpected_discoveries",
            "unresolved_source_limits",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ReadingWorkError("result has unexpected fields")
        raw_understanding = value["paper_understanding"]
        understanding_fields = {
            "summary",
            "relevance_to_current_question",
            "contributions",
            "key_results",
            "limitations",
            "material_conditions",
        }
        if (
            not isinstance(raw_understanding, dict)
            or set(raw_understanding) != understanding_fields
        ):
            raise ReadingWorkError("paper_understanding has unexpected fields")

        def statements(name: str) -> tuple[GroundedStatement, ...]:
            raw = raw_understanding[name]
            if not isinstance(raw, list):
                raise ReadingWorkError(f"paper_understanding.{name} must be a list")
            return tuple(
                cls._statement_from_dict(item, f"paper_understanding.{name}[{index}]")
                for index, item in enumerate(raw)
            )

        unexpected = value["unexpected_discoveries"]
        source_limits = value["unresolved_source_limits"]
        if not isinstance(unexpected, list) or not isinstance(source_limits, list):
            raise ReadingWorkError("result discovery and source-limit fields must be lists")
        result = DeepReadResult(
            paper_understanding=PaperUnderstanding(
                summary=raw_understanding["summary"],
                relevance_to_current_question=raw_understanding[
                    "relevance_to_current_question"
                ],
                contributions=statements("contributions"),
                key_results=statements("key_results"),
                limitations=statements("limitations"),
                material_conditions=statements("material_conditions"),
            ),
            answer_to_current_uncertainty=value["answer_to_current_uncertainty"],
            unexpected_discoveries=tuple(unexpected),
            unresolved_source_limits=tuple(source_limits),
        )
        cls._validate_result(result)
        return result

    @classmethod
    def _assignment_to_dict(cls, assignment: ReadingAssignment) -> dict[str, object]:
        return {
            "schema_version": assignment.schema_version,
            "assignment_ref": assignment.assignment_ref,
            "run_id": assignment.run_id,
            "paper_ref": assignment.paper_ref,
            "basis_revision": assignment.basis_revision,
            "focus": assignment.focus,
            "context": assignment.context,
        }

    @classmethod
    def _assignment_from_dict(cls, value: object) -> ReadingAssignment:
        expected = {
            "schema_version",
            "assignment_ref",
            "run_id",
            "paper_ref",
            "basis_revision",
            "focus",
            "context",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ReadingWorkError("assignment.json has unexpected fields")
        assignment = ReadingAssignment(**value)
        cls._validate_assignment(assignment)
        return assignment

    @classmethod
    def _stored_result_to_dict(
        cls,
        stored: StoredDeepReadResult,
    ) -> dict[str, object]:
        return {
            "schema_version": stored.schema_version,
            "assignment_ref": stored.assignment_ref,
            "run_id": stored.run_id,
            "paper_ref": stored.paper_ref,
            "basis_revision": stored.basis_revision,
            "result": cls._result_to_dict(stored.result),
        }

    @classmethod
    def _stored_result_from_dict(cls, value: object) -> StoredDeepReadResult:
        expected = {
            "schema_version",
            "assignment_ref",
            "run_id",
            "paper_ref",
            "basis_revision",
            "result",
        }
        if not isinstance(value, dict) or set(value) != expected:
            raise ReadingWorkError("result.json has unexpected fields")
        if value["schema_version"] != cls._SCHEMA_VERSION:
            raise ReadingWorkError("result.json has an unsupported schema version")
        stored = StoredDeepReadResult(
            schema_version=value["schema_version"],
            assignment_ref=value["assignment_ref"],
            run_id=value["run_id"],
            paper_ref=value["paper_ref"],
            basis_revision=value["basis_revision"],
            result=cls._result_from_dict(value["result"]),
        )
        assignment_shape = ReadingAssignment(
            schema_version=stored.schema_version,
            assignment_ref=stored.assignment_ref,
            run_id=stored.run_id,
            paper_ref=stored.paper_ref,
            basis_revision=stored.basis_revision,
            focus="stored-result-envelope",
            context="",
        )
        cls._validate_assignment(assignment_shape)
        return stored

    @staticmethod
    def _result_digest(value: object) -> str:
        payload = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _read_json(path: Path) -> object:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            if isinstance(exc, FileNotFoundError):
                raise
            raise ReadingWorkError(f"{path.name} cannot be read") from exc

    @staticmethod
    def _write_atomic(path: Path, value: object) -> None:
        payload = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ) + "\n"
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
