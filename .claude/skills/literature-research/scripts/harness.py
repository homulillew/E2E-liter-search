#!/usr/bin/env python3
"""Machine-readable Claude Code adapter over public runtime capabilities."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import NoReturn, TextIO


def _skill_dir() -> Path:
    configured = os.environ.get("CLAUDE_SKILL_DIR")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1]


def _reexec_skill_venv() -> None:
    # If a Skill-local .venv exists and we are not already running under it,
    # re-exec this script under the venv interpreter so the bundled runtime
    # and its dependencies (e.g. deepxiv-sdk) are available without the caller
    # having to know the venv path. Cross-platform: Windows uses
    # Scripts\python.exe, POSIX uses bin/python. Mirrors doctor.py's logic.
    skill = _skill_dir()
    candidates = (
        skill / ".venv" / "Scripts" / "python.exe",
        skill / ".venv" / "bin" / "python",
    )
    venv_python = next((path for path in candidates if path.is_file()), None)
    if venv_python is None:
        return
    if Path(sys.executable).resolve() == venv_python.resolve():
        return
    # os.execv replaces the process cleanly on POSIX. On Windows execv does not
    # fully replace the running image, so spawn the venv Python as a child and
    # forward its exit code, preserving all original argv.
    if os.name == "posix":
        os.execv(
            str(venv_python),
            [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]],
        )
    else:
        import subprocess

        result = subprocess.run(
            [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]]
        )
        raise SystemExit(result.returncode)


def _bootstrap_runtime() -> None:
    skill = _skill_dir()
    bundled = skill / "runtime" / "src"
    project = skill.parents[2] / "src" if len(skill.parents) >= 3 else Path()
    for candidate in (bundled, project):
        if (candidate / "my_search_harness").is_dir():
            sys.path.insert(0, str(candidate))
            return


_bootstrap_runtime()

# Credential bootstrap: if DEEPXIV_TOKEN is not already in the environment but
# a user-local credential file exists (written by `configure-token`), inject it
# into os.environ for this process only. The environment always wins and is
# never overwritten. This keeps the DeepXiv providers (which read
# os.environ["DEEPXIV_TOKEN"]) unchanged while removing the shell-inheritance
# dependency. `configure-token` is handled before this import path is reached
# because it is dispatched in main(); this line is a no-op for that command.
from my_search_harness.runtime.credentials import (  # noqa: E402
    resolve_deepxiv_token,
)
from my_search_harness.runtime.adapter_security import (  # noqa: E402
    safe_message as _safe_message,
)

_token = resolve_deepxiv_token()
if _token is not None and not os.environ.get("DEEPXIV_TOKEN", "").strip():
    os.environ["DEEPXIV_TOKEN"] = _token

from my_search_harness.domain import (  # noqa: E402
    ArtifactKind,
    CompletionVerdict,
    GroundedStatement,
    LiteratureSource,
    PaperAnalysis,
    PaperResearchStatus,
    SourceLocator,
    SourceRelation,
)
from my_search_harness.runtime import (  # noqa: E402
    BlindReadResult,
    BriefRepairFeedback,
    CitationReference,
    BlockingGapSpec,
    ContextContinuation,
    ContextSection,
    CreateRunRequest,
    DeepReadResult,
    IntegrityDisposition,
    LocalAuditLog,
    LocalV1Runtime,
    NewBlockingGap,
    PaperSearchHit,
    PaperUnderstanding,
    PutApproachFamily,
    PutInvestigationGap,
    PutLandscapeFinding,
    PutOpenProblem,
    PutPaperAnalysis,
    ReopenBlockingGap,
    RepairTarget,
    ReaderIssue,
    ReportBrief,
    ReportManuscript,
    ReportReviewResult,
    ResearchIntegrityReview,
    ResearchMutationBatch,
    ResearchPut,
    RetractApproachFamily,
    RetractLandscapeFinding,
    RetractOpenProblem,
    SetGapResolution,
    SetPaperResearchStatus,
    WikiAreaDraft,
    WikiPageDraft,
    WikiProvenanceRef,
    WikiSourceRun,
    WikiValidationIssue,
)


class AdapterInputError(ValueError):
    """The caller supplied malformed typed command input."""


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise AdapterInputError(message)


RuntimeFactory = Callable[[Path, bool], LocalV1Runtime]


def _default_runtime_factory(workspace: Path, external: bool) -> LocalV1Runtime:
    audit = LocalAuditLog(workspace / "runs")
    if external:
        return LocalV1Runtime.from_deepxiv_env(workspace, audit_sink=audit)
    return LocalV1Runtime(
        workspace,
        paper_search_provider=None,
        source_access_provider=None,
        audit_sink=audit,
    )


def _jsonable(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _jsonable(getattr(value, field.name)) for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return [_jsonable(item) for item in sorted(value, key=str)]
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    return value


def _emit(stream: TextIO, payload: Mapping[str, object]) -> None:
    stream.write(json.dumps(_jsonable(payload), ensure_ascii=False, sort_keys=True))
    stream.write("\n")


def _load_input(path: str) -> dict[str, object]:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AdapterInputError(f"input file not found: {path}") from exc
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AdapterInputError(f"input file is not valid UTF-8 JSON: {path}") from exc
    if not isinstance(value, dict):
        raise AdapterInputError("input JSON must be an object")
    return value


def _shape(
    value: Mapping[str, object],
    *,
    required: frozenset[str],
    optional: frozenset[str] = frozenset(),
) -> None:
    missing = required - value.keys()
    unknown = value.keys() - required - optional
    if missing:
        raise AdapterInputError(f"missing input fields: {', '.join(sorted(missing))}")
    if unknown:
        raise AdapterInputError(f"unknown input fields: {', '.join(sorted(unknown))}")


def _string(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AdapterInputError(f"{name} must be a non-empty string")
    return value


def _strings(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item for item in value
    ):
        raise AdapterInputError(f"{name} must be an array of non-empty strings")
    return tuple(value)


def _optional_strings(value: Mapping[str, object], name: str) -> tuple[str, ...]:
    raw = value.get(name, [])
    return _strings(raw, name)


def _locator(value: object, name: str = "locator") -> SourceLocator | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise AdapterInputError(f"{name} must be an object or null")
    _shape(value, required=frozenset({"kind", "value"}))
    return SourceLocator(
        kind=_string(value["kind"], f"{name}.kind"),
        value=_string(value["value"], f"{name}.value"),
    )


def _locator_args(args: argparse.Namespace) -> SourceLocator | None:
    if args.locator_kind is None and args.locator_value is None:
        return None
    if args.locator_kind is None or args.locator_value is None:
        raise AdapterInputError(
            "locator-kind and locator-value must be provided together"
        )
    return SourceLocator(kind=args.locator_kind, value=args.locator_value)


def _literature_source(value: object) -> LiteratureSource:
    if not isinstance(value, dict):
        raise AdapterInputError("sources entries must be objects")
    _shape(
        value,
        required=frozenset({"paper_ref", "relation"}),
        optional=frozenset({"locator"}),
    )
    try:
        relation = SourceRelation(_string(value["relation"], "relation"))
    except ValueError as exc:
        raise AdapterInputError(
            "relation must be SUPPORTS, CHALLENGES, or QUALIFIES"
        ) from exc
    return LiteratureSource(
        paper_ref=_string(value["paper_ref"], "paper_ref"),
        relation=relation,
        locator=_locator(value.get("locator")),
    )


def _sources(value: Mapping[str, object]) -> frozenset[LiteratureSource]:
    raw = value.get("sources", [])
    if not isinstance(raw, list):
        raise AdapterInputError("sources must be an array")
    return frozenset(_literature_source(item) for item in raw)


_HIT_FIELDS = frozenset(
    {
        "title",
        "authors",
        "publication_year",
        "publication_date",
        "doi",
        "arxiv_id",
        "canonical_url",
        "other_identifiers",
        "abstract",
        "provider_summary",
        "provider_score",
        "citation_count",
        "categories",
    }
)


def _optional_string(value: object, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise AdapterInputError(f"{name} must be a non-empty string or null")
    return value


def _optional_int(value: object, name: str) -> int | None:
    if value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool):
        raise AdapterInputError(f"{name} must be an integer or null")
    return value


def _integer(value: object, name: str) -> int:
    result = _optional_int(value, name)
    if result is None:
        raise AdapterInputError(f"{name} must be an integer")
    return result


def _non_negative_integer(value: object, name: str) -> int:
    result = _integer(value, name)
    if result < 0:
        raise AdapterInputError(f"{name} must be non-negative")
    return result


def _optional_float(value: object, name: str) -> float | None:
    if value is None:
        return None
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise AdapterInputError(f"{name} must be a number or null")
    return float(value)


def _hit(value: object) -> PaperSearchHit:
    if not isinstance(value, dict):
        raise AdapterInputError("hits entries must be objects")
    _shape(value, required=frozenset({"title"}), optional=_HIT_FIELDS - {"title"})
    other = value.get("other_identifiers", {})
    if not isinstance(other, dict) or not all(
        isinstance(key, str) and isinstance(item, str) for key, item in other.items()
    ):
        raise AdapterInputError("other_identifiers must map strings to strings")
    return PaperSearchHit(
        title=_string(value["title"], "title"),
        authors=_strings(value.get("authors", []), "authors"),
        publication_year=_optional_int(
            value.get("publication_year"), "publication_year"
        ),
        publication_date=_optional_string(
            value.get("publication_date"), "publication_date"
        ),
        doi=_optional_string(value.get("doi"), "doi"),
        arxiv_id=_optional_string(value.get("arxiv_id"), "arxiv_id"),
        canonical_url=_optional_string(value.get("canonical_url"), "canonical_url"),
        other_identifiers=other,
        abstract=_optional_string(value.get("abstract"), "abstract"),
        provider_summary=_optional_string(
            value.get("provider_summary"), "provider_summary"
        ),
        provider_score=_optional_float(value.get("provider_score"), "provider_score"),
        citation_count=_optional_int(value.get("citation_count"), "citation_count"),
        categories=_strings(value.get("categories", []), "categories"),
    )


def _analysis(value: Mapping[str, object]) -> PaperAnalysis:
    locators_raw = value.get("key_locators", [])
    if not isinstance(locators_raw, list):
        raise AdapterInputError("key_locators must be an array")
    locators = tuple(_locator(item, "key_locators entry") for item in locators_raw)
    if any(item is None for item in locators):
        raise AdapterInputError("key_locators entries cannot be null")
    return PaperAnalysis(
        summary=_string(value["summary"], "summary"),
        relevance_to_run=_string(value["relevance_to_run"], "relevance_to_run"),
        contributions=_optional_grounded_statements(value, "contributions"),
        key_results=_optional_grounded_statements(value, "key_results"),
        limitations=_optional_grounded_statements(value, "limitations"),
        key_locators=tuple(item for item in locators if item is not None),
    )


def _grounded_statement(value: object, name: str) -> GroundedStatement:
    # Keep the one real V1 CLI shape readable while all examples and persisted
    # writes move to explicit statement-local grounding objects.
    if isinstance(value, str):
        return GroundedStatement(statement=value)
    if not isinstance(value, dict):
        raise AdapterInputError(f"{name} must be a string or object")
    _shape(
        value,
        required=frozenset({"statement"}),
        optional=frozenset({"locators"}),
    )
    raw_locators = value.get("locators", [])
    if not isinstance(raw_locators, list):
        raise AdapterInputError(f"{name}.locators must be an array")
    locators = tuple(
        _locator(item, f"{name}.locators[{index}]")
        for index, item in enumerate(raw_locators)
    )
    if any(locator is None for locator in locators):
        raise AdapterInputError(f"{name}.locators entries cannot be null")
    return GroundedStatement(
        statement=_string(value["statement"], f"{name}.statement"),
        locators=tuple(locator for locator in locators if locator is not None),
    )


def _optional_grounded_statements(
    value: Mapping[str, object], name: str
) -> tuple[GroundedStatement, ...]:
    raw = value.get(name, [])
    if not isinstance(raw, list):
        raise AdapterInputError(f"{name} must be an array")
    return tuple(
        _grounded_statement(item, f"{name}[{index}]") for index, item in enumerate(raw)
    )


def _deep_read_result(value: Mapping[str, object]) -> DeepReadResult:
    _shape(
        value,
        required=frozenset(
            {"paper_understanding", "answer_to_current_uncertainty"}
        ),
        optional=frozenset(
            {"unexpected_discoveries", "unresolved_source_limits"}
        ),
    )
    raw_understanding = value["paper_understanding"]
    if not isinstance(raw_understanding, dict):
        raise AdapterInputError("paper_understanding must be an object")
    _shape(
        raw_understanding,
        required=frozenset({"summary", "relevance_to_current_question"}),
        optional=frozenset(
            {"contributions", "key_results", "limitations", "material_conditions"}
        ),
    )
    return DeepReadResult(
        paper_understanding=PaperUnderstanding(
            summary=_string(raw_understanding["summary"], "summary"),
            relevance_to_current_question=_string(
                raw_understanding["relevance_to_current_question"],
                "relevance_to_current_question",
            ),
            contributions=_optional_grounded_statements(
                raw_understanding, "contributions"
            ),
            key_results=_optional_grounded_statements(raw_understanding, "key_results"),
            limitations=_optional_grounded_statements(raw_understanding, "limitations"),
            material_conditions=_optional_grounded_statements(
                raw_understanding, "material_conditions"
            ),
        ),
        answer_to_current_uncertainty=_string(
            value["answer_to_current_uncertainty"],
            "answer_to_current_uncertainty",
        ),
        unexpected_discoveries=_optional_strings(value, "unexpected_discoveries"),
        unresolved_source_limits=_optional_strings(
            value, "unresolved_source_limits"
        ),
    )


def _related_refs(value: Mapping[str, object]) -> frozenset[str]:
    has_v2 = "related_refs" in value
    has_v1 = "approach_refs" in value
    if has_v2 and has_v1:
        raise AdapterInputError(
            "provide related_refs only; approach_refs is the legacy alternative"
        )
    field_name = "related_refs" if has_v2 else "approach_refs"
    return frozenset(_optional_strings(value, field_name))


def _research_mutation(value: object) -> ResearchPut:
    if not isinstance(value, dict):
        raise AdapterInputError("mutations entries must be objects")
    mutation_type = _string(value.get("type"), "type")

    if mutation_type == "put_paper_analysis":
        _shape(
            value,
            required=frozenset({"type", "paper_ref", "analysis"}),
        )
        analysis = value["analysis"]
        if not isinstance(analysis, dict):
            raise AdapterInputError("analysis must be an object")
        _shape(
            analysis,
            required=frozenset({"summary", "relevance_to_run"}),
            optional=frozenset(
                {"contributions", "key_results", "limitations", "key_locators"}
            ),
        )
        return PutPaperAnalysis(
            paper_ref=_string(value["paper_ref"], "paper_ref"),
            analysis=_analysis(analysis),
        )

    if mutation_type == "put_approach_family":
        _shape(
            value,
            required=frozenset(
                {"type", "name", "core_idea", "representative_paper_refs"}
            ),
            optional=frozenset({"approach_ref"}),
        )
        return PutApproachFamily(
            approach_ref=_optional_string(value.get("approach_ref"), "approach_ref"),
            name=_string(value["name"], "name"),
            core_idea=_string(value["core_idea"], "core_idea"),
            representative_paper_refs=frozenset(
                _strings(
                    value["representative_paper_refs"],
                    "representative_paper_refs",
                )
            ),
        )

    if mutation_type == "retract_approach_family":
        _shape(value, required=frozenset({"type", "approach_ref"}))
        return RetractApproachFamily(
            approach_ref=_string(value["approach_ref"], "approach_ref")
        )

    if mutation_type in {"put_landscape_finding", "put_open_problem"}:
        ref_name = (
            "finding_ref" if mutation_type == "put_landscape_finding" else "problem_ref"
        )
        _shape(
            value,
            required=frozenset({"type", "statement"}),
            optional=frozenset({ref_name, "approach_refs", "sources"}),
        )
        statement = _string(value["statement"], "statement")
        approach_refs = frozenset(_optional_strings(value, "approach_refs"))
        sources = _sources(value)
        if mutation_type == "put_landscape_finding":
            return PutLandscapeFinding(
                finding_ref=_optional_string(value.get(ref_name), ref_name),
                statement=statement,
                approach_refs=approach_refs,
                sources=sources,
            )
        return PutOpenProblem(
            problem_ref=_optional_string(value.get(ref_name), ref_name),
            statement=statement,
            approach_refs=approach_refs,
            sources=sources,
        )

    if mutation_type == "retract_landscape_finding":
        _shape(value, required=frozenset({"type", "finding_ref"}))
        return RetractLandscapeFinding(
            finding_ref=_string(value["finding_ref"], "finding_ref")
        )

    if mutation_type == "retract_open_problem":
        _shape(value, required=frozenset({"type", "problem_ref"}))
        return RetractOpenProblem(
            problem_ref=_string(value["problem_ref"], "problem_ref")
        )

    if mutation_type == "put_investigation_gap":
        _shape(
            value,
            required=frozenset({"type", "description"}),
            optional=frozenset(
                {"gap_ref", "requirement_refs", "related_refs", "approach_refs"}
            ),
        )
        return PutInvestigationGap(
            gap_ref=_optional_string(value.get("gap_ref"), "gap_ref"),
            description=_string(value["description"], "description"),
            requirement_refs=frozenset(_optional_strings(value, "requirement_refs")),
            related_refs=_related_refs(value),
        )

    if mutation_type == "set_gap_resolution":
        _shape(
            value,
            required=frozenset({"type", "gap_ref", "resolution"}),
        )
        return SetGapResolution(
            gap_ref=_string(value["gap_ref"], "gap_ref"),
            resolution=_optional_string(value["resolution"], "resolution"),
        )

    if mutation_type == "set_paper_research_status":
        _shape(
            value,
            required=frozenset({"type", "paper_ref", "status"}),
            optional=frozenset({"retirement_reason"}),
        )
        try:
            status = PaperResearchStatus(_string(value["status"], "status"))
        except ValueError as exc:
            raise AdapterInputError("status must be ACTIVE or RETIRED") from exc
        return SetPaperResearchStatus(
            paper_ref=_string(value["paper_ref"], "paper_ref"),
            status=status,
            retirement_reason=_optional_string(
                value.get("retirement_reason"), "retirement_reason"
            ),
        )

    raise AdapterInputError(f"unsupported research mutation type: {mutation_type}")


def _manuscript(value: Mapping[str, object]) -> ReportManuscript:
    from my_search_harness.runtime.reading_guide import reading_guide_from_mapping

    _shape(
        value,
        required=frozenset(),
        optional=frozenset({"markdown", "citations", "reading_guide"}),
    )
    raw_citations = value.get("citations", [])
    if not isinstance(raw_citations, list):
        raise AdapterInputError("citations must be an array")
    citations: list[CitationReference] = []
    for raw in raw_citations:
        if not isinstance(raw, dict):
            raise AdapterInputError("citations entries must be objects")
        _shape(
            raw,
            required=frozenset({"citation_id", "paper_ref"}),
            optional=frozenset({"locator"}),
        )
        citations.append(
            CitationReference(
                citation_id=_string(raw["citation_id"], "citation_id"),
                paper_ref=_string(raw["paper_ref"], "paper_ref"),
                locator=_locator(raw.get("locator")),
            )
        )
    markdown = value.get("markdown", "")
    if not isinstance(markdown, str):
        raise AdapterInputError("markdown must be a string")
    try:
        return ReportManuscript(
            markdown=markdown,
            citations=tuple(citations),
            reading_guide=(reading_guide_from_mapping(value["reading_guide"])
                           if value.get("reading_guide") is not None else None),
        )
    except ValueError as exc:
        raise AdapterInputError(str(exc)) from exc


def _report_brief(value: Mapping[str, object]) -> ReportBrief:
    _shape(
        value,
        required=frozenset({"audience", "promise", "frame", "arc", "focus"}),
    )
    return ReportBrief(
        audience=_string(value["audience"], "audience"),
        promise=_string(value["promise"], "promise"),
        frame=_string(value["frame"], "frame"),
        arc=_string(value["arc"], "arc"),
        focus=_string(value["focus"], "focus"),
    )


def _brief_repair_feedback(value: object) -> BriefRepairFeedback:
    if not isinstance(value, dict):
        raise AdapterInputError("feedback entries must be objects")
    _shape(
        value,
        required=frozenset({"problem"}),
        optional=frozenset({"location", "attribution_note"}),
    )
    return BriefRepairFeedback(
        problem=_string(value["problem"], "feedback.problem"),
        location=_optional_string(value.get("location"), "feedback.location"),
        attribution_note=_optional_string(
            value.get("attribution_note"), "feedback.attribution_note"
        ),
    )


def _brief_insufficient_feedback(
    value: Mapping[str, object],
) -> tuple[BriefRepairFeedback, ...]:
    _shape(value, required=frozenset({"feedback"}))
    raw_feedback = value["feedback"]
    if not isinstance(raw_feedback, list) or not raw_feedback:
        raise AdapterInputError("feedback must be a non-empty array")
    return tuple(_brief_repair_feedback(item) for item in raw_feedback)


def _reader_issue(value: object) -> ReaderIssue:
    if not isinstance(value, dict):
        raise AdapterInputError("blocking_issues entries must be objects")
    _shape(
        value,
        required=frozenset({"observation", "reader_effect"}),
        optional=frozenset({"location"}),
    )
    return ReaderIssue(
        observation=_string(value["observation"], "observation"),
        reader_effect=_string(value["reader_effect"], "reader_effect"),
        location=_optional_string(value.get("location"), "location"),
    )


def _blind_read(value: Mapping[str, object]) -> BlindReadResult:
    _shape(
        value,
        required=frozenset({"received_understanding", "manuscript_digest"}),
        optional=frozenset({"blocking_issues"}),
    )
    raw_issues = value.get("blocking_issues", [])
    if not isinstance(raw_issues, list):
        raise AdapterInputError("blocking_issues must be an array")
    return BlindReadResult(
        received_understanding=_string(
            value["received_understanding"], "received_understanding"
        ),
        manuscript_digest=_string(value["manuscript_digest"], "manuscript_digest"),
        blocking_issues=tuple(_reader_issue(item) for item in raw_issues),
    )


def _report_review(value: Mapping[str, object]) -> ReportReviewResult:
    _shape(
        value,
        required=frozenset(
            {
                "blind_read_digest",
                "brief_digest",
                "manuscript_digest",
                "repair_target",
            }
        ),
        optional=frozenset({"rationale"}),
    )
    raw_target = value["repair_target"]
    if raw_target is None:
        target: RepairTarget | None = None
    else:
        try:
            target = RepairTarget(_string(raw_target, "repair_target"))
        except ValueError as exc:
            raise AdapterInputError("repair_target is invalid") from exc
    # rationale is optional and may be empty (a PASS need not carry one).
    raw_rationale = value.get("rationale", "")
    if raw_rationale is None:
        raw_rationale = ""
    if not isinstance(raw_rationale, str):
        raise AdapterInputError("rationale must be a string")
    return ReportReviewResult(
        blind_read_digest=_string(value["blind_read_digest"], "blind_read_digest"),
        brief_digest=_string(value["brief_digest"], "brief_digest"),
        manuscript_digest=_string(value["manuscript_digest"], "manuscript_digest"),
        repair_target=target,
        rationale=raw_rationale,
    )


def _integrity_review(value: Mapping[str, object]) -> ResearchIntegrityReview:
    _shape(
        value,
        required=frozenset({"disposition", "issues"}),
        optional=frozenset({"revise_target"}),
    )
    try:
        disposition = IntegrityDisposition(_string(value["disposition"], "disposition"))
        raw_target = value.get("revise_target")
        target = (
            RepairTarget(_string(raw_target, "revise_target"))
            if raw_target is not None
            else None
        )
    except ValueError as exc:
        raise AdapterInputError(
            "integrity disposition or revise_target is invalid"
        ) from exc
    return ResearchIntegrityReview(
        disposition=disposition,
        issues=_strings(value["issues"], "issues"),
        revise_target=target,
    )


def _add_run_revision(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--expected-revision", required=True, type=int)


def _add_source_args(parser: argparse.ArgumentParser) -> None:
    _add_run_revision(parser)
    parser.add_argument("--paper-ref", required=True)
    parser.add_argument("--locator-kind")
    parser.add_argument("--locator-value")


def _parser() -> argparse.ArgumentParser:
    parser = JsonArgumentParser(description=__doc__)
    parser.add_argument("--workspace", default="workspace")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor")
    commands.add_parser("configure-token")

    create = commands.add_parser("create-run")
    create.add_argument("--input", required=True)

    for name in ("view", "completion-view", "delivery-view"):
        item = commands.add_parser(name)
        item.add_argument("--run-id", required=True)
        if name == "view":
            item.add_argument("--input")

    for name in ("inspect", "completion-inspect", "delivery-inspect"):
        item = commands.add_parser(name)
        _add_run_revision(item)
        item.add_argument("--refs", nargs="+", required=True)

    search = commands.add_parser("search-papers")
    _add_run_revision(search)
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=10)
    search.add_argument("--offset", type=int, default=0)
    search.add_argument("--date-from")
    search.add_argument("--date-to")

    retain = commands.add_parser("retain-papers")
    _add_run_revision(retain)
    retain.add_argument("--input", required=True)

    mutation = commands.add_parser("apply-research-mutation")
    _add_run_revision(mutation)
    mutation.add_argument("--input", required=True)

    create_assignment = commands.add_parser("create-reading-assignment")
    _add_run_revision(create_assignment)
    create_assignment.add_argument("--paper-ref", required=True)
    create_assignment.add_argument("--focus", required=True)
    create_assignment.add_argument("--context", default="")

    get_result = commands.add_parser("get-reading-result")
    get_result.add_argument("--run-id", required=True)
    get_result.add_argument("--assignment-ref", required=True)

    list_reading_work = commands.add_parser("list-reading-work")
    list_reading_work.add_argument("--run-id", required=True)
    list_reading_work.add_argument("--offset", type=int, default=0)
    list_reading_work.add_argument("--limit", type=int, default=20)

    reader_assignment = commands.add_parser("reader-get-assignment")
    reader_assignment.add_argument("--assignment-ref", required=True)

    reader_inspect = commands.add_parser("reader-inspect-source")
    reader_inspect.add_argument("--assignment-ref", required=True)

    reader_read = commands.add_parser("reader-read-source")
    reader_read.add_argument("--assignment-ref", required=True)
    reader_read.add_argument("--locator-kind")
    reader_read.add_argument("--locator-value")

    reader_submit = commands.add_parser("reader-submit-result")
    reader_submit.add_argument("--assignment-ref", required=True)
    reader_submit.add_argument("--input", required=True)

    for name in (
        "inspect-source",
        "read-source",
        "completion-read-source",
        "delivery-read-source",
    ):
        item = commands.add_parser(name)
        _add_source_args(item)

    for name in (
        "put-paper-analysis",
        "put-approach-family",
        "put-finding",
        "put-open-problem",
        "put-gap",
    ):
        item = commands.add_parser(name)
        _add_run_revision(item)
        item.add_argument("--input", required=True)

    merge = commands.add_parser("merge-approach-family")
    _add_run_revision(merge)
    merge.add_argument("--target-approach-ref", required=True)
    merge.add_argument("--source-approach-ref", required=True)

    retire_finding = commands.add_parser("retire-finding")
    _add_run_revision(retire_finding)
    retire_finding.add_argument("--finding-ref", required=True)
    retire_finding.add_argument("--reason", required=True)

    retire_problem = commands.add_parser("retire-open-problem")
    _add_run_revision(retire_problem)
    retire_problem.add_argument("--problem-ref", required=True)
    retire_problem.add_argument("--reason", required=True)

    resolve = commands.add_parser("resolve-gap")
    _add_run_revision(resolve)
    resolve.add_argument("--gap-ref", required=True)
    resolve.add_argument("--resolution", required=True)

    reopen_gap = commands.add_parser("reopen-gap")
    _add_run_revision(reopen_gap)
    reopen_gap.add_argument("--gap-ref", required=True)

    status = commands.add_parser("set-paper-status")
    _add_run_revision(status)
    status.add_argument("--paper-ref", required=True)
    status.add_argument("--status", required=True, choices=["ACTIVE", "RETIRED"])
    status.add_argument(
        "--reason",
        help="retirement_reason; required when --status RETIRED",
    )

    request = commands.add_parser("request-completion")
    _add_run_revision(request)
    request.add_argument("--rationale", required=True)

    submit = commands.add_parser("submit-completion")
    _add_run_revision(submit)
    submit.add_argument("--input", required=True)

    for name in (
        "put-report-brief",
        "put-report-manuscript",
        "submit-brief-insufficient",
        "submit-blind-review",
        "submit-reader-review",
        "submit-integrity-review",
    ):
        item = commands.add_parser(name)
        item.add_argument("--run-id", required=True)
        item.add_argument("--input", required=True)

    render = commands.add_parser("render-certified-report")
    render.add_argument("--run-id", required=True)

    reader_preview = commands.add_parser("render-reader-preview")
    reader_preview.add_argument("--run-id", required=True)

    construction_input = commands.add_parser("report-construction-input")
    construction_input.add_argument("--run-id", required=True)

    authoring_context = commands.add_parser("report-authoring-context")
    authoring_context.add_argument("--run-id", required=True)

    session_view = commands.add_parser("report-session-view")
    session_view.add_argument("--run-id", required=True)

    publish = commands.add_parser("publish-certified-report")
    _add_run_revision(publish)

    validate = commands.add_parser("validate-delivery")
    validate.add_argument("--run-id", required=True)

    for name in ("reopen-research", "reopen-delivery", "close-run"):
        item = commands.add_parser(name)
        _add_run_revision(item)

    audit = commands.add_parser("audit-history")
    audit.add_argument("--run-id", required=True)

    wiki = commands.add_parser("wiki-query")
    wiki.add_argument("--query", required=True)
    wiki.add_argument("--limit", type=int, default=10)

    commands.add_parser("wiki-projection")
    commands.add_parser("wiki-build-context")
    commands.add_parser("wiki-active-constraints")

    wiki_inspect = commands.add_parser("wiki-inspect")
    wiki_inspect.add_argument("--run-id", required=True)
    wiki_inspect.add_argument("--refs", nargs="+", required=True)

    semantic_input = commands.add_parser("wiki-semantic-validation-input")
    semantic_input.add_argument("--input", required=True)

    submit_semantic = commands.add_parser("submit-wiki-semantic-validation")
    submit_semantic.add_argument("--input", required=True)

    prepare_validation = commands.add_parser("prepare-wiki-validation")
    prepare_validation.add_argument("--input", required=True)

    publish_wiki = commands.add_parser("publish-wiki")
    publish_wiki.add_argument("--input", required=True)
    return parser


def _research_dispatch(args: argparse.Namespace, runtime: LocalV1Runtime) -> object:
    researcher = runtime.researcher
    command = args.command
    if command == "view":
        continuation = None
        if args.input:
            value = _load_input(args.input)
            _shape(
                value,
                required=frozenset({"state_revision", "section", "after"}),
            )
            try:
                section = ContextSection(_string(value["section"], "section"))
            except ValueError as exc:
                raise AdapterInputError(
                    "section is not a valid context section"
                ) from exc
            continuation = ContextContinuation(
                state_revision=_integer(value["state_revision"], "state_revision"),
                section=section,
                after=_string(value["after"], "after"),
            )
        return researcher.view(args.run_id, continuation)
    if command == "inspect":
        return researcher.inspect(args.run_id, args.expected_revision, tuple(args.refs))
    if command == "search-papers":
        return researcher.search_papers(
            args.run_id,
            args.expected_revision,
            args.query,
            limit=args.limit,
            offset=args.offset,
            date_from=args.date_from,
            date_to=args.date_to,
        )
    if command == "retain-papers":
        value = _load_input(args.input)
        raw = value.get("hits")
        nested_result = value.get("result")
        if raw is None and isinstance(nested_result, dict):
            raw = nested_result.get("hits")
        if not isinstance(raw, list):
            raise AdapterInputError("retain input must contain a hits array")
        return researcher.retain_papers(
            args.run_id, args.expected_revision, tuple(_hit(item) for item in raw)
        )
    if command == "apply-research-mutation":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset({"mutations"}),
            optional=frozenset({"reason"}),
        )
        raw_mutations = value["mutations"]
        if not isinstance(raw_mutations, list) or not raw_mutations:
            raise AdapterInputError("mutations must be a non-empty array")
        return researcher.apply_research_mutation(
            args.run_id,
            args.expected_revision,
            ResearchMutationBatch(
                puts=tuple(_research_mutation(item) for item in raw_mutations),
                reason=_optional_string(value.get("reason"), "reason"),
            ),
        )
    if command == "create-reading-assignment":
        return researcher.create_reading_assignment(
            args.run_id,
            args.expected_revision,
            args.paper_ref,
            args.focus,
            args.context,
        )
    if command == "get-reading-result":
        return researcher.get_reading_result(args.run_id, args.assignment_ref)
    if command == "list-reading-work":
        return researcher.list_reading_work(
            args.run_id, offset=args.offset, limit=args.limit
        )
    if command == "inspect-source":
        return researcher.inspect_source(
            args.run_id, args.expected_revision, args.paper_ref
        )
    if command == "read-source":
        return researcher.read_source(
            args.run_id,
            args.expected_revision,
            args.paper_ref,
            _locator_args(args),
        )
    if command == "put-paper-analysis":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset({"paper_ref", "summary", "relevance_to_run"}),
            optional=frozenset(
                {"contributions", "key_results", "limitations", "key_locators"}
            ),
        )
        return researcher.apply_research_mutation(
            args.run_id,
            args.expected_revision,
            ResearchMutationBatch(
                puts=(
                    PutPaperAnalysis(
                        paper_ref=_string(value["paper_ref"], "paper_ref"),
                        analysis=_analysis(value),
                    ),
                )
            ),
        )
    if command == "put-approach-family":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset({"name", "core_idea", "representative_paper_refs"}),
            optional=frozenset({"approach_ref"}),
        )
        return researcher.put_approach_family(
            args.run_id,
            args.expected_revision,
            name=_string(value["name"], "name"),
            core_idea=_string(value["core_idea"], "core_idea"),
            representative_paper_refs=frozenset(
                _strings(
                    value["representative_paper_refs"], "representative_paper_refs"
                )
            ),
            approach_ref=_optional_string(value.get("approach_ref"), "approach_ref"),
        )
    if command == "merge-approach-family":
        return researcher.merge_approach_family(
            args.run_id,
            args.expected_revision,
            args.target_approach_ref,
            args.source_approach_ref,
        )
    if command in {"put-finding", "put-open-problem"}:
        value = _load_input(args.input)
        ref_name = "finding_ref" if command == "put-finding" else "problem_ref"
        _shape(
            value,
            required=frozenset({"statement"}),
            optional=frozenset({"approach_refs", "sources", ref_name}),
        )
        statement = _string(value["statement"], "statement")
        approach_refs = frozenset(_optional_strings(value, "approach_refs"))
        sources = _sources(value)
        if command == "put-finding":
            return researcher.put_landscape_finding(
                args.run_id,
                args.expected_revision,
                statement=statement,
                approach_refs=approach_refs,
                sources=sources,
                finding_ref=_optional_string(value.get(ref_name), ref_name),
            )
        return researcher.put_open_problem(
            args.run_id,
            args.expected_revision,
            statement=statement,
            approach_refs=approach_refs,
            sources=sources,
            problem_ref=_optional_string(value.get(ref_name), ref_name),
        )
    if command == "retire-finding":
        return researcher.retire_landscape_finding(
            args.run_id, args.expected_revision, args.finding_ref, args.reason
        )
    if command == "retire-open-problem":
        return researcher.retire_open_problem(
            args.run_id, args.expected_revision, args.problem_ref, args.reason
        )
    if command == "put-gap":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset({"description"}),
            optional=frozenset(
                {"requirement_refs", "related_refs", "approach_refs", "gap_ref"}
            ),
        )
        return researcher.put_investigation_gap(
            args.run_id,
            args.expected_revision,
            description=_string(value["description"], "description"),
            requirement_refs=frozenset(_optional_strings(value, "requirement_refs")),
            related_refs=_related_refs(value),
            gap_ref=_optional_string(value.get("gap_ref"), "gap_ref"),
        )
    if command == "resolve-gap":
        return researcher.resolve_investigation_gap(
            args.run_id, args.expected_revision, args.gap_ref, args.resolution
        )
    if command == "reopen-gap":
        return researcher.reopen_investigation_gap(
            args.run_id, args.expected_revision, args.gap_ref
        )
    if command == "set-paper-status":
        return researcher.set_paper_research_status(
            args.run_id,
            args.expected_revision,
            args.paper_ref,
            PaperResearchStatus(args.status),
            retirement_reason=args.reason,
        )
    if command == "request-completion":
        return researcher.request_completion_check(
            args.run_id, args.expected_revision, args.rationale
        )
    raise AdapterInputError(f"unsupported researcher command: {command}")


def _completion_dispatch(args: argparse.Namespace, runtime: LocalV1Runtime) -> object:
    checker = runtime.completion_checker
    if args.command == "completion-view":
        return checker.view(args.run_id)
    if args.command == "completion-inspect":
        return checker.inspect(args.run_id, args.expected_revision, tuple(args.refs))
    if args.command == "completion-read-source":
        return checker.read_source(
            args.run_id,
            args.expected_revision,
            args.paper_ref,
            _locator_args(args),
        )
    value = _load_input(args.input)
    _shape(
        value,
        required=frozenset({"completion_check_ref", "verdict", "reasons"}),
        optional=frozenset({"blocking_gaps"}),
    )
    try:
        verdict = CompletionVerdict(_string(value["verdict"], "verdict"))
    except ValueError as exc:
        raise AdapterInputError("verdict must be PASS, CONTINUE, or UNCERTAIN") from exc
    raw_gaps = value.get("blocking_gaps", [])
    if not isinstance(raw_gaps, list):
        raise AdapterInputError("blocking_gaps must be an array")
    gaps: list[BlockingGapSpec] = []
    for raw in raw_gaps:
        if not isinstance(raw, dict):
            raise AdapterInputError("blocking_gaps entries must be objects")
        if set(raw) == {"gap_ref"}:
            gaps.append(ReopenBlockingGap(gap_ref=_string(raw["gap_ref"], "gap_ref")))
            continue
        _shape(
            raw,
            required=frozenset({"description"}),
            optional=frozenset({"requirement_refs", "related_refs", "approach_refs"}),
        )
        gaps.append(
            NewBlockingGap(
                description=_string(raw["description"], "description"),
                requirement_refs=frozenset(_optional_strings(raw, "requirement_refs")),
                related_refs=_related_refs(raw),
            )
        )
    return checker.submit_completion_check(
        args.run_id,
        args.expected_revision,
        _string(value["completion_check_ref"], "completion_check_ref"),
        verdict,
        _strings(value["reasons"], "reasons"),
        tuple(gaps),
    )


def _delivery_dispatch(args: argparse.Namespace, runtime: LocalV1Runtime) -> object:
    delivery = runtime.delivery
    certified = runtime.certified_report_delivery
    if args.command == "delivery-view":
        return delivery.view(args.run_id)
    if args.command == "delivery-inspect":
        return delivery.inspect(args.run_id, args.expected_revision, tuple(args.refs))
    if args.command == "delivery-read-source":
        return delivery.read_source(
            args.run_id,
            args.expected_revision,
            args.paper_ref,
            _locator_args(args),
        )
    if args.command == "report-construction-input":
        return certified.construction_input(args.run_id)
    if args.command == "report-authoring-context":
        return certified.authoring_context(args.run_id)
    if args.command == "report-session-view":
        return certified.session_view(args.run_id)
    if args.command == "put-report-brief":
        return certified.put_brief(args.run_id, _report_brief(_load_input(args.input)))
    if args.command == "put-report-manuscript":
        return certified.put_manuscript(
            args.run_id, _manuscript(_load_input(args.input))
        )
    if args.command == "submit-brief-insufficient":
        return certified.submit_brief_insufficient(
            args.run_id,
            _brief_insufficient_feedback(_load_input(args.input)),
        )
    if args.command == "submit-blind-review":
        return certified.submit_blind_read(
            args.run_id, _blind_read(_load_input(args.input))
        )
    if args.command == "submit-reader-review":
        return certified.submit_reader_review(
            args.run_id, _report_review(_load_input(args.input))
        )
    if args.command == "submit-integrity-review":
        return certified.submit_integrity_review(
            args.run_id, _integrity_review(_load_input(args.input))
        )
    if args.command == "render-reader-preview":
        return certified.render_reader_preview(args.run_id)
    if args.command == "render-certified-report":
        return certified.render_certified(args.run_id)
    if args.command == "publish-certified-report":
        return certified.publish_certified(args.run_id, args.expected_revision)
    if args.command == "validate-delivery":
        return delivery.validate_delivery(args.run_id)
    if args.command == "reopen-research":
        return delivery.reopen_research(args.run_id, args.expected_revision)
    if args.command == "reopen-delivery":
        return delivery.reopen_delivery(args.run_id, args.expected_revision)
    if args.command == "close-run":
        return delivery.close_run(args.run_id, args.expected_revision)
    raise AdapterInputError(f"unsupported delivery command: {args.command}")


def _wiki_provenance_ref(value: object) -> WikiProvenanceRef:
    if not isinstance(value, dict):
        raise AdapterInputError("contributing_refs entries must be objects")
    _shape(value, required=frozenset({"run_id", "research_ref"}))
    return WikiProvenanceRef(
        run_id=_string(value["run_id"], "run_id"),
        research_ref=_string(value["research_ref"], "research_ref"),
    )


def _wiki_source_run(value: object) -> WikiSourceRun:
    if not isinstance(value, dict):
        raise AdapterInputError("source_runs entries must be objects")
    _shape(value, required=frozenset({"run_id", "completion_check_ref"}))
    return WikiSourceRun(
        run_id=_string(value["run_id"], "run_id"),
        completion_check_ref=_string(
            value["completion_check_ref"], "completion_check_ref"
        ),
    )


def _wiki_page_draft(value: object) -> WikiPageDraft:
    if not isinstance(value, dict):
        raise AdapterInputError("pages entries must be objects")
    _shape(
        value,
        required=frozenset({"slug", "title", "markdown", "contributing_refs"}),
    )
    raw_refs = value["contributing_refs"]
    if not isinstance(raw_refs, list) or not raw_refs:
        raise AdapterInputError("contributing_refs must be a non-empty array")
    return WikiPageDraft(
        slug=_string(value["slug"], "slug"),
        title=_string(value["title"], "title"),
        markdown=_string(value["markdown"], "markdown"),
        contributing_refs=tuple(_wiki_provenance_ref(item) for item in raw_refs),
    )


def _wiki_area_draft(value: object) -> WikiAreaDraft:
    if not isinstance(value, dict):
        raise AdapterInputError("areas entries must be objects")
    _shape(value, required=frozenset({"slug", "title", "scope", "pages"}))
    raw_pages = value["pages"]
    if not isinstance(raw_pages, list) or not raw_pages:
        raise AdapterInputError("Area pages must be a non-empty array")
    return WikiAreaDraft(
        slug=_string(value["slug"], "slug"),
        title=_string(value["title"], "title"),
        scope=_string(value["scope"], "scope"),
        pages=tuple(_wiki_page_draft(item) for item in raw_pages),
    )


def _wiki_dispatch(args: argparse.Namespace, runtime: LocalV1Runtime) -> object:
    """Bridge semantic Area/Page synthesis to mechanical Wiki publication.

    Eligible sources are DELIVERY/CLOSED runs backed by Completion PASS.
    ``source_runs`` identifies that accepted basis by completion-check ref.
    Publication recomputes the projection and rejects any source-universe
    mismatch before validating provenance or replacing the current build.
    """
    if args.command == "wiki-projection":
        return runtime.wiki.project()
    if args.command == "wiki-build-context":
        return runtime.wiki.build_context()
    if args.command == "wiki-active-constraints":
        return runtime.wiki.active_constraints()
    if args.command == "wiki-inspect":
        return runtime.wiki.inspect(args.run_id, tuple(args.refs))
    if args.command == "wiki-semantic-validation-input":
        value = _load_input(args.input)
        _shape(value, required=frozenset({"attempt_id"}))
        attempt_id = _string(value["attempt_id"], "attempt_id")
        return runtime.wiki.semantic_validation_input(attempt_id)
    if args.command == "submit-wiki-semantic-validation":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset({"attempt_id", "issues"}),
        )
        attempt_id = _string(value["attempt_id"], "attempt_id")
        raw_issues = value["issues"]
        if not isinstance(raw_issues, list):
            raise AdapterInputError("issues must be an array")
        issues = tuple(_wiki_validation_issue(item) for item in raw_issues)
        return runtime.wiki.submit_semantic_validation(attempt_id, issues)
    if args.command == "prepare-wiki-validation":
        value = _load_input(args.input)
        _shape(value, required=frozenset({"areas"}))
        raw_areas = value["areas"]
        if not isinstance(raw_areas, list) or not raw_areas:
            raise AdapterInputError("areas must be a non-empty array")
        areas = tuple(_wiki_area_draft(item) for item in raw_areas)
        repair_of = value.get("repair_of_attempt_id")
        if repair_of is not None:
            repair_of = _string(repair_of, "repair_of_attempt_id")
        attempt_id = runtime.wiki.prepare_wiki_validation(
            areas, repair_of_attempt_id=repair_of
        )
        return {"attempt_id": attempt_id}

    value = _load_input(args.input)
    _shape(value, required=frozenset({"attempt_id"}))
    attempt_id = _string(value["attempt_id"], "attempt_id")
    return runtime.wiki.publish(attempt_id)


def _wiki_validation_issue(value: object) -> WikiValidationIssue:
    """Parse a host-supplied typed semantic issue from CLI JSON input."""

    from my_search_harness.runtime import WikiErrorCategory

    if not isinstance(value, dict):
        raise AdapterInputError("issues entries must be objects")
    _shape(
        value,
        required=frozenset(
            {"category", "observation", "contributing_refs"}
        ),
    )
    category_raw = _string(value["category"], "category")
    try:
        category = WikiErrorCategory(category_raw)
    except ValueError as exc:
        raise AdapterInputError(
            f"category must be a known WikiErrorCategory: {category_raw}"
        ) from exc
    raw_refs = value["contributing_refs"]
    if not isinstance(raw_refs, list):
        raise AdapterInputError("contributing_refs must be an array")
    return WikiValidationIssue(
        category=category,
        layer="semantic",
        observation=_string(value["observation"], "observation"),
        area_slug=value.get("area_slug"),
        page_slug=value.get("page_slug"),
        page_path=value.get("page_path"),
        contributing_refs=tuple(_wiki_provenance_ref(item) for item in raw_refs),
        build_attempt_id=value.get("build_attempt_id"),
        repair_metadata=value.get("repair_metadata"),
    )


_RESEARCH_COMMANDS = {
    "view",
    "inspect",
    "search-papers",
    "retain-papers",
    "apply-research-mutation",
    "inspect-source",
    "read-source",
    "put-paper-analysis",
    "put-approach-family",
    "merge-approach-family",
    "put-finding",
    "retire-finding",
    "put-open-problem",
    "retire-open-problem",
    "put-gap",
    "resolve-gap",
    "reopen-gap",
    "set-paper-status",
    "request-completion",
    "create-reading-assignment",
    "get-reading-result",
    "list-reading-work",
}
_READER_COMMANDS = {
    "reader-get-assignment",
    "reader-inspect-source",
    "reader-read-source",
    "reader-submit-result",
}
_COMPLETION_COMMANDS = {
    "completion-view",
    "completion-inspect",
    "completion-read-source",
    "submit-completion",
}
_DELIVERY_COMMANDS = {
    "delivery-view",
    "delivery-inspect",
    "delivery-read-source",
    "report-construction-input",
    "report-authoring-context",
    "report-session-view",
    "put-report-brief",
    "put-report-manuscript",
    "submit-brief-insufficient",
    "submit-blind-review",
    "submit-reader-review",
    "submit-integrity-review",
    "render-reader-preview",
    "render-certified-report",
    "publish-certified-report",
    "validate-delivery",
    "reopen-research",
    "reopen-delivery",
    "close-run",
}
_EXTERNAL_COMMANDS = {
    "search-papers",
    "inspect-source",
    "read-source",
    "completion-read-source",
    "delivery-read-source",
    "reader-inspect-source",
    "reader-read-source",
}
_WIKI_COMMANDS = {
    "wiki-query",
    "wiki-projection",
    "wiki-build-context",
    "wiki-active-constraints",
    "wiki-inspect",
    "wiki-semantic-validation-input",
    "submit-wiki-semantic-validation",
    "prepare-wiki-validation",
    "publish-wiki",
}


def _configure_token() -> dict[str, object]:
    """Interactively persist the DeepXiv token to user-local configuration.

    Workspace-independent: the credential is a user-level install setting, not
    part of any ResearchRun. The token is read via ``getpass`` (no echo) and is
    never accepted as a CLI argument, printed, or logged. Only a success
    message and the credential file path are returned.
    """

    import getpass

    from my_search_harness.runtime.credentials import store_deepxiv_token

    prompt = "DeepXiv token: "
    token = getpass.getpass(prompt)
    if not token or not token.strip():
        raise AdapterInputError("no token entered")
    path = store_deepxiv_token(token)
    return {
        "saved": True,
        "path": str(path),
        "message": "DeepXiv credential saved.",
    }


def _execute(
    args: argparse.Namespace,
    runtime_factory: RuntimeFactory,
) -> object:
    if args.command == "configure-token":
        return _configure_token()
    workspace = Path(args.workspace).expanduser().resolve()
    if args.command == "doctor":
        doctor_path = Path(__file__).resolve().with_name("doctor.py")
        spec = importlib.util.spec_from_file_location(
            "literature_research_skill_doctor", doctor_path
        )
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load doctor: {doctor_path}")
        doctor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(doctor)
        return doctor.run_checks(workspace, _skill_dir())
    if args.command == "create-run":
        value = _load_input(args.input)
        _shape(
            value,
            required=frozenset(
                {
                    "mission",
                    "requirements",
                    "scope",
                    "deliverable_description",
                }
            ),
            optional=frozenset({"required_artifacts"}),
        )
        raw_artifacts = _optional_strings(value, "required_artifacts")
        try:
            artifacts = frozenset(ArtifactKind(item) for item in raw_artifacts)
        except ValueError as exc:
            raise AdapterInputError(
                "required_artifacts contains an unknown kind"
            ) from exc
        runtime = runtime_factory(workspace, False)
        return runtime.researcher.create_run(
            CreateRunRequest(
                mission=_string(value["mission"], "mission"),
                requirements=_strings(value["requirements"], "requirements"),
                scope=_string(value["scope"], "scope"),
                deliverable_description=_string(
                    value["deliverable_description"], "deliverable_description"
                ),
                required_artifacts=artifacts,
            )
        )
    if args.command == "audit-history":
        return {"events": LocalAuditLog(workspace / "runs").read(args.run_id)}
    runtime = runtime_factory(workspace, args.command in _EXTERNAL_COMMANDS)
    if args.command == "wiki-query":
        return runtime.wiki.query(args.query, limit=args.limit)
    if args.command in _WIKI_COMMANDS:
        return _wiki_dispatch(args, runtime)
    if args.command in _RESEARCH_COMMANDS:
        return _research_dispatch(args, runtime)
    if args.command in _READER_COMMANDS:
        reader = runtime.deep_reader
        if args.command == "reader-get-assignment":
            return reader.get_assignment(args.assignment_ref)
        if args.command == "reader-inspect-source":
            return reader.inspect_source(args.assignment_ref)
        if args.command == "reader-read-source":
            return reader.read_source(args.assignment_ref, _locator_args(args))
        return reader.submit_result(
            args.assignment_ref,
            _deep_read_result(_load_input(args.input)),
        )
    if args.command in _COMPLETION_COMMANDS:
        return _completion_dispatch(args, runtime)
    if args.command in _DELIVERY_COMMANDS:
        return _delivery_dispatch(args, runtime)
    raise AdapterInputError(f"unsupported command: {args.command}")


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO = sys.stdout,
    stderr: TextIO = sys.stderr,
    runtime_factory: RuntimeFactory = _default_runtime_factory,
) -> int:
    command: str | None = None
    try:
        args = _parser().parse_args(argv)
        command = args.command
        result = _execute(args, runtime_factory)
        if (
            command == "doctor"
            and isinstance(result, dict)
            and result.get("healthy") is False
        ):
            _emit(
                stderr,
                {
                    "ok": False,
                    "command": command,
                    "error": {
                        "type": "DoctorCheckError",
                        "message": "one or more environment checks failed",
                    },
                    "result": result,
                },
            )
            return 1
        _emit(stdout, {"ok": True, "command": command, "result": result})
        return 0
    except Exception as exc:
        error_payload: dict[str, object] = {
            "type": exc.__class__.__name__,
            "message": _safe_message(exc),
        }
        # Provider attempt failures carry an already-sanitized failure_kind
        # and reason (the adapter's safe description, not the raw provider
        # response). Surface them so the caller can diagnose without
        # re-running the attempt. state_revision is threaded separately
        # below for any error that carries it.
        failure_kind = getattr(exc, "failure_kind", None)
        if failure_kind is not None:
            error_payload["failure_kind"] = str(failure_kind)
        reason = getattr(exc, "reason", None)
        if reason:
            error_payload["reason"] = _safe_message(reason)
        if hasattr(exc, "state_revision"):
            error_payload["state_revision"] = exc.state_revision
        _emit(
            stderr,
            {
                "ok": False,
                "command": command,
                "error": error_payload,
            },
        )
        return 2


if __name__ == "__main__":
    _reexec_skill_venv()
    raise SystemExit(main())
