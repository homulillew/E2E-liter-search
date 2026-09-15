"""Typed MCP adapter over the existing literature-research capabilities."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
import logging
import os
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar, cast

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, model_validator

from my_search_harness.domain.model import (
    ArtifactKind,
    CompletionVerdict,
    GroundedStatement,
    LiteratureSource,
    PaperAnalysis,
    PaperResearchStatus,
    PaperSource,
    SourceLocator,
    SourceRelation,
)

from .adapter_security import safe_message
from .commands import (
    BlockingGapSpec,
    CreateRunRequest,
    NewBlockingGap,
    PutApproachFamily,
    PutInvestigationGap,
    PutLandscapeFinding,
    PutOpenProblem,
    PutPaperAnalysis,
    ReopenBlockingGap,
    ResearchMutationBatch,
    ResearchPut,
    RetractApproachFamily,
    RetractLandscapeFinding,
    RetractOpenProblem,
    SetGapResolution,
    SetPaperResearchStatus,
)
from .context import ContextContinuation, ContextSection
from .credentials import resolve_deepxiv_token
from .deepxiv import DeepXivPaperSearchProvider, DeepXivSourceAccessProvider
from .local_runtime import LocalV1Runtime
from .paper_search import PaperSearchHit, PaperSearchResult
from .reading_work import DeepReadResult, PaperUnderstanding
from .reading_guide import ReadingGuide, reading_guide_from_mapping
from .reporting import (
    BlindReadResult,
    BriefRepairFeedback,
    CitationReference,
    IntegrityDisposition,
    ReaderIssue,
    RepairTarget,
    ReportBrief,
    ReportManuscript,
    ReportReviewResult,
    ResearchIntegrityReview,
)
from .source_access import ReadSourceResult
from .wiki import (
    WikiAreaDraft,
    WikiPageDraft,
    WikiProvenanceRef,
    WikiSourceRun,
)
from .wiki_error_book import WikiErrorCategory, WikiValidationIssue
from .wiki_validation import WikiValidationAttempt


logger = logging.getLogger(__name__)
_T = TypeVar("_T")
MCP_SOURCE_RESULT_MAX_CHARACTERS = 48_000


class _InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocatorInput(_InputModel):
    kind: str = Field(min_length=1)
    value: str = Field(min_length=1)

    def domain(self) -> SourceLocator:
        return SourceLocator(kind=self.kind, value=self.value)


class GroundedStatementInput(_InputModel):
    statement: str = Field(min_length=1)
    locators: list[LocatorInput] = Field(default_factory=list)

    def domain(self) -> GroundedStatement:
        return GroundedStatement(
            statement=self.statement,
            locators=tuple(locator.domain() for locator in self.locators),
        )


class LiteratureSourceInput(_InputModel):
    paper_ref: str = Field(min_length=1)
    relation: Literal["SUPPORTS", "CHALLENGES", "QUALIFIES"]
    locator: LocatorInput | None = None

    def domain(self) -> LiteratureSource:
        return LiteratureSource(
            paper_ref=self.paper_ref,
            relation=SourceRelation(self.relation),
            locator=self.locator.domain() if self.locator else None,
        )


class PaperSourceInput(_InputModel):
    title: str = Field(min_length=1)
    authors: list[str] = Field(default_factory=list)
    publication_year: int | None = None
    publication_date: str | None = None
    doi: str | None = None
    arxiv_id: str | None = None
    canonical_url: str | None = None
    other_identifiers: dict[str, str] = Field(default_factory=dict)

    def domain(self) -> PaperSource:
        return PaperSource(
            title=self.title,
            authors=tuple(self.authors),
            publication_year=self.publication_year,
            publication_date=self.publication_date,
            doi=self.doi,
            arxiv_id=self.arxiv_id,
            canonical_url=self.canonical_url,
            other_identifiers=dict(self.other_identifiers),
        )


class PaperSearchHitInput(PaperSourceInput):
    abstract: str | None = None
    provider_summary: str | None = None
    provider_score: float | None = None
    citation_count: int | None = None
    categories: list[str] = Field(default_factory=list)

    def hit(self) -> PaperSearchHit:
        source = super().domain()
        return PaperSearchHit(
            title=source.title,
            authors=source.authors,
            publication_year=source.publication_year,
            publication_date=source.publication_date,
            doi=source.doi,
            arxiv_id=source.arxiv_id,
            canonical_url=source.canonical_url,
            other_identifiers=source.other_identifiers,
            abstract=self.abstract,
            provider_summary=self.provider_summary,
            provider_score=self.provider_score,
            citation_count=self.citation_count,
            categories=tuple(self.categories),
        )


class PaperAnalysisInput(_InputModel):
    summary: str = Field(min_length=1)
    relevance_to_run: str = Field(min_length=1)
    contributions: list[GroundedStatementInput] = Field(default_factory=list)
    key_results: list[GroundedStatementInput] = Field(default_factory=list)
    limitations: list[GroundedStatementInput] = Field(default_factory=list)
    key_locators: list[LocatorInput] = Field(default_factory=list)

    def domain(self) -> PaperAnalysis:
        return PaperAnalysis(
            summary=self.summary,
            relevance_to_run=self.relevance_to_run,
            contributions=tuple(item.domain() for item in self.contributions),
            key_results=tuple(item.domain() for item in self.key_results),
            limitations=tuple(item.domain() for item in self.limitations),
            key_locators=tuple(item.domain() for item in self.key_locators),
        )


class PutPaperAnalysisInput(_InputModel):
    type: Literal["put_paper_analysis"]
    paper_ref: str
    analysis: PaperAnalysisInput


class PutApproachFamilyInput(_InputModel):
    type: Literal["put_approach_family"]
    name: str
    core_idea: str
    representative_paper_refs: list[str]
    approach_ref: str | None = None


class RetractApproachFamilyInput(_InputModel):
    type: Literal["retract_approach_family"]
    approach_ref: str


class PutLandscapeFindingInput(_InputModel):
    type: Literal["put_landscape_finding"]
    statement: str
    approach_refs: list[str] = Field(default_factory=list)
    sources: list[LiteratureSourceInput] = Field(default_factory=list)
    finding_ref: str | None = None


class RetractLandscapeFindingInput(_InputModel):
    type: Literal["retract_landscape_finding"]
    finding_ref: str


class PutOpenProblemInput(_InputModel):
    type: Literal["put_open_problem"]
    statement: str
    approach_refs: list[str] = Field(default_factory=list)
    sources: list[LiteratureSourceInput] = Field(default_factory=list)
    problem_ref: str | None = None


class RetractOpenProblemInput(_InputModel):
    type: Literal["retract_open_problem"]
    problem_ref: str


class PutInvestigationGapInput(_InputModel):
    type: Literal["put_investigation_gap"]
    description: str
    requirement_refs: list[str] = Field(default_factory=list)
    related_refs: list[str] = Field(default_factory=list)
    gap_ref: str | None = None


class SetGapResolutionInput(_InputModel):
    type: Literal["set_gap_resolution"]
    gap_ref: str
    resolution: str | None = None


class SetPaperStatusInput(_InputModel):
    type: Literal["set_paper_research_status"]
    paper_ref: str
    status: Literal["ACTIVE", "RETIRED"]
    retirement_reason: str | None = None


ResearchMutationInput = Annotated[
    PutPaperAnalysisInput
    | PutApproachFamilyInput
    | RetractApproachFamilyInput
    | PutLandscapeFindingInput
    | RetractLandscapeFindingInput
    | PutOpenProblemInput
    | RetractOpenProblemInput
    | PutInvestigationGapInput
    | SetGapResolutionInput
    | SetPaperStatusInput,
    Field(discriminator="type"),
]


class PaperUnderstandingInput(_InputModel):
    summary: str = Field(min_length=1)
    relevance_to_current_question: str = Field(min_length=1)
    contributions: list[GroundedStatementInput] = Field(default_factory=list)
    key_results: list[GroundedStatementInput] = Field(default_factory=list)
    limitations: list[GroundedStatementInput] = Field(default_factory=list)
    material_conditions: list[GroundedStatementInput] = Field(default_factory=list)


class DeepReadResultInput(_InputModel):
    paper_understanding: PaperUnderstandingInput
    answer_to_current_uncertainty: str = Field(min_length=1)
    unexpected_discoveries: list[str] = Field(default_factory=list)
    unresolved_source_limits: list[str] = Field(default_factory=list)

    def domain(self) -> DeepReadResult:
        understanding = self.paper_understanding
        return DeepReadResult(
            paper_understanding=PaperUnderstanding(
                summary=understanding.summary,
                relevance_to_current_question=(
                    understanding.relevance_to_current_question
                ),
                contributions=tuple(item.domain() for item in understanding.contributions),
                key_results=tuple(item.domain() for item in understanding.key_results),
                limitations=tuple(item.domain() for item in understanding.limitations),
                material_conditions=tuple(
                    item.domain() for item in understanding.material_conditions
                ),
            ),
            answer_to_current_uncertainty=self.answer_to_current_uncertainty,
            unexpected_discoveries=tuple(self.unexpected_discoveries),
            unresolved_source_limits=tuple(self.unresolved_source_limits),
        )


class CitationReferenceInput(_InputModel):
    citation_id: str = Field(min_length=1)
    paper_ref: str = Field(min_length=1)
    locator: LocatorInput | None = None

    def domain(self) -> CitationReference:
        return CitationReference(
            citation_id=self.citation_id,
            paper_ref=self.paper_ref,
            locator=self.locator.domain() if self.locator else None,
        )


class ReportBriefInput(_InputModel):
    audience: str = Field(min_length=1)
    promise: str = Field(min_length=1)
    frame: str = Field(min_length=1)
    arc: str = Field(min_length=1)
    focus: str = Field(min_length=1)

    def domain(self) -> ReportBrief:
        return ReportBrief(
            audience=self.audience,
            promise=self.promise,
            frame=self.frame,
            arc=self.arc,
            focus=self.focus,
        )


class GuideMilestoneInput(_InputModel):
    period: str = Field(min_length=1, description="真实时间或有依据的阶段，不补造日期。")
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1, description="这一阶段解决了什么问题，给后续工作留下什么问题。")
    citation_ids: list[str] = Field(min_length=1)


class GuideChangeInput(_InputModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1, description="跨阶段的方法变化及适用条件。")
    citation_ids: list[str] = Field(min_length=1)


class GuidePaperCardInput(_InputModel):
    citation_id: str = Field(min_length=1)
    label: str = Field(min_length=1, description="阅读链中的论文短名，沿用领域常见称呼。")
    note: str = Field(min_length=1, description="论文短评：解释方法、在路径中的作用及关键边界。")
    focus: str = Field(default="", description="有帮助时指出阅读重点。")
    details: str = Field(default="", description="默认折叠的扩展细节、公式或补充证据。理解结论必需的条件写在默认可见的 note 中。")
    code_url: str = Field(default="", description="已核实的 HTTP/HTTPS 代码地址；未知留空。")


class GuidePathInput(_InputModel):
    path_id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
    title: str = Field(min_length=1)
    logic: str = Field(min_length=1, description="先说明这条路径要解决的问题，再说明论文之间的递进关系。")
    papers: list[GuidePaperCardInput] = Field(min_length=1)


class GuideReadingStepInput(_InputModel):
    title: str = Field(min_length=1)
    purpose: str = Field(min_length=1, description="读完这一步应理解什么，以及为什么按此顺序阅读。")
    citation_ids: list[str] = Field(min_length=1, description="已出现在论文卡片中的引用，按推荐阅读顺序排列。")


class ReadingGuideInput(_InputModel):
    title: str = Field(min_length=1)
    intro: str = Field(min_length=1, description="面向读者的简短导语：主题、范围和读后能理解的问题。")
    evolution: list[GuideMilestoneInput] = Field(min_length=1)
    changes: list[GuideChangeInput] = Field(min_length=1)
    paths: list[GuidePathInput] = Field(min_length=1)
    basics: list[GuidePaperCardInput]
    reviews: list[GuidePaperCardInput]
    reading_steps: list[GuideReadingStepInput] = Field(min_length=1)

    def domain(self) -> ReadingGuide:
        return reading_guide_from_mapping(self.model_dump())


class ReportManuscriptInput(_InputModel):
    reading_guide: ReadingGuideInput
    markdown: str = Field(default="", description="留空，由 Harness 从 reading_guide 生成统一审查稿。")
    citations: list[CitationReferenceInput] = Field(default_factory=list)

    def domain(self) -> ReportManuscript:
        return ReportManuscript(
            markdown=self.markdown,
            citations=tuple(item.domain() for item in self.citations),
            reading_guide=self.reading_guide.domain(),
        )

    @model_validator(mode="after")
    def validate_guide_bindings(self) -> ReportManuscriptInput:
        self.domain()
        return self


class BriefRepairFeedbackInput(_InputModel):
    problem: str = Field(min_length=1)
    location: str | None = None
    attribution_note: str | None = None

    def domain(self) -> BriefRepairFeedback:
        return BriefRepairFeedback(
            problem=self.problem,
            location=self.location,
            attribution_note=self.attribution_note,
        )


class ReaderIssueInput(_InputModel):
    observation: str = Field(min_length=1)
    reader_effect: str = Field(min_length=1)
    location: str | None = None

    def domain(self) -> ReaderIssue:
        return ReaderIssue(
            observation=self.observation,
            reader_effect=self.reader_effect,
            location=self.location,
        )


class BlindReadResultInput(_InputModel):
    received_understanding: str = Field(min_length=1)
    manuscript_digest: str = Field(min_length=1)
    blocking_issues: list[ReaderIssueInput] = Field(default_factory=list)

    def domain(self) -> BlindReadResult:
        return BlindReadResult(
            received_understanding=self.received_understanding,
            manuscript_digest=self.manuscript_digest,
            blocking_issues=tuple(item.domain() for item in self.blocking_issues),
        )


class ReportReviewResultInput(_InputModel):
    blind_read_digest: str = Field(min_length=1)
    brief_digest: str = Field(min_length=1)
    manuscript_digest: str = Field(min_length=1)
    repair_target: Literal["MANUSCRIPT", "BRIEF"] | None
    rationale: str = ""

    def domain(self) -> ReportReviewResult:
        return ReportReviewResult(
            blind_read_digest=self.blind_read_digest,
            brief_digest=self.brief_digest,
            manuscript_digest=self.manuscript_digest,
            repair_target=(
                RepairTarget(self.repair_target) if self.repair_target else None
            ),
            rationale=self.rationale,
        )


class ResearchIntegrityReviewInput(_InputModel):
    disposition: Literal["PASS", "REVISE_DELIVERY", "REOPEN_RESEARCH"]
    issues: list[str] = Field(default_factory=list)
    revise_target: Literal["MANUSCRIPT", "BRIEF"] | None = None

    def domain(self) -> ResearchIntegrityReview:
        return ResearchIntegrityReview(
            disposition=IntegrityDisposition(self.disposition),
            issues=tuple(self.issues),
            revise_target=(
                RepairTarget(self.revise_target) if self.revise_target else None
            ),
        )


class WikiSourceRunInput(_InputModel):
    run_id: str = Field(min_length=1)
    completion_check_ref: str = Field(min_length=1)

    def domain(self) -> WikiSourceRun:
        return WikiSourceRun(
            run_id=self.run_id,
            completion_check_ref=self.completion_check_ref,
        )


class WikiProvenanceRefInput(_InputModel):
    run_id: str = Field(min_length=1)
    research_ref: str = Field(min_length=1)

    def domain(self) -> WikiProvenanceRef:
        return WikiProvenanceRef(
            run_id=self.run_id,
            research_ref=self.research_ref,
        )


class WikiPageDraftInput(_InputModel):
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    markdown: str = Field(min_length=1)
    contributing_refs: list[WikiProvenanceRefInput]

    def domain(self) -> WikiPageDraft:
        return WikiPageDraft(
            slug=self.slug,
            title=self.title,
            markdown=self.markdown,
            contributing_refs=tuple(
                item.domain() for item in self.contributing_refs
            ),
        )


class WikiAreaDraftInput(_InputModel):
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    scope: str = Field(min_length=1)
    pages: list[WikiPageDraftInput] = Field(min_length=1)

    def domain(self) -> WikiAreaDraft:
        return WikiAreaDraft(
            slug=self.slug,
            title=self.title,
            scope=self.scope,
            pages=tuple(item.domain() for item in self.pages),
        )


class WikiSemanticIssueInput(_InputModel):
    """A host-supplied typed semantic validation issue (§17, §20)."""

    category: str = Field(min_length=1)
    observation: str = Field(min_length=1)
    contributing_refs: list[WikiProvenanceRefInput] = Field(min_length=1)
    area_slug: str | None = None
    page_slug: str | None = None
    page_path: str | None = None

    def domain(self) -> WikiValidationIssue:
        return WikiValidationIssue(
            category=WikiErrorCategory(self.category),
            layer="semantic",
            observation=self.observation,
            area_slug=self.area_slug,
            page_slug=self.page_slug,
            page_path=self.page_path,
            contributing_refs=tuple(
                item.domain() for item in self.contributing_refs
            ),
        )


class NewBlockingGapInput(_InputModel):
    type: Literal["new"]
    description: str
    requirement_refs: list[str] = Field(default_factory=list)
    related_refs: list[str] = Field(default_factory=list)


class ReopenBlockingGapInput(_InputModel):
    type: Literal["reopen"]
    gap_ref: str


BlockingGapInput = Annotated[
    NewBlockingGapInput | ReopenBlockingGapInput,
    Field(discriminator="type"),
]


class ContinuationInput(_InputModel):
    state_revision: int = Field(ge=1)
    section: Literal[
        "approach_families", "findings", "open_problems", "open_gaps", "papers"
    ]
    after: str


def _mutation(value: ResearchMutationInput) -> ResearchPut:
    if isinstance(value, PutPaperAnalysisInput):
        return PutPaperAnalysis(paper_ref=value.paper_ref, analysis=value.analysis.domain())
    if isinstance(value, PutApproachFamilyInput):
        return PutApproachFamily(
            name=value.name,
            core_idea=value.core_idea,
            representative_paper_refs=frozenset(value.representative_paper_refs),
            approach_ref=value.approach_ref,
        )
    if isinstance(value, RetractApproachFamilyInput):
        return RetractApproachFamily(approach_ref=value.approach_ref)
    if isinstance(value, PutLandscapeFindingInput):
        return PutLandscapeFinding(
            statement=value.statement,
            approach_refs=frozenset(value.approach_refs),
            sources=frozenset(item.domain() for item in value.sources),
            finding_ref=value.finding_ref,
        )
    if isinstance(value, RetractLandscapeFindingInput):
        return RetractLandscapeFinding(finding_ref=value.finding_ref)
    if isinstance(value, PutOpenProblemInput):
        return PutOpenProblem(
            statement=value.statement,
            approach_refs=frozenset(value.approach_refs),
            sources=frozenset(item.domain() for item in value.sources),
            problem_ref=value.problem_ref,
        )
    if isinstance(value, RetractOpenProblemInput):
        return RetractOpenProblem(problem_ref=value.problem_ref)
    if isinstance(value, PutInvestigationGapInput):
        return PutInvestigationGap(
            description=value.description,
            requirement_refs=frozenset(value.requirement_refs),
            related_refs=frozenset(value.related_refs),
            gap_ref=value.gap_ref,
        )
    if isinstance(value, SetGapResolutionInput):
        return SetGapResolution(gap_ref=value.gap_ref, resolution=value.resolution)
    if isinstance(value, SetPaperStatusInput):
        return SetPaperResearchStatus(
            paper_ref=value.paper_ref,
            status=PaperResearchStatus(value.status),
            retirement_reason=value.retirement_reason,
        )
    raise TypeError("unsupported research mutation input")


def _jsonable(value: object) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: _jsonable(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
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
    if isinstance(value, (tuple, list)):
        return [_jsonable(item) for item in value]
    return value


def _invoke(operation: Callable[[], _T]) -> _T:
    try:
        return operation()
    except (ValueError, RuntimeError) as exc:
        raise ToolError(
            f"{exc.__class__.__name__}: {safe_message(exc)}"
        ) from None


def _search_payload(result: PaperSearchResult) -> dict[str, Any]:
    return {
        "observed_revision": result.observed_revision,
        "total_count": result.total_count,
        "hits": _jsonable(result.hits),
    }


def _read_payload(result: ReadSourceResult, max_source_characters: int) -> dict[str, Any]:
    content = result.source_content.content
    if len(content) > max_source_characters:
        raise ToolError(
            "source result exceeds the MCP output bound; choose a narrower locator"
        )
    return {
        "observed_revision": result.observed_revision,
        "source_content": _jsonable(result.source_content),
    }


def create_mcp_server(
    runtime: LocalV1Runtime,
    *,
    max_source_characters: int = MCP_SOURCE_RESULT_MAX_CHARACTERS,
) -> MCPServer:
    """Create one role-scoped MCP tool surface over a composed runtime."""

    if max_source_characters < 1:
        raise ValueError("max_source_characters must be positive")
    server = MCPServer("literature_research")
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    operational = ToolAnnotations(read_only_hint=False, open_world_hint=True)
    semantic_write = ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=False,
    )
    source_result_meta = {
        "anthropic/maxResultSizeChars": max_source_characters,
    }

    @server.tool(name="research_create_run", annotations=semantic_write)
    def research_create_run(
        mission: str,
        requirements: list[str],
        scope: str,
        deliverable_description: str,
        required_artifacts: list[Literal["REPORT"]] | None = None,
    ) -> dict[str, Any]:
        """Create an authoritative research run."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.create_run(
                    CreateRunRequest(
                        mission=mission,
                        requirements=tuple(requirements),
                        scope=scope,
                        deliverable_description=deliverable_description,
                        required_artifacts=frozenset(
                            ArtifactKind(item) for item in (required_artifacts or [])
                        ),
                    )
                )
            )
        )

    @server.tool(name="research_view", annotations=read_only)
    def research_view(
        run_id: str,
        continuation: ContinuationInput | None = None,
    ) -> dict[str, Any]:
        """View bounded authoritative Research State plus live usage."""

        domain_continuation = (
            ContextContinuation(
                state_revision=continuation.state_revision,
                section=ContextSection(continuation.section),
                after=continuation.after,
            )
            if continuation
            else None
        )
        return _jsonable(
            _invoke(lambda: runtime.researcher.view(run_id, domain_continuation))
        )

    @server.tool(name="research_inspect", annotations=read_only)
    def research_inspect(
        run_id: str,
        basis_revision: int,
        refs: list[str],
    ) -> dict[str, Any]:
        """Inspect selected stable references at one semantic revision."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.inspect(
                    run_id, basis_revision, tuple(refs)
                )
            )
        )

    @server.tool(name="research_audit_history", annotations=read_only)
    def research_audit_history(
        run_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Read bounded operational history for resume diagnostics, never evidence."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.audit_history(
                    run_id, limit=limit, offset=offset
                )
            )
        )

    @server.tool(name="orchestrator_run_status", annotations=read_only)
    def orchestrator_run_status(run_id: str) -> dict[str, Any]:
        """Return only cross-lifecycle routing metadata for Main recovery."""

        return _jsonable(_invoke(lambda: runtime.run_orchestrator.status(run_id)))

    @server.tool(name="research_search_papers", annotations=operational)
    def research_search_papers(
        run_id: str,
        query: str,
        basis_revision: int | None = None,
        limit: int = 10,
        offset: int = 0,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        """Search the provider without mutating semantic Research State."""

        result = _invoke(
            lambda: runtime.researcher.search_papers(
                run_id,
                basis_revision,
                query,
                limit=limit,
                offset=offset,
                date_from=date_from,
                date_to=date_to,
            )
        )
        return _search_payload(result)

    @server.tool(name="research_retain_papers", annotations=semantic_write)
    def research_retain_papers(
        run_id: str,
        expected_revision: int,
        hits: list[PaperSearchHitInput],
    ) -> dict[str, Any]:
        """Commit selected ephemeral search hits into the retained corpus."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.retain_papers(
                    run_id,
                    expected_revision,
                    tuple(hit.hit() for hit in hits),
                )
            )
        )

    @server.tool(name="research_inspect_source", annotations=operational)
    def research_inspect_source(
        run_id: str,
        paper_ref: str,
        basis_revision: int | None = None,
    ) -> dict[str, Any]:
        """Inspect primary-source navigation without mutating Research State."""

        result = _invoke(
            lambda: runtime.researcher.inspect_source(
                run_id, basis_revision, paper_ref
            )
        )
        return {
            "observed_revision": result.observed_revision,
            "outline": _jsonable(result.outline),
        }

    @server.tool(
        name="research_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def research_read_source(
        run_id: str,
        paper_ref: str,
        locator: LocatorInput | None = None,
        basis_revision: int | None = None,
    ) -> dict[str, Any]:
        """Read a targeted primary-source section without mutating State."""

        result = _invoke(
            lambda: runtime.researcher.read_source(
                run_id,
                basis_revision,
                paper_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(name="research_create_reading_assignment", annotations=operational)
    def research_create_reading_assignment(
        run_id: str,
        paper_ref: str,
        basis_revision: int,
        focus: str,
        context: str = "",
    ) -> dict[str, Any]:
        """Create an immutable paper-local Deep Reader assignment."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.create_reading_assignment(
                    run_id, basis_revision, paper_ref, focus, context
                )
            )
        )

    @server.tool(name="research_get_reading_result", annotations=read_only)
    def research_get_reading_result(
        run_id: str,
        assignment_ref: str,
    ) -> dict[str, Any]:
        """Read one persisted paper-local work product for synthesis."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.get_reading_result(
                    run_id, assignment_ref
                )
            )
        )

    @server.tool(name="research_list_reading_work", annotations=read_only)
    def research_list_reading_work(
        run_id: str,
        offset: int = 0,
        limit: int = 20,
    ) -> dict[str, Any]:
        """List this run's persisted reading work in bounded resume pages.

        Read-only recovery projection: enumerate persisted Deep Reader
        assignments (and whether each already carries a result) so a
        resumed Main can reuse completed or pending work instead of
        rebuilding reading waves from scratch. The full result stays
        behind ``research_get_reading_result``; listing never advances
        the semantic state revision.
        """

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.list_reading_work(
                    run_id, offset=offset, limit=limit
                )
            )
        )

    @server.tool(name="research_apply_mutation", annotations=semantic_write)
    def research_apply_mutation(
        run_id: str,
        expected_revision: int,
        mutations: list[ResearchMutationInput],
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Commit one batch of accepted global research cognition."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.apply_research_mutation(
                    run_id,
                    expected_revision,
                    ResearchMutationBatch(
                        puts=tuple(_mutation(item) for item in mutations),
                        reason=reason,
                    ),
                )
            )
        )

    @server.tool(name="research_reconcile_paper_identity", annotations=semantic_write)
    def research_reconcile_paper_identity(
        run_id: str,
        expected_revision: int,
        primary_paper_ref: str,
        source: PaperSourceInput,
        duplicate_paper_ref: str | None = None,
        reconciled_analysis: PaperAnalysisInput | None = None,
    ) -> dict[str, Any]:
        """Reconcile authoritative paper identity with optional duplicate merge."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.reconcile_paper_identity(
                    run_id,
                    expected_revision,
                    primary_paper_ref,
                    source.domain(),
                    duplicate_paper_ref=duplicate_paper_ref,
                    reconciled_analysis=(
                        reconciled_analysis.domain() if reconciled_analysis else None
                    ),
                )
            )
        )

    @server.tool(name="research_request_completion", annotations=semantic_write)
    def research_request_completion(
        run_id: str,
        expected_revision: int,
        requester_rationale: str,
    ) -> dict[str, Any]:
        """Request an independent completion check."""

        return _jsonable(
            _invoke(
                lambda: runtime.researcher.request_completion_check(
                    run_id, expected_revision, requester_rationale
                )
            )
        )

    @server.tool(name="reader_get_assignment", annotations=read_only)
    def reader_get_assignment(assignment_ref: str) -> dict[str, Any]:
        """Load the exact immutable paper-local assignment."""

        return _jsonable(
            _invoke(lambda: runtime.deep_reader.get_assignment(assignment_ref))
        )

    @server.tool(name="reader_inspect_source", annotations=operational)
    def reader_inspect_source(assignment_ref: str) -> dict[str, Any]:
        """Inspect only the primary source bound to this assignment."""

        result = _invoke(
            lambda: runtime.deep_reader.inspect_source(assignment_ref)
        )
        return {
            "observed_revision": result.observed_revision,
            "outline": _jsonable(result.outline),
        }

    @server.tool(
        name="reader_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def reader_read_source(
        assignment_ref: str,
        locator: LocatorInput | None = None,
    ) -> dict[str, Any]:
        """Read only the assigned paper's targeted primary-source section."""

        result = _invoke(
            lambda: runtime.deep_reader.read_source(
                assignment_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(
        name="reader_submit_result",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=False,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    def reader_submit_result(
        assignment_ref: str,
        result: DeepReadResultInput,
    ) -> dict[str, Any]:
        """Idempotently submit the assignment's write-once result."""

        return _jsonable(
            _invoke(
                lambda: runtime.deep_reader.submit_result(
                    assignment_ref, result.domain()
                )
            )
        )

    @server.tool(name="completion_view", annotations=read_only)
    def completion_view(run_id: str) -> dict[str, Any]:
        """View the independent Completion Checker projection."""

        return _jsonable(_invoke(lambda: runtime.completion_checker.view(run_id)))

    @server.tool(name="completion_inspect", annotations=read_only)
    def completion_inspect(
        run_id: str,
        basis_revision: int,
        refs: list[str],
    ) -> dict[str, Any]:
        """Inspect selected State references during completion review."""

        return _jsonable(
            _invoke(
                lambda: runtime.completion_checker.inspect(
                    run_id, basis_revision, tuple(refs)
                )
            )
        )

    @server.tool(
        name="completion_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def completion_read_source(
        run_id: str,
        paper_ref: str,
        locator: LocatorInput | None = None,
        basis_revision: int | None = None,
    ) -> dict[str, Any]:
        """Read primary evidence during completion review."""

        result = _invoke(
            lambda: runtime.completion_checker.read_source(
                run_id,
                basis_revision if basis_revision is not None else runtime.completion_checker.view(run_id).state_revision,
                paper_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(name="completion_submit", annotations=semantic_write)
    def completion_submit(
        run_id: str,
        expected_revision: int,
        completion_check_ref: str,
        verdict: Literal["PASS", "CONTINUE", "UNCERTAIN"],
        reasons: list[str],
        blocking_gaps: list[BlockingGapInput] | None = None,
    ) -> dict[str, Any]:
        """Submit the independent completion verdict."""

        gaps: tuple[BlockingGapSpec, ...] = tuple(
            NewBlockingGap(
                description=item.description,
                requirement_refs=frozenset(item.requirement_refs),
                related_refs=frozenset(item.related_refs),
            )
            if isinstance(item, NewBlockingGapInput)
            else ReopenBlockingGap(gap_ref=item.gap_ref)
            for item in (blocking_gaps or [])
        )
        return _jsonable(
            _invoke(
                lambda: runtime.completion_checker.submit_completion_check(
                    run_id,
                    expected_revision,
                    completion_check_ref,
                    CompletionVerdict(verdict),
                    tuple(reasons),
                    gaps,
                )
            )
        )

    # Role-scoped Delivery surface.  Each handler delegates to exactly one
    # role Capability; the compatibility aliases below reuse the same façades.

    @server.tool(name="constructor_get_input", annotations=read_only)
    def constructor_get_input(run_id: str) -> dict[str, Any]:
        return _jsonable(_invoke(lambda: runtime.report_constructor.get_input(run_id)))

    @server.tool(name="constructor_inspect", annotations=read_only)
    def constructor_inspect(
        run_id: str, basis_revision: int, refs: list[str]
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_constructor.inspect(
                    run_id, basis_revision, tuple(refs)
                )
            )
        )

    @server.tool(
        name="constructor_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def constructor_read_source(
        run_id: str,
        paper_ref: str,
        basis_revision: int,
        locator: LocatorInput | None = None,
    ) -> dict[str, Any]:
        result = _invoke(
            lambda: runtime.report_constructor.read_source(
                run_id,
                basis_revision,
                paper_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(name="constructor_submit_brief", annotations=operational)
    def constructor_submit_brief(
        run_id: str,
        input_digest: str,
        brief: ReportBriefInput,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_constructor.submit_brief(
                    run_id, input_digest, brief.domain()
                )
            )
        )

    @server.tool(name="constructor_request_research_reopen", annotations=operational)
    def constructor_request_research_reopen(
        run_id: str,
        input_digest: str,
        rationale: str,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_constructor.request_research_reopen(
                    run_id, input_digest, rationale
                )
            )
        )

    @server.tool(name="authoring_get_input", annotations=read_only)
    def authoring_get_input(run_id: str) -> dict[str, Any]:
        return _jsonable(_invoke(lambda: runtime.report_authoring.get_input(run_id)))

    @server.tool(name="authoring_inspect", annotations=read_only)
    def authoring_inspect(
        run_id: str, basis_revision: int, refs: list[str]
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_authoring.inspect(
                    run_id, basis_revision, tuple(refs)
                )
            )
        )

    @server.tool(
        name="authoring_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def authoring_read_source(
        run_id: str,
        paper_ref: str,
        basis_revision: int,
        locator: LocatorInput | None = None,
    ) -> dict[str, Any]:
        result = _invoke(
            lambda: runtime.report_authoring.read_source(
                run_id,
                basis_revision,
                paper_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(name="authoring_submit_manuscript", annotations=operational)
    def authoring_submit_manuscript(
        run_id: str,
        input_digest: str,
        manuscript: ReportManuscriptInput,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_authoring.submit_manuscript(
                    run_id, input_digest, manuscript.domain()
                )
            )
        )

    @server.tool(name="authoring_submit_brief_insufficient", annotations=operational)
    def authoring_submit_brief_insufficient(
        run_id: str,
        input_digest: str,
        feedback: list[BriefRepairFeedbackInput],
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.report_authoring.submit_brief_insufficient(
                    run_id,
                    input_digest,
                    tuple(item.domain() for item in feedback),
                )
            )
        )

    @server.tool(name="blind_reader_get_input", annotations=read_only)
    def blind_reader_get_input(run_id: str) -> dict[str, Any]:
        return _jsonable(_invoke(lambda: runtime.blind_reader.get_input(run_id)))

    @server.tool(name="blind_reader_submit", annotations=operational)
    def blind_reader_submit(
        run_id: str,
        input_digest: str,
        blind_read: BlindReadResultInput,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.blind_reader.submit(
                    run_id, input_digest, blind_read.domain()
                )
            )
        )

    @server.tool(name="brief_check_get_input", annotations=read_only)
    def brief_check_get_input(run_id: str) -> dict[str, Any]:
        return _jsonable(
            _invoke(lambda: runtime.brief_check_reader.get_input(run_id))
        )

    @server.tool(name="brief_check_submit", annotations=operational)
    def brief_check_submit(
        run_id: str,
        input_digest: str,
        review: ReportReviewResultInput,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.brief_check_reader.submit(
                    run_id, input_digest, review.domain()
                )
            )
        )

    @server.tool(name="integrity_get_input", annotations=read_only)
    def integrity_get_input(run_id: str) -> dict[str, Any]:
        return _jsonable(_invoke(lambda: runtime.integrity_reviewer.get_input(run_id)))

    @server.tool(name="integrity_inspect", annotations=read_only)
    def integrity_inspect(
        run_id: str, basis_revision: int, refs: list[str]
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.integrity_reviewer.inspect(
                    run_id, basis_revision, tuple(refs)
                )
            )
        )

    @server.tool(
        name="integrity_read_source",
        annotations=operational,
        meta=source_result_meta,
    )
    def integrity_read_source(
        run_id: str,
        paper_ref: str,
        basis_revision: int,
        locator: LocatorInput | None = None,
    ) -> dict[str, Any]:
        result = _invoke(
            lambda: runtime.integrity_reviewer.read_source(
                run_id,
                basis_revision,
                paper_ref,
                locator.domain() if locator else None,
            )
        )
        return _read_payload(result, max_source_characters)

    @server.tool(name="integrity_submit", annotations=operational)
    def integrity_submit(
        run_id: str,
        input_digest: str,
        review: ResearchIntegrityReviewInput,
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.integrity_reviewer.submit(
                    run_id, input_digest, review.domain()
                )
            )
        )

    @server.tool(name="delivery_orchestrator_status", annotations=read_only)
    def delivery_orchestrator_status(run_id: str) -> dict[str, Any]:
        return _jsonable(
            _invoke(lambda: runtime.delivery_orchestrator.status(run_id))
        )

    @server.tool(name="delivery_orchestrator_reopen_research", annotations=semantic_write)
    def delivery_orchestrator_reopen_research(
        run_id: str, expected_revision: int
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.delivery_orchestrator.reopen_research(
                    run_id, expected_revision
                )
            )
        )

    @server.tool(name="delivery_orchestrator_render_certified", annotations=operational)
    def delivery_orchestrator_render_certified(run_id: str) -> dict[str, Any]:
        return _jsonable(
            _invoke(lambda: runtime.delivery_orchestrator.render_certified(run_id))
        )

    @server.tool(name="delivery_orchestrator_publish_certified", annotations=semantic_write)
    def delivery_orchestrator_publish_certified(
        run_id: str, expected_revision: int
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.delivery_orchestrator.publish_certified(
                    run_id, expected_revision
                )
            )
        )

    @server.tool(name="delivery_orchestrator_validate", annotations=read_only)
    def delivery_orchestrator_validate(run_id: str) -> dict[str, Any]:
        return _jsonable(
            _invoke(lambda: runtime.delivery_orchestrator.validate(run_id))
        )

    @server.tool(name="delivery_orchestrator_close", annotations=semantic_write)
    def delivery_orchestrator_close(
        run_id: str, expected_revision: int
    ) -> dict[str, Any]:
        return _jsonable(
            _invoke(
                lambda: runtime.delivery_orchestrator.close(
                    run_id, expected_revision
                )
            )
        )

    @server.tool(name="wiki_query", annotations=read_only)
    def wiki_query(query: str, limit: int = 10) -> dict[str, Any]:
        """Query the currently published local Wiki."""

        return _jsonable(_invoke(lambda: runtime.wiki.query(query, limit=limit)))

    @server.tool(name="wiki_projection", annotations=read_only)
    def wiki_projection() -> dict[str, Any]:
        """Project all currently accepted Research bases for Wiki construction."""

        return _jsonable(_invoke(runtime.wiki.project))

    @server.tool(name="wiki_inspect", annotations=read_only)
    def wiki_inspect(run_id: str, refs: list[str]) -> dict[str, Any]:
        """Inspect selected accepted references for Wiki authoring."""

        return _jsonable(
            _invoke(lambda: runtime.wiki.inspect(run_id, tuple(refs)))
        )

    @server.tool(name="publish_wiki", annotations=semantic_write)
    def publish_wiki(attempt_id: str) -> dict[str, Any]:
        """Publish the certified wiki build from a CLEAN validation attempt."""

        return _jsonable(
            _invoke(lambda: runtime.wiki.publish(attempt_id))
        )

    @server.tool(name="wiki_build_context", annotations=read_only)
    def wiki_build_context() -> dict[str, Any]:
        """Project accepted cognition + active Error Book constraints for the next build."""

        return _jsonable(_invoke(runtime.wiki.build_context))

    @server.tool(name="wiki_active_constraints", annotations=read_only)
    def wiki_active_constraints() -> dict[str, Any]:
        """Return OPEN Error Book constraints only (protocol guards)."""

        return _jsonable(_invoke(runtime.wiki.active_constraints))

    @server.tool(name="prepare_wiki_validation", annotations=semantic_write)
    def prepare_wiki_validation(
        areas: list[WikiAreaDraftInput],
        repair_of_attempt_id: str | None = None,
    ) -> dict[str, Any]:
        """Mint a persistent validation attempt binding the exact draft (§5-§6).

        Return ``attempt_id``, persisted ``status``, and bounded
        ``structural_error_categories`` so the Builder can repair or hand off
        to Main without calling Validator-only tools. No draft or Error Book
        observations are returned. Only PENDING_SEMANTIC is ready for validation.
        """

        def prepare() -> dict[str, Any]:
            attempt_id = runtime.wiki.prepare_wiki_validation(
                tuple(item.domain() for item in areas),
                repair_of_attempt_id=repair_of_attempt_id,
            )
            attempt = cast(WikiValidationAttempt, runtime.wiki.validation_attempt(attempt_id))
            return {
                "attempt_id": attempt_id,
                "status": attempt.status.value,
                "structural_error_categories": sorted(
                    {sample.category for sample in attempt.recorded_error_samples}
                ),
            }

        return _invoke(prepare)

    @server.tool(name="wiki_semantic_validation_input", annotations=read_only)
    def wiki_semantic_validation_input(attempt_id: str) -> dict[str, Any]:
        """Return provenance-bounded per-page context for semantic validation."""

        return _jsonable(
            _invoke(
                lambda: runtime.wiki.semantic_validation_input(attempt_id)
            )
        )

    @server.tool(name="submit_wiki_semantic_validation", annotations=semantic_write)
    def submit_wiki_semantic_validation(
        attempt_id: str,
        issues: list[WikiSemanticIssueInput],
    ) -> dict[str, Any]:
        """Submit typed semantic validation issues (or clean) for a Wiki draft."""

        return _jsonable(
            _invoke(
                lambda: runtime.wiki.submit_semantic_validation(
                    attempt_id,
                    tuple(item.domain() for item in issues),
                )
            )
        )

    return server


