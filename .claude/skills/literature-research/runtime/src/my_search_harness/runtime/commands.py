"""Typed command façade for the core research loop."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from typing import TypeAlias

from my_search_harness.domain.model import (
    ApproachFamily,
    ArtifactKind,
    CompletionCheck,
    CompletionPassBasis,
    CompletionVerdict,
    ContractRevision,
    Deliverable,
    InvestigationGap,
    LandscapeFinding,
    LifecycleMode,
    LiteratureSource,
    OpenProblem,
    Paper,
    PaperAnalysis,
    PaperResearchStatus,
    PaperSource,
    PartialAuthorizationBasis,
    ResearchContract,
    ResearchRequirement,
    ResearchRun,
    VersionedResearchContract,
    new_approach_family_ref,
    new_finding_ref,
    new_gap_ref,
    new_open_problem_ref,
    utc_now,
)
from my_search_harness.domain.paper_identity import (
    PaperIdentityKey,
    normalize_arxiv_id,
    normalize_doi,
    paper_identity_keys,
)
from my_search_harness.domain.validation import DomainValidationError

from .paper_search import PaperSearchHit
from .persistence import JsonResearchRunRepository, RevisionConflictError
from .audit import AuditEvent, AuditScalar, AuditSink, append_audit


class CommandRejectedError(RuntimeError):
    """A command is invalid for the current authoritative state."""


class CompletionSubmissionConflictError(RuntimeError):
    """A retry conflicts with an already completed CompletionCheck."""


@dataclass(slots=True, frozen=True, kw_only=True)
class CreateRunRequest:
    mission: str
    requirements: tuple[str, ...]
    scope: str
    deliverable_description: str
    required_artifacts: frozenset[ArtifactKind] = field(default_factory=frozenset)


@dataclass(slots=True, frozen=True, kw_only=True)
class CreateRunResult:
    run_id: str
    state_revision: int
    requirement_refs: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class RetainPapersResult:
    state_revision: int
    paper_refs: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class PutPaperAnalysis:
    paper_ref: str
    analysis: PaperAnalysis


@dataclass(slots=True, frozen=True, kw_only=True)
class PutLandscapeFinding:
    statement: str
    approach_refs: frozenset[str] = field(default_factory=frozenset)
    sources: frozenset[LiteratureSource] = field(default_factory=frozenset)
    finding_ref: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class PutApproachFamily:
    name: str
    core_idea: str
    representative_paper_refs: frozenset[str]
    approach_ref: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class RetractApproachFamily:
    approach_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class RetractLandscapeFinding:
    finding_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class PutOpenProblem:
    statement: str
    approach_refs: frozenset[str] = field(default_factory=frozenset)
    sources: frozenset[LiteratureSource] = field(default_factory=frozenset)
    problem_ref: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class RetractOpenProblem:
    problem_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class PutInvestigationGap:
    description: str
    requirement_refs: frozenset[str] = field(default_factory=frozenset)
    related_refs: frozenset[str] = field(default_factory=frozenset)
    gap_ref: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class SetGapResolution:
    gap_ref: str
    resolution: str | None


@dataclass(slots=True, frozen=True, kw_only=True)
class SetPaperResearchStatus:
    paper_ref: str
    status: PaperResearchStatus
    retirement_reason: str | None = None


ResearchPut: TypeAlias = (
    PutPaperAnalysis
    | PutApproachFamily
    | RetractApproachFamily
    | PutLandscapeFinding
    | RetractLandscapeFinding
    | PutOpenProblem
    | RetractOpenProblem
    | PutInvestigationGap
    | SetGapResolution
    | SetPaperResearchStatus
)


@dataclass(slots=True, frozen=True, kw_only=True)
class ResearchMutationBatch:
    puts: tuple[ResearchPut, ...]
    reason: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class ResearchMutationResult:
    state_revision: int
    finding_refs: tuple[str, ...]
    created_refs: Mapping[str, str] = field(default_factory=dict)


@dataclass(slots=True, frozen=True, kw_only=True)
class RequestCompletionCheckResult:
    state_revision: int
    completion_check_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class NewBlockingGap:
    description: str
    requirement_refs: frozenset[str] = field(default_factory=frozenset)
    related_refs: frozenset[str] = field(default_factory=frozenset)


@dataclass(slots=True, frozen=True, kw_only=True)
class ReopenBlockingGap:
    gap_ref: str


BlockingGapSpec: TypeAlias = NewBlockingGap | ReopenBlockingGap


@dataclass(slots=True, frozen=True, kw_only=True)
class CompletionSubmissionResult:
    state_revision: int
    completion_check_ref: str
    verdict: CompletionVerdict
    reasons: tuple[str, ...]
    blocking_gap_refs: frozenset[str]


@dataclass(slots=True, frozen=True, kw_only=True)
class DomainMutationResult:
    """Result shared by one-revision semantic domain commands."""

    state_revision: int


@dataclass(slots=True, frozen=True, kw_only=True)
class PaperReconciliationResult(DomainMutationResult):
    paper_ref: str
    removed_paper_ref: str | None


@dataclass(slots=True, frozen=True, kw_only=True)
class EntityMutationResult(DomainMutationResult):
    entity_ref: str


class ResearchCommands:
    """Thin command boundary over the authoritative ResearchRun repository."""

    def __init__(
        self,
        repository: JsonResearchRunRepository,
        audit_sink: AuditSink | None = None,
    ) -> None:
        self._repository = repository
        self._audit_sink = audit_sink

    def create_run(self, request: CreateRunRequest) -> CreateRunResult:
        self._validate_create_request(request)
        requirements = tuple(
            ResearchRequirement(statement=statement)
            for statement in request.requirements
        )
        contract = ResearchContract(
            mission=request.mission,
            requirements={requirement.id: requirement for requirement in requirements},
            scope=request.scope,
            deliverable=Deliverable(
                description=request.deliverable_description,
                required_artifacts=set(request.required_artifacts),
            ),
        )
        run = ResearchRun(
            contract=VersionedResearchContract(
                current_revision=1,
                revisions=[
                    ContractRevision(
                        revision=1,
                        contract=contract,
                        reason="Initial contract",
                    )
                ],
            )
        )
        self._repository.create(run)
        self._append_audit(
            run,
            action="run_created",
            actor="researcher",
            details={"requirement_count": len(requirements)},
        )
        return CreateRunResult(
            run_id=run.id,
            state_revision=run.state_revision,
            requirement_refs=tuple(requirement.id for requirement in requirements),
        )

    def retain_papers(
        self,
        run_id: str,
        expected_revision: int,
        hits: tuple[PaperSearchHit, ...],
    ) -> RetainPapersResult:
        current = self._load_expected(run_id, expected_revision)
        self._require_lifecycle(current, LifecycleMode.RESEARCH, "retain_papers")
        if not isinstance(hits, tuple) or not hits:
            raise CommandRejectedError("retain_papers requires at least one search hit")

        proposed = deepcopy(current)
        identity_index = self._paper_identity_index(proposed)
        paper_refs: list[str] = []

        for hit in hits:
            source = self._source_from_hit(hit)
            incoming_keys = paper_identity_keys(source)
            self._require_nonempty_identity_values(incoming_keys)
            matching_refs = {
                identity_index[key] for key in incoming_keys if key in identity_index
            }
            if len(matching_refs) > 1:
                raise CommandRejectedError(
                    "incoming paper identities resolve to multiple persistent papers"
                )

            if matching_refs:
                paper_ref = next(iter(matching_refs))
                paper = proposed.papers[paper_ref]
                self._enrich_paper_identity(paper, source)
            else:
                paper = Paper(source=source)
                proposed.papers[paper.id] = paper
                paper_ref = paper.id

            for key in paper_identity_keys(paper.source):
                existing_ref = identity_index.get(key)
                if existing_ref is not None and existing_ref != paper_ref:
                    raise CommandRejectedError(
                        "paper identity enrichment conflicts with another paper"
                    )
                identity_index[key] = paper_ref
            paper_refs.append(paper_ref)

        state_revision = self._commit(
            current,
            proposed,
            expected_revision,
            action="papers_retained",
            details={
                "paper_count": len(paper_refs),
                "paper_refs": ",".join(paper_refs),
            },
        )
        return RetainPapersResult(
            state_revision=state_revision,
            paper_refs=tuple(paper_refs),
        )

    def apply_research_mutation(
        self,
        run_id: str,
        expected_revision: int,
        batch: ResearchMutationBatch,
    ) -> ResearchMutationResult:
        current = self._load_expected(run_id, expected_revision)
        self._require_lifecycle(
            current, LifecycleMode.RESEARCH, "apply_research_mutation"
        )
        if not isinstance(batch, ResearchMutationBatch) or not batch.puts:
            raise CommandRejectedError("research mutation batch must not be empty")
        if batch.reason is not None and not isinstance(batch.reason, str):
            raise CommandRejectedError("research mutation reason must be a string")
        self._validate_unique_mutation_targets(batch)

        for mutation in batch.puts:
            if not isinstance(mutation, SetPaperResearchStatus):
                continue
            if not isinstance(mutation.status, PaperResearchStatus):
                raise CommandRejectedError("status must be a PaperResearchStatus")
            if mutation.status is PaperResearchStatus.RETIRED and (
                not isinstance(mutation.retirement_reason, str)
                or not mutation.retirement_reason.strip()
            ):
                raise CommandRejectedError(
                    "retiring a paper requires a non-empty retirement_reason"
                )

        destructive = any(
            isinstance(
                mutation,
                (
                    RetractApproachFamily,
                    RetractLandscapeFinding,
                    RetractOpenProblem,
                ),
            )
            or (
                isinstance(mutation, SetPaperResearchStatus)
                and mutation.status is PaperResearchStatus.RETIRED
            )
            for mutation in batch.puts
        )
        if destructive and (
            not isinstance(batch.reason, str) or not batch.reason.strip()
        ):
            raise CommandRejectedError(
                "destructive research mutation requires a non-empty semantic reason"
            )

        proposed = deepcopy(current)
        created_refs = self._allocate_mutation_aliases(batch)
        finding_refs: list[str] = []
        status_updates = {
            mutation.paper_ref: mutation.status
            for mutation in batch.puts
            if isinstance(mutation, SetPaperResearchStatus)
        }

        # Analyses are paper-local work products. Apply them first so new
        # Landscape objects in the same synthesis may use those papers as
        # eligible evidence without making caller tuple order significant.
        for mutation in batch.puts:
            if isinstance(mutation, PutPaperAnalysis):
                paper = proposed.papers.get(mutation.paper_ref)
                if paper is None:
                    raise CommandRejectedError(
                        f"paper {mutation.paper_ref!r} does not exist"
                    )
                if not isinstance(mutation.analysis, PaperAnalysis):
                    raise CommandRejectedError("analysis must be a PaperAnalysis")
                # Deep reading produces a PaperAnalysis only for an ACTIVE
                # paper — a RETIRED paper is a closed candidate and must be
                # reactivated explicitly with set-paper-status before its
                # analysis can be updated. An existing RETIRED paper that
                # already carries an analysis is left untouched; this gate only
                # blocks *new* analysis writes.
                final_status = status_updates.get(
                    mutation.paper_ref, paper.research_status
                )
                if (
                    paper.research_status is not PaperResearchStatus.ACTIVE
                    and final_status is not PaperResearchStatus.ACTIVE
                ):
                    raise CommandRejectedError(
                        f"cannot put PaperAnalysis for paper {mutation.paper_ref!r} "
                        "while it remains RETIRED; reactivate the paper explicitly "
                        "in the same batch or before updating PaperAnalysis"
                    )
                paper.analysis = deepcopy(mutation.analysis)
        for mutation in batch.puts:
            if not isinstance(mutation, PutApproachFamily):
                continue
            approach_ref, creating = self._mutation_entity_ref(
                mutation.approach_ref,
                created_refs,
                new_approach_family_ref,
                "approach",
            )
            representative_refs = {
                self._resolve_mutation_ref(ref, created_refs)
                for ref in mutation.representative_paper_refs
            }
            if creating:
                proposed.literature_landscape.approach_families[approach_ref] = (
                    ApproachFamily(
                        id=approach_ref,
                        name=mutation.name,
                        core_idea=mutation.core_idea,
                        representative_papers=representative_refs,
                    )
                )
            else:
                approach = proposed.literature_landscape.approach_families.get(
                    approach_ref
                )
                if approach is None:
                    raise CommandRejectedError(
                        f"approach family {approach_ref!r} does not exist"
                    )
                approach.name = mutation.name
                approach.core_idea = mutation.core_idea
                approach.representative_papers = representative_refs

        # Findings and OpenProblems depend only on papers and approaches. All
        # approach creates/updates are therefore visible before these puts,
        # regardless of how mutations were ordered in the request.
        for mutation in batch.puts:
            if isinstance(mutation, PutLandscapeFinding):
                finding_ref, creating = self._mutation_entity_ref(
                    mutation.finding_ref,
                    created_refs,
                    new_finding_ref,
                    "finding",
                )
                finding = LandscapeFinding(
                    id=finding_ref,
                    statement=mutation.statement,
                    approach_refs={
                        self._resolve_mutation_ref(ref, created_refs)
                        for ref in mutation.approach_refs
                    },
                    sources=set(mutation.sources),
                )
                if not creating and (
                    finding_ref not in proposed.literature_landscape.findings
                ):
                    raise CommandRejectedError(
                        f"landscape finding {finding_ref!r} does not exist"
                    )
                proposed.literature_landscape.findings[finding_ref] = finding
                finding_refs.append(finding_ref)
                continue

            if isinstance(mutation, PutOpenProblem):
                problem_ref, creating = self._mutation_entity_ref(
                    mutation.problem_ref,
                    created_refs,
                    new_open_problem_ref,
                    "problem",
                )
                problem = OpenProblem(
                    id=problem_ref,
                    statement=mutation.statement,
                    approach_refs={
                        self._resolve_mutation_ref(ref, created_refs)
                        for ref in mutation.approach_refs
                    },
                    sources=set(mutation.sources),
                )
                if not creating and (
                    problem_ref not in proposed.literature_landscape.open_problems
                ):
                    raise CommandRejectedError(
                        f"open problem {problem_ref!r} does not exist"
                    )
                proposed.literature_landscape.open_problems[problem_ref] = problem

        # Gaps can point at papers or any semantic Landscape object, including
        # aliases created anywhere in this transaction.
        for mutation in batch.puts:
            if not isinstance(mutation, PutInvestigationGap):
                continue
            gap_ref, creating = self._mutation_entity_ref(
                mutation.gap_ref,
                created_refs,
                new_gap_ref,
                "gap",
            )
            if creating:
                target_gap = InvestigationGap(
                    id=gap_ref, description=mutation.description
                )
                proposed.investigation_gaps[gap_ref] = target_gap
            else:
                existing_gap = proposed.investigation_gaps.get(gap_ref)
                if existing_gap is None:
                    raise CommandRejectedError(f"gap {gap_ref!r} does not exist")
                target_gap = existing_gap
            target_gap.description = mutation.description
            target_gap.requirement_refs = set(mutation.requirement_refs)
            target_gap.related_refs = {
                self._resolve_mutation_ref(ref, created_refs)
                for ref in mutation.related_refs
            }

        # Resolution, disposition, and retraction operate on the proposed
        # semantic graph. Only the final aggregate must be valid; the Harness
        # never invents semantic rewrites to repair dangling references.
        for mutation in batch.puts:
            if isinstance(mutation, SetGapResolution):
                gap_ref = self._resolve_mutation_ref(mutation.gap_ref, created_refs)
                resolution_gap = proposed.investigation_gaps.get(gap_ref)
                if resolution_gap is None:
                    raise CommandRejectedError(f"gap {gap_ref!r} does not exist")
                if mutation.resolution is not None and (
                    not isinstance(mutation.resolution, str) or not mutation.resolution
                ):
                    raise CommandRejectedError(
                        "resolution must be a non-empty string or None"
                    )
                resolution_gap.resolution = mutation.resolution
                continue

            if isinstance(mutation, SetPaperResearchStatus):
                paper = proposed.papers.get(mutation.paper_ref)
                if paper is None:
                    raise CommandRejectedError(
                        f"paper {mutation.paper_ref!r} does not exist"
                    )
                if mutation.status is PaperResearchStatus.RETIRED:
                    paper.retirement_reason = mutation.retirement_reason
                else:
                    paper.retirement_reason = None
                paper.research_status = mutation.status
                continue

            if isinstance(mutation, RetractApproachFamily):
                ref = self._stable_retraction_ref(mutation.approach_ref, "approach")
                if ref not in proposed.literature_landscape.approach_families:
                    raise CommandRejectedError(
                        f"approach family {ref!r} does not exist"
                    )
                del proposed.literature_landscape.approach_families[ref]
                continue

            if isinstance(mutation, RetractLandscapeFinding):
                ref = self._stable_retraction_ref(mutation.finding_ref, "finding")
                if ref not in proposed.literature_landscape.findings:
                    raise CommandRejectedError(f"finding {ref!r} does not exist")
                del proposed.literature_landscape.findings[ref]
                continue

            if isinstance(mutation, RetractOpenProblem):
                ref = self._stable_retraction_ref(mutation.problem_ref, "problem")
                if ref not in proposed.literature_landscape.open_problems:
                    raise CommandRejectedError(f"problem {ref!r} does not exist")
                del proposed.literature_landscape.open_problems[ref]
                continue

            if not isinstance(
                mutation,
                (
                    PutPaperAnalysis,
                    PutApproachFamily,
                    PutLandscapeFinding,
                    PutOpenProblem,
                    PutInvestigationGap,
                ),
            ):
                raise CommandRejectedError("unsupported research mutation type")

        self._reject_no_change(current, proposed, "research mutation batch")

        try:
            state_revision = self._commit(
                current,
                proposed,
                expected_revision,
                action="research_mutation",
                reason=batch.reason,
                details={"mutation_count": len(batch.puts)},
            )
        except DomainValidationError as exc:
            raise CommandRejectedError(str(exc)) from exc
        return ResearchMutationResult(
            state_revision=state_revision,
            finding_refs=tuple(finding_refs),
            created_refs=created_refs,
        )

    def amend_contract(
        self,
        run_id: str,
        expected_revision: int,
        contract: ResearchContract,
        reason: str,
    ) -> DomainMutationResult:
        """Append a Contract revision and invalidate any delivery authority."""

        current = self._load_expected(run_id, expected_revision)
        if current.lifecycle not in {LifecycleMode.RESEARCH, LifecycleMode.DELIVERY}:
            raise CommandRejectedError(
                "amend_contract requires RESEARCH or DELIVERY lifecycle"
            )
        if not isinstance(contract, ResearchContract):
            raise CommandRejectedError("contract must be a ResearchContract")
        if not isinstance(reason, str) or not reason:
            raise CommandRejectedError("amendment reason must be a non-empty string")
        current_contract = self._current_contract(current)
        if contract == current_contract:
            raise CommandRejectedError("contract amendment must change the contract")

        proposed = deepcopy(current)
        next_contract_revision = proposed.contract.current_revision + 1
        proposed.contract.revisions.append(
            ContractRevision(
                revision=next_contract_revision,
                contract=deepcopy(contract),
                reason=reason,
            )
        )
        proposed.contract.current_revision = next_contract_revision
        active_requirements = set(contract.requirements)
        for gap in proposed.investigation_gaps.values():
            gap.requirement_refs.intersection_update(active_requirements)
        if proposed.lifecycle is LifecycleMode.DELIVERY:
            proposed.lifecycle = LifecycleMode.RESEARCH
            proposed.delivery_basis = None
        return DomainMutationResult(
            state_revision=self._commit(
                current,
                proposed,
                expected_revision,
                action="contract_amended",
                actor="authority",
                reason=reason,
                details={"contract_revision": next_contract_revision},
            )
        )

    def reconcile_paper_identity(
        self,
        run_id: str,
        expected_revision: int,
        primary_paper_ref: str,
        source: PaperSource,
        *,
        duplicate_paper_ref: str | None = None,
        reconciled_analysis: PaperAnalysis | None = None,
    ) -> PaperReconciliationResult:
        """Enrich or explicitly merge Papers using caller-supplied semantics.

        Identity reconciliation only — this command never changes a Paper's
        research_status or retirement_reason. Candidate disposition (retire /
        reactivate) belongs to ``set_paper_research_status`` so the Deep Reading
        invariants (RETIRED requires reason, referenced paper cannot be retired,
        landscape evidence must be ACTIVE+analyzed) cannot be bypassed here.
        """

        current = self._load_expected(run_id, expected_revision)
        self._require_lifecycle(
            current, LifecycleMode.RESEARCH, "reconcile_paper_identity"
        )
        if not isinstance(source, PaperSource):
            raise CommandRejectedError("source must be a PaperSource")
        if reconciled_analysis is not None and not isinstance(
            reconciled_analysis, PaperAnalysis
        ):
            raise CommandRejectedError(
                "reconciled_analysis must be a PaperAnalysis or None"
            )

        proposed = deepcopy(current)
        primary = proposed.papers.get(primary_paper_ref)
        if primary is None:
            raise CommandRejectedError(f"paper {primary_paper_ref!r} does not exist")
        duplicate = None
        if duplicate_paper_ref is not None:
            if duplicate_paper_ref == primary_paper_ref:
                raise CommandRejectedError("duplicate paper must differ from primary")
            duplicate = proposed.papers.get(duplicate_paper_ref)
            if duplicate is None:
                raise CommandRejectedError(
                    f"paper {duplicate_paper_ref!r} does not exist"
                )
            # Identity reconciliation must not silently resolve a candidate
            # disposition conflict. If the primary and duplicate carry different
            # research_status values, merging would either drop an unresolved
            # ACTIVE candidate into a RETIRED primary or bury a RETIRED
            # disposition under an ACTIVE primary. The caller must align the two
            # statuses explicitly with set-paper-status first; reconcile only
            # reconciles identity, not disposition.
            if primary.research_status is not duplicate.research_status:
                raise CommandRejectedError(
                    "identity reconciliation cannot resolve conflicting candidate "
                    "dispositions; align paper statuses explicitly with "
                    "set-paper-status before merging"
                )

        final_keys = set(paper_identity_keys(source))
        self._require_nonempty_identity_values(tuple(final_keys))
        if not final_keys:
            raise CommandRejectedError(
                "paper reconciliation requires at least one stable identity"
            )
        for existing in (primary, duplicate):
            if existing is None:
                continue
            missing_keys = set(paper_identity_keys(existing.source)) - final_keys
            if missing_keys:
                raise CommandRejectedError(
                    "paper reconciliation cannot discard stable identities"
                )
        for other_ref, other in proposed.papers.items():
            if other_ref in {primary_paper_ref, duplicate_paper_ref}:
                continue
            if final_keys.intersection(paper_identity_keys(other.source)):
                raise CommandRejectedError(
                    "reconciled identity conflicts with another persistent paper"
                )

        if duplicate is not None:
            analyses = tuple(
                analysis
                for analysis in (primary.analysis, duplicate.analysis)
                if analysis is not None
            )
            if (
                len(analyses) == 2
                and analyses[0] != analyses[1]
                and reconciled_analysis is None
            ):
                raise CommandRejectedError(
                    "conflicting PaperAnalysis values require reconciled_analysis"
                )
            if reconciled_analysis is None and analyses:
                reconciled_analysis = deepcopy(analyses[0])

        reconciled_source = deepcopy(source)
        for existing in (primary, duplicate):
            if existing is None:
                continue
            for kind, value in existing.source.other_identifiers.items():
                reconciled_source.other_identifiers.setdefault(kind, value)
        primary.source = reconciled_source
        if reconciled_analysis is not None:
            primary.analysis = deepcopy(reconciled_analysis)

        if duplicate is not None:
            assert duplicate_paper_ref is not None
            self._rewrite_paper_refs(
                proposed,
                duplicate_paper_ref,
                primary_paper_ref,
            )
            del proposed.papers[duplicate_paper_ref]

        # After a merge, rewritten semantic refs may now point at the primary
        # paper. If the primary is not ACTIVE+analyzed, Landscape evidence (or a
        # Gap grounded in that evidence) would cite an ineligible paper. This is
        # identity reconciliation, not disposition: the caller must set the
        # paper's status separately.
        referencing = self._paper_referenced_by(proposed, primary_paper_ref)
        if referencing and (
            primary.research_status is not PaperResearchStatus.ACTIVE
            or primary.analysis is None
        ):
            raise CommandRejectedError(
                f"reconciled paper {primary_paper_ref!r} is referenced by "
                f"semantic objects {list(referencing)} but is not ACTIVE with a "
                f"PaperAnalysis; set its status separately before merging"
            )

        if proposed == current:
            raise CommandRejectedError("paper reconciliation must change state")
        state_revision = self._commit(
            current,
            proposed,
            expected_revision,
            action="paper_identity_reconciled",
            details={
                "paper_ref": primary_paper_ref,
                "removed_paper_ref": duplicate_paper_ref,
            },
        )
        return PaperReconciliationResult(
            state_revision=state_revision,
            paper_ref=primary_paper_ref,
            removed_paper_ref=duplicate_paper_ref,
        )

    def put_approach_family(
        self,
        run_id: str,
        expected_revision: int,
        *,
        name: str,
        core_idea: str,
        representative_paper_refs: frozenset[str],
        approach_ref: str | None = None,
    ) -> EntityMutationResult:
        requested_ref = "@entity" if approach_ref is None else approach_ref
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(
                    PutApproachFamily(
                        approach_ref=requested_ref,
                        name=name,
                        core_idea=core_idea,
                        representative_paper_refs=representative_paper_refs,
                    ),
                )
            ),
        )
        return EntityMutationResult(
            state_revision=result.state_revision,
            entity_ref=result.created_refs.get("@entity", requested_ref),
        )

    def merge_approach_family(
        self,
        run_id: str,
        expected_revision: int,
        target_approach_ref: str,
        source_approach_ref: str,
    ) -> EntityMutationResult:
        # Paper identity reconciliation may rewrite refs because both refs are
        # proven to denote one paper. Approach merging is interpretation:
        # representative papers and every affected Finding, OpenProblem, and
        # Gap must be reconsidered by the Researcher. Mechanical union/rewrite
        # would silently claim those old meanings remain valid.
        raise CommandRejectedError(
            "merge_approach_family is deprecated; submit the complete desired "
            "reference graph with apply_research_mutation"
        )

    def put_landscape_finding(
        self,
        run_id: str,
        expected_revision: int,
        *,
        statement: str,
        approach_refs: frozenset[str] = frozenset(),
        sources: frozenset[LiteratureSource] = frozenset(),
        finding_ref: str | None = None,
    ) -> EntityMutationResult:
        return self._put_landscape_item(
            run_id,
            expected_revision,
            item_kind="finding",
            statement=statement,
            approach_refs=approach_refs,
            sources=sources,
            item_ref=finding_ref,
        )

    def retire_landscape_finding(
        self,
        run_id: str,
        expected_revision: int,
        finding_ref: str,
        reason: str,
    ) -> DomainMutationResult:
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(RetractLandscapeFinding(finding_ref=finding_ref),),
                reason=reason,
            ),
        )
        return DomainMutationResult(state_revision=result.state_revision)

    def put_open_problem(
        self,
        run_id: str,
        expected_revision: int,
        *,
        statement: str,
        approach_refs: frozenset[str] = frozenset(),
        sources: frozenset[LiteratureSource] = frozenset(),
        problem_ref: str | None = None,
    ) -> EntityMutationResult:
        return self._put_landscape_item(
            run_id,
            expected_revision,
            item_kind="problem",
            statement=statement,
            approach_refs=approach_refs,
            sources=sources,
            item_ref=problem_ref,
        )

    def retire_open_problem(
        self,
        run_id: str,
        expected_revision: int,
        problem_ref: str,
        reason: str,
    ) -> DomainMutationResult:
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(RetractOpenProblem(problem_ref=problem_ref),),
                reason=reason,
            ),
        )
        return DomainMutationResult(state_revision=result.state_revision)

    def put_investigation_gap(
        self,
        run_id: str,
        expected_revision: int,
        *,
        description: str,
        requirement_refs: frozenset[str] = frozenset(),
        related_refs: frozenset[str] = frozenset(),
        gap_ref: str | None = None,
    ) -> EntityMutationResult:
        requested_ref = "@entity" if gap_ref is None else gap_ref
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(
                    PutInvestigationGap(
                        gap_ref=requested_ref,
                        description=description,
                        requirement_refs=requirement_refs,
                        related_refs=related_refs,
                    ),
                )
            ),
        )
        return EntityMutationResult(
            state_revision=result.state_revision,
            entity_ref=result.created_refs.get("@entity", requested_ref),
        )

    def resolve_investigation_gap(
        self,
        run_id: str,
        expected_revision: int,
        gap_ref: str,
        resolution: str,
    ) -> DomainMutationResult:
        return self._set_gap_resolution(run_id, expected_revision, gap_ref, resolution)

    def reopen_investigation_gap(
        self,
        run_id: str,
        expected_revision: int,
        gap_ref: str,
    ) -> DomainMutationResult:
        return self._set_gap_resolution(run_id, expected_revision, gap_ref, None)

    def set_paper_research_status(
        self,
        run_id: str,
        expected_revision: int,
        paper_ref: str,
        status: PaperResearchStatus,
        *,
        retirement_reason: str | None = None,
    ) -> DomainMutationResult:
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(
                    SetPaperResearchStatus(
                        paper_ref=paper_ref,
                        status=status,
                        retirement_reason=retirement_reason,
                    ),
                ),
                reason=(
                    retirement_reason if status is PaperResearchStatus.RETIRED else None
                ),
            ),
        )
        return DomainMutationResult(state_revision=result.state_revision)

    def authorize_partial_delivery(
        self,
        run_id: str,
        expected_revision: int,
        rationale: str | None,
    ) -> DomainMutationResult:
        """Record explicit authority to deliver a known-incomplete result."""

        current = self._load_research(
            run_id, expected_revision, "authorize_partial_delivery"
        )
        if rationale is not None and not isinstance(rationale, str):
            raise CommandRejectedError("rationale must be a string or None")
        proposed = deepcopy(current)
        resulting_revision = current.state_revision + 1
        proposed.lifecycle = LifecycleMode.DELIVERY
        proposed.delivery_basis = PartialAuthorizationBasis(
            basis_revision=resulting_revision,
            basis_contract_revision=proposed.contract.current_revision,
            authorized_at=utc_now(),
            rationale=rationale,
        )
        return DomainMutationResult(
            state_revision=self._commit(
                current,
                proposed,
                expected_revision,
                action="partial_delivery_authorized",
                actor="authority",
                reason=rationale,
            )
        )

    def request_completion_check(
        self,
        run_id: str,
        expected_revision: int,
        requester_rationale: str,
    ) -> RequestCompletionCheckResult:
        current = self._load_expected(run_id, expected_revision)
        self._require_lifecycle(
            current, LifecycleMode.RESEARCH, "request_completion_check"
        )
        if not isinstance(requester_rationale, str):
            raise CommandRejectedError("requester_rationale must be a string")
        # Completion hard gate: every retained paper must be closed before an
        # independent checker is asked to judge the corpus. Two closure rules:
        #   ACTIVE  -> must have a PaperAnalysis (unresolved otherwise)
        #   RETIRED -> must carry a non-empty retirement_reason
        # The second rule is a compatibility boundary: a persisted snapshot with
        # RETIRED + reason=None may load, but a new request-completion transition must
        # satisfy the current closure invariant. This is deterministic state
        # consistency, not a paper count or score.
        unanalyzed_active = [
            ref
            for ref, paper in current.papers.items()
            if paper.research_status is PaperResearchStatus.ACTIVE
            and paper.analysis is None
        ]
        retired_without_reason = [
            ref
            for ref, paper in current.papers.items()
            if paper.research_status is PaperResearchStatus.RETIRED
            and (
                not isinstance(paper.retirement_reason, str)
                or not paper.retirement_reason.strip()
            )
        ]
        if unanalyzed_active or retired_without_reason:
            raise CommandRejectedError(
                f"cannot request completion: retained papers are not closed; "
                f"{len(unanalyzed_active)} ACTIVE paper(s) have no PaperAnalysis: "
                f"{sorted(unanalyzed_active)!r}; "
                f"{len(retired_without_reason)} RETIRED paper(s) lack a "
                f"retirement_reason: {sorted(retired_without_reason)!r}; "
                f"analyze or retire (with a reason) each first"
            )

        proposed = deepcopy(current)
        resulting_revision = current.state_revision + 1
        check = CompletionCheck(
            basis_revision=resulting_revision,
            basis_contract_revision=proposed.contract.current_revision,
            requester_rationale=requester_rationale,
        )
        proposed.completion_checks[check.id] = check
        proposed.lifecycle = LifecycleMode.COMPLETION_CHECK
        state_revision = self._commit(
            current,
            proposed,
            expected_revision,
            action="completion_check_requested",
            details={"completion_check_ref": check.id},
        )
        return RequestCompletionCheckResult(
            state_revision=state_revision,
            completion_check_ref=check.id,
        )

    def submit_completion_check(
        self,
        run_id: str,
        expected_revision: int,
        completion_check_ref: str,
        verdict: CompletionVerdict,
        reasons: tuple[str, ...],
        blocking_gaps: tuple[BlockingGapSpec, ...] = (),
    ) -> CompletionSubmissionResult:
        self._validate_completion_payload_types(verdict, reasons, blocking_gaps)
        current = self._repository.load(run_id)
        check = current.completion_checks.get(completion_check_ref)
        if check is None:
            raise CommandRejectedError(
                f"completion check {completion_check_ref!r} does not exist"
            )

        if check.completed_at is not None:
            if check.verdict is verdict and check.reasons == reasons:
                if verdict is not CompletionVerdict.CONTINUE and blocking_gaps:
                    raise CommandRejectedError(
                        f"{verdict.value} must not include blocking gap specs"
                    )
                return self._completion_result(current, check)
            raise CompletionSubmissionConflictError(
                f"completion check {completion_check_ref!r} has a conflicting result"
            )

        if current.state_revision != expected_revision:
            raise RevisionConflictError(
                f"expected revision {expected_revision}, found "
                f"{current.state_revision}"
            )
        self._require_lifecycle(
            current, LifecycleMode.COMPLETION_CHECK, "submit_completion_check"
        )

        pending_refs = {
            item.id
            for item in current.completion_checks.values()
            if item.completed_at is None
        }
        if pending_refs != {completion_check_ref}:
            raise CommandRejectedError(
                "submit_completion_check must target the current pending check"
            )
        self._validate_blocking_gap_rules(verdict, blocking_gaps)

        proposed = deepcopy(current)
        proposed_check = proposed.completion_checks[completion_check_ref]
        blocking_refs = self._apply_blocking_gaps(proposed, verdict, blocking_gaps)
        proposed_check.verdict = verdict
        proposed_check.reasons = reasons
        proposed_check.blocking_gap_refs = blocking_refs
        proposed_check.completed_at = utc_now()

        if verdict is CompletionVerdict.PASS:
            proposed.lifecycle = LifecycleMode.DELIVERY
            proposed.delivery_basis = CompletionPassBasis(
                completion_check_ref=completion_check_ref
            )
        else:
            proposed.lifecycle = LifecycleMode.RESEARCH
            proposed.delivery_basis = None

        self._commit(
            current,
            proposed,
            expected_revision,
            action="completion_check_submitted",
            actor="completion_checker",
            details={
                "completion_check_ref": completion_check_ref,
                "verdict": verdict.value,
                "blocking_gap_count": len(blocking_refs),
            },
        )
        return self._completion_result(proposed, proposed_check)

    def _put_landscape_item(
        self,
        run_id: str,
        expected_revision: int,
        *,
        item_kind: str,
        statement: str,
        approach_refs: frozenset[str],
        sources: frozenset[LiteratureSource],
        item_ref: str | None,
    ) -> EntityMutationResult:
        requested_ref = "@entity" if item_ref is None else item_ref
        if item_kind == "finding":
            mutation: ResearchPut = PutLandscapeFinding(
                finding_ref=requested_ref,
                statement=statement,
                approach_refs=approach_refs,
                sources=sources,
            )
        else:
            mutation = PutOpenProblem(
                problem_ref=requested_ref,
                statement=statement,
                approach_refs=approach_refs,
                sources=sources,
            )
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(puts=(mutation,)),
        )
        return EntityMutationResult(
            state_revision=result.state_revision,
            entity_ref=result.created_refs.get("@entity", requested_ref),
        )

    def _set_gap_resolution(
        self,
        run_id: str,
        expected_revision: int,
        gap_ref: str,
        resolution: str | None,
    ) -> DomainMutationResult:
        result = self.apply_research_mutation(
            run_id,
            expected_revision,
            ResearchMutationBatch(
                puts=(SetGapResolution(gap_ref=gap_ref, resolution=resolution),)
            ),
        )
        return DomainMutationResult(state_revision=result.state_revision)

    def _load_research(
        self,
        run_id: str,
        expected_revision: int,
        command_name: str,
    ) -> ResearchRun:
        current = self._load_expected(run_id, expected_revision)
        self._require_lifecycle(current, LifecycleMode.RESEARCH, command_name)
        return current

    def _load_expected(self, run_id: str, expected_revision: int) -> ResearchRun:
        run = self._repository.load(run_id)
        if run.state_revision != expected_revision:
            raise RevisionConflictError(
                f"expected revision {expected_revision}, found {run.state_revision}"
            )
        return run

    @staticmethod
    def _current_contract(run: ResearchRun) -> ResearchContract:
        return next(
            entry.contract
            for entry in run.contract.revisions
            if entry.revision == run.contract.current_revision
        )

    @staticmethod
    def _reject_no_change(
        current: ResearchRun,
        proposed: ResearchRun,
        description: str,
    ) -> None:
        if proposed == current:
            raise CommandRejectedError(f"{description} must change state")

    @staticmethod
    def _allocate_mutation_aliases(
        batch: ResearchMutationBatch,
    ) -> dict[str, str]:
        """Allocate every transaction-local create alias before applying changes."""

        aliases: dict[str, str] = {}
        alias_fields = (
            (PutApproachFamily, "approach_ref", new_approach_family_ref),
            (PutLandscapeFinding, "finding_ref", new_finding_ref),
            (PutOpenProblem, "problem_ref", new_open_problem_ref),
            (PutInvestigationGap, "gap_ref", new_gap_ref),
        )
        for mutation in batch.puts:
            for mutation_type, field_name, factory in alias_fields:
                if not isinstance(mutation, mutation_type):
                    continue
                value = getattr(mutation, field_name)
                if (
                    value is None
                    or not isinstance(value, str)
                    or not value.startswith("@")
                ):
                    break
                alias_body = value[1:]
                if not alias_body or not all(
                    character.isalnum() or character == "_" for character in alias_body
                ):
                    raise CommandRejectedError(
                        f"invalid transaction-local alias {value!r}"
                    )
                if value in aliases:
                    raise CommandRejectedError(
                        f"transaction-local alias {value!r} is declared more than once"
                    )
                aliases[value] = factory()
                break
        return aliases

    @staticmethod
    def _validate_unique_mutation_targets(batch: ResearchMutationBatch) -> None:
        """Reject contradictory duplicate edits whose result would depend on order."""

        seen: set[tuple[str, str]] = set()
        for mutation in batch.puts:
            target: tuple[str, str] | None = None
            if isinstance(mutation, PutPaperAnalysis):
                target = ("paper_analysis", mutation.paper_ref)
            elif isinstance(mutation, PutApproachFamily):
                if mutation.approach_ref is not None:
                    target = ("approach", mutation.approach_ref)
            elif isinstance(mutation, RetractApproachFamily):
                target = ("approach", mutation.approach_ref)
            elif isinstance(mutation, PutLandscapeFinding):
                if mutation.finding_ref is not None:
                    target = ("finding", mutation.finding_ref)
            elif isinstance(mutation, RetractLandscapeFinding):
                target = ("finding", mutation.finding_ref)
            elif isinstance(mutation, PutOpenProblem):
                if mutation.problem_ref is not None:
                    target = ("problem", mutation.problem_ref)
            elif isinstance(mutation, RetractOpenProblem):
                target = ("problem", mutation.problem_ref)
            elif isinstance(mutation, PutInvestigationGap):
                if mutation.gap_ref is not None:
                    target = ("gap_content", mutation.gap_ref)
            elif isinstance(mutation, SetGapResolution):
                target = ("gap_resolution", mutation.gap_ref)
            elif isinstance(mutation, SetPaperResearchStatus):
                target = ("paper_status", mutation.paper_ref)
            if target is None:
                continue
            if target in seen:
                raise CommandRejectedError(
                    f"research mutation contains duplicate target {target[1]!r}"
                )
            seen.add(target)

    @staticmethod
    def _resolve_mutation_ref(value: str, aliases: Mapping[str, str]) -> str:
        if not isinstance(value, str):
            raise CommandRejectedError("mutation references must be strings")
        if value.startswith("@"):
            try:
                return aliases[value]
            except KeyError as exc:
                raise CommandRejectedError(
                    f"transaction-local alias {value!r} is not declared"
                ) from exc
        return value

    @classmethod
    def _mutation_entity_ref(
        cls,
        value: str | None,
        aliases: Mapping[str, str],
        factory: Callable[[], str],
        prefix: str,
    ) -> tuple[str, bool]:
        if value is None:
            return factory(), True
        if not isinstance(value, str):
            raise CommandRejectedError(f"{prefix}_ref must be a string or None")
        if value.startswith("@"):
            resolved = cls._resolve_mutation_ref(value, aliases)
            if not resolved.startswith(f"{prefix}_"):
                raise CommandRejectedError(
                    f"alias {value!r} does not declare a {prefix}"
                )
            return resolved, True
        if not value.startswith(f"{prefix}_"):
            raise CommandRejectedError(
                f"{prefix}_ref must be an existing {prefix} ref or a local alias"
            )
        return value, False

    @staticmethod
    def _stable_retraction_ref(value: str, prefix: str) -> str:
        if not isinstance(value, str) or not value.startswith(f"{prefix}_"):
            raise CommandRejectedError(
                f"retraction requires an existing {prefix} reference"
            )
        return value

    @staticmethod
    def _rewrite_paper_refs(
        run: ResearchRun,
        old_ref: str,
        new_ref: str,
    ) -> None:
        for approach in run.literature_landscape.approach_families.values():
            if old_ref in approach.representative_papers:
                approach.representative_papers.remove(old_ref)
                approach.representative_papers.add(new_ref)

        def rewrite_sources(
            sources: set[LiteratureSource],
        ) -> set[LiteratureSource]:
            return {
                LiteratureSource(
                    paper_ref=(
                        new_ref if source.paper_ref == old_ref else source.paper_ref
                    ),
                    relation=source.relation,
                    locator=source.locator,
                )
                for source in sources
            }

        for finding in run.literature_landscape.findings.values():
            finding.sources = rewrite_sources(finding.sources)
        for problem in run.literature_landscape.open_problems.values():
            problem.sources = rewrite_sources(problem.sources)
        for gap in run.investigation_gaps.values():
            if old_ref in gap.related_refs:
                gap.related_refs.remove(old_ref)
                gap.related_refs.add(new_ref)

    @staticmethod
    def _paper_referenced_by(run: ResearchRun, paper_ref: str) -> tuple[str, ...]:
        """Stable refs of semantic objects that still cite this paper.

        A paper still used by the current Landscape or a Gap's related_refs
        cannot be retired until the Researcher updates or retires the affected
        objects first. Rewriting those references is a semantic decision, so
        the Harness rejects rather than auto-removes them.
        """
        refs: list[str] = []
        for approach in run.literature_landscape.approach_families.values():
            if paper_ref in approach.representative_papers:
                refs.append(approach.id)
        for finding in run.literature_landscape.findings.values():
            if any(source.paper_ref == paper_ref for source in finding.sources):
                refs.append(finding.id)
        for problem in run.literature_landscape.open_problems.values():
            if any(source.paper_ref == paper_ref for source in problem.sources):
                refs.append(problem.id)
        for gap in run.investigation_gaps.values():
            if paper_ref in gap.related_refs:
                refs.append(gap.id)
        return tuple(sorted(refs))

    def _commit(
        self,
        current: ResearchRun,
        proposed: ResearchRun,
        expected_revision: int,
        *,
        action: str = "research_mutation",
        actor: str = "researcher",
        reason: str | None = None,
        details: dict[str, AuditScalar] | None = None,
    ) -> int:
        proposed.state_revision = current.state_revision + 1
        self._repository.save(proposed, expected_revision)
        self._append_audit(
            proposed,
            action=action,
            actor=actor,
            reason=reason,
            details={} if details is None else details,
        )
        return proposed.state_revision

    def _append_audit(
        self,
        run: ResearchRun,
        *,
        action: str,
        actor: str,
        reason: str | None = None,
        details: dict[str, AuditScalar] | None = None,
    ) -> None:
        append_audit(
            self._audit_sink,
            AuditEvent(
                run_id=run.id,
                state_revision=run.state_revision,
                actor=actor,
                action=action,
                reason=reason,
                details={} if details is None else details,
            ),
        )

    @staticmethod
    def _require_lifecycle(
        run: ResearchRun, required: LifecycleMode, command_name: str
    ) -> None:
        if run.lifecycle is not required:
            raise CommandRejectedError(
                f"{command_name} requires {required.value}; found {run.lifecycle.value}"
            )

    @staticmethod
    def _validate_create_request(request: CreateRunRequest) -> None:
        if not isinstance(request, CreateRunRequest):
            raise CommandRejectedError("create_run requires a CreateRunRequest")
        for name, value in (
            ("mission", request.mission),
            ("scope", request.scope),
            ("deliverable_description", request.deliverable_description),
        ):
            if not isinstance(value, str):
                raise CommandRejectedError(f"{name} must be a string")
        if not isinstance(request.requirements, tuple) or not all(
            isinstance(statement, str) for statement in request.requirements
        ):
            raise CommandRejectedError("requirements must be a tuple of strings")
        if not isinstance(request.required_artifacts, frozenset) or not all(
            isinstance(artifact, ArtifactKind)
            for artifact in request.required_artifacts
        ):
            raise CommandRejectedError(
                "required_artifacts must be a frozenset of ArtifactKind"
            )

    @staticmethod
    def _source_from_hit(hit: PaperSearchHit) -> PaperSource:
        if not isinstance(hit, PaperSearchHit):
            raise CommandRejectedError("hits must contain PaperSearchHit values")
        if not isinstance(hit.title, str):
            raise CommandRejectedError("paper title must be a string")
        if not isinstance(hit.authors, tuple) or not all(
            isinstance(author, str) for author in hit.authors
        ):
            raise CommandRejectedError("paper authors must be a tuple of strings")
        if hit.publication_year is not None and (
            not isinstance(hit.publication_year, int)
            or isinstance(hit.publication_year, bool)
        ):
            raise CommandRejectedError("publication_year must be an integer or None")
        if hit.publication_date is not None:
            if not isinstance(hit.publication_date, str):
                raise CommandRejectedError(
                    "publication_date must use YYYY-MM-DD or be None"
                )
            try:
                parsed_publication_date = date.fromisoformat(hit.publication_date)
            except ValueError:
                raise CommandRejectedError(
                    "publication_date must use YYYY-MM-DD or be None"
                ) from None
            if hit.publication_date != parsed_publication_date.isoformat():
                raise CommandRejectedError(
                    "publication_date must use YYYY-MM-DD or be None"
                )
        for name, value in (
            ("doi", hit.doi),
            ("arxiv_id", hit.arxiv_id),
            ("canonical_url", hit.canonical_url),
        ):
            if value is not None and not isinstance(value, str):
                raise CommandRejectedError(f"{name} must be a string or None")
        if not isinstance(hit.other_identifiers, Mapping) or not all(
            isinstance(kind, str) and isinstance(value, str)
            for kind, value in hit.other_identifiers.items()
        ):
            raise CommandRejectedError(
                "other_identifiers must be a string-to-string mapping"
            )
        return PaperSource(
            title=hit.title,
            authors=hit.authors,
            publication_year=hit.publication_year,
            publication_date=hit.publication_date,
            doi=hit.doi,
            arxiv_id=hit.arxiv_id,
            canonical_url=(
                None if hit.canonical_url is None else hit.canonical_url.strip()
            ),
            other_identifiers=dict(hit.other_identifiers),
        )

    @staticmethod
    def _require_nonempty_identity_values(
        identity_keys: tuple[PaperIdentityKey, ...]
    ) -> None:
        if any(not value for _, value in identity_keys):
            raise CommandRejectedError("stable paper identifiers must not be empty")

    @staticmethod
    def _paper_identity_index(
        run: ResearchRun,
    ) -> dict[PaperIdentityKey, str]:
        index: dict[PaperIdentityKey, str] = {}
        for paper_ref, paper in run.papers.items():
            for key in paper_identity_keys(paper.source):
                index[key] = paper_ref
        return index

    @staticmethod
    def _enrich_paper_identity(paper: Paper, incoming: PaperSource) -> None:
        if incoming.doi is not None:
            if paper.source.doi is None:
                paper.source.doi = incoming.doi
            elif normalize_doi(paper.source.doi) != normalize_doi(incoming.doi):
                raise CommandRejectedError(f"paper {paper.id!r} has a conflicting DOI")

        if incoming.arxiv_id is not None:
            if paper.source.arxiv_id is None:
                paper.source.arxiv_id = incoming.arxiv_id
            elif normalize_arxiv_id(paper.source.arxiv_id) != normalize_arxiv_id(
                incoming.arxiv_id
            ):
                raise CommandRejectedError(
                    f"paper {paper.id!r} has a conflicting arXiv ID"
                )

        if paper.source.canonical_url is None and incoming.canonical_url is not None:
            paper.source.canonical_url = incoming.canonical_url

        for kind, value in incoming.other_identifiers.items():
            paper.source.other_identifiers.setdefault(kind, value)

    @staticmethod
    def _validate_completion_payload_types(
        verdict: CompletionVerdict,
        reasons: tuple[str, ...],
        blocking_gaps: tuple[BlockingGapSpec, ...],
    ) -> None:
        if not isinstance(verdict, CompletionVerdict):
            raise CommandRejectedError("verdict must be a CompletionVerdict")
        if (
            not isinstance(reasons, tuple)
            or not reasons
            or not all(isinstance(reason, str) for reason in reasons)
        ):
            raise CommandRejectedError("reasons must be a non-empty tuple of strings")
        if not isinstance(blocking_gaps, tuple):
            raise CommandRejectedError("blocking_gaps must be a tuple")

    @staticmethod
    def _validate_blocking_gap_rules(
        verdict: CompletionVerdict,
        blocking_gaps: tuple[BlockingGapSpec, ...],
    ) -> None:
        if verdict is CompletionVerdict.CONTINUE and not blocking_gaps:
            raise CommandRejectedError("CONTINUE requires at least one blocking gap")
        if verdict is not CompletionVerdict.CONTINUE and blocking_gaps:
            raise CommandRejectedError(
                f"{verdict.value} must not include blocking gap specs"
            )

    @staticmethod
    def _apply_blocking_gaps(
        run: ResearchRun,
        verdict: CompletionVerdict,
        blocking_gaps: tuple[BlockingGapSpec, ...],
    ) -> set[str]:
        if verdict is not CompletionVerdict.CONTINUE:
            return set()

        current_contract = next(
            revision.contract
            for revision in run.contract.revisions
            if revision.revision == run.contract.current_revision
        )
        requirement_refs = set(current_contract.requirements)
        valid_related_refs = (
            set(run.papers)
            | set(run.literature_landscape.approach_families)
            | set(run.literature_landscape.findings)
            | set(run.literature_landscape.open_problems)
        )
        result: set[str] = set()

        for spec in blocking_gaps:
            if isinstance(spec, NewBlockingGap):
                if not isinstance(spec.description, str):
                    raise CommandRejectedError("gap description must be a string")
                if not isinstance(spec.requirement_refs, frozenset) or not all(
                    isinstance(requirement_ref, str)
                    for requirement_ref in spec.requirement_refs
                ):
                    raise CommandRejectedError(
                        "gap requirement_refs must be a frozenset of references"
                    )
                if not isinstance(spec.related_refs, frozenset) or not all(
                    isinstance(related_ref, str) for related_ref in spec.related_refs
                ):
                    raise CommandRejectedError(
                        "gap related_refs must be a frozenset of references"
                    )
                missing_requirements = set(spec.requirement_refs) - requirement_refs
                missing_related = set(spec.related_refs) - valid_related_refs
                if missing_requirements:
                    raise CommandRejectedError(
                        "new gap has dangling requirement refs: "
                        f"{sorted(missing_requirements)!r}"
                    )
                if missing_related:
                    raise CommandRejectedError(
                        "new gap has dangling or disallowed related refs: "
                        f"{sorted(missing_related)!r}"
                    )
                gap = InvestigationGap(
                    description=spec.description,
                    requirement_refs=set(spec.requirement_refs),
                    related_refs=set(spec.related_refs),
                    resolution=None,
                )
                run.investigation_gaps[gap.id] = gap
                result.add(gap.id)
                continue

            if isinstance(spec, ReopenBlockingGap):
                if not isinstance(spec.gap_ref, str):
                    raise CommandRejectedError("gap_ref must be a string")
                reopened_gap = run.investigation_gaps.get(spec.gap_ref)
                if reopened_gap is None:
                    raise CommandRejectedError(f"gap {spec.gap_ref!r} does not exist")
                reopened_gap.resolution = None
                result.add(reopened_gap.id)
                continue

            raise CommandRejectedError("unsupported blocking gap spec")

        return result

    @staticmethod
    def _completion_result(
        run: ResearchRun, check: CompletionCheck
    ) -> CompletionSubmissionResult:
        if check.verdict is None:
            raise AssertionError("completion result requires a completed check")
        return CompletionSubmissionResult(
            state_revision=run.state_revision,
            completion_check_ref=check.id,
            verdict=check.verdict,
            reasons=check.reasons,
            blocking_gap_refs=frozenset(check.blocking_gap_refs),
        )