def workspace_from_environment() -> Path:
    """Resolve the one workspace bound to this MCP server process."""

    configured = os.environ.get("LITERATURE_RESEARCH_WORKSPACE")
    if configured:
        return Path(configured).expanduser().resolve()
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if project:
        return (Path(project).expanduser().resolve() / "workspace")
    return (Path.cwd() / "workspace").resolve()


def runtime_from_environment(workspace: str | Path) -> LocalV1Runtime:
    """Build providers only when a credential is available, keeping startup local."""

    token = resolve_deepxiv_token()
    if token and not os.environ.get("DEEPXIV_TOKEN", "").strip():
        os.environ["DEEPXIV_TOKEN"] = token
    provider_concurrency_text = os.environ.get(
        "LITERATURE_RESEARCH_PROVIDER_CONCURRENCY", "4"
    )
    try:
        provider_concurrency = int(provider_concurrency_text)
    except ValueError as exc:
        raise ValueError(
            "LITERATURE_RESEARCH_PROVIDER_CONCURRENCY must be an integer"
        ) from exc
    has_token = bool(os.environ.get("DEEPXIV_TOKEN", "").strip())
    return LocalV1Runtime(
        workspace,
        paper_search_provider=(
            DeepXivPaperSearchProvider.from_env() if has_token else None
        ),
        source_access_provider=(
            DeepXivSourceAccessProvider.from_env() if has_token else None
        ),
        provider_concurrency=provider_concurrency,
    )


def main() -> None:
    """Run the project-scoped stdio server; stdout remains protocol-only."""

    workspace = workspace_from_environment()
    max_characters_text = os.environ.get(
        "LITERATURE_RESEARCH_MCP_MAX_SOURCE_CHARACTERS", "48000"
    )
    try:
        max_characters = int(max_characters_text)
    except ValueError as exc:
        raise ValueError(
            "LITERATURE_RESEARCH_MCP_MAX_SOURCE_CHARACTERS must be an integer"
        ) from exc
    logger.info("starting literature_research MCP for workspace %s", workspace)
    create_mcp_server(
        runtime_from_environment(workspace),
        max_source_characters=max_characters,
    ).run()
