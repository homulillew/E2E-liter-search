"""Role-specific Delivery authority façades.

These façades are the only production bridge between role-scoped MCP tools and
the persisted certified-delivery coordinator.  They deliberately expose no
repository, filesystem, search, or cross-role submission authority.
"""

from __future__ import annotations

from dataclasses import dataclass

from my_search_harness.domain.model import LifecycleMode, SourceLocator

from .capabilities import DeliveryCapabilities
from .certified_delivery import (
    CertifiedDeliveryStatus,
    CertifiedReportDelivery,
    CertifiedReportRenderResult,
    ReaderPreviewResult,
)
from .context import InspectResult
from .delivery import (
    CloseRunResult,
    DeliveryValidationResult,
    PublishReportResult,
    ReopenResearchResult,
)
from .persistence import JsonResearchRunRepository
from .reporting import (
    BlindReaderInput,
    BlindReadResult,
    BriefCheckInput,
    BriefRepairFeedback,
    IntegrityReviewInput,
    ReportAuthoringInput,
    ReportBrief,
    ReportConstructionInput,
    ReportManuscript,
    ReportReviewResult,
    ResearchIntegrityReview,
)
from .source_access import ReadSourceResult


@dataclass(slots=True, frozen=True, kw_only=True)
class RunOrchestratorStatus:
    """Main-only routing metadata across every persisted lifecycle."""

    run_id: str
    lifecycle: str
    state_revision: int
    pending_completion_check_ref: str | None
    delivery_stage: str | None
    pending_delivery_action: str | None


class RunOrchestratorCapabilities:
    """Cross-lifecycle recovery without semantic State or review projections."""

    def __init__(
        self,
        repository: JsonResearchRunRepository,
        certified: CertifiedReportDelivery,
    ) -> None:
        self._repository = repository
        self._certified = certified

    def status(self, run_id: str) -> RunOrchestratorStatus:
        run = self._repository.load(run_id)
        pending_completion_check_ref: str | None = None
        delivery_stage: str | None = None
        pending_delivery_action: str | None = None
        if run.lifecycle is LifecycleMode.COMPLETION_CHECK:
            pending = sorted(
                check.id
                for check in run.completion_checks.values()
                if check.completed_at is None
            )
            if len(pending) != 1:
                raise RuntimeError(
                    "COMPLETION_CHECK lifecycle requires exactly one pending check"
                )
            pending_completion_check_ref = pending[0]
        elif run.lifecycle is LifecycleMode.DELIVERY:
            delivery = self._certified.status(run_id)
            delivery_stage = delivery.stage
            if delivery.pending_action != "NONE":
                pending_delivery_action = delivery.pending_action
        return RunOrchestratorStatus(
            run_id=run.id,
            lifecycle=run.lifecycle.value,
            state_revision=run.state_revision,
            pending_completion_check_ref=pending_completion_check_ref,
            delivery_stage=delivery_stage,
            pending_delivery_action=pending_delivery_action,
        )


class ReportConstructorCapabilities:
    """Report Brief construction plus targeted accepted-semantic drilldown."""

    def __init__(
        self,
        delivery: DeliveryCapabilities,
        certified: CertifiedReportDelivery,
    ) -> None:
        self._delivery = delivery
        self._certified = certified

    def get_input(self, run_id: str) -> ReportConstructionInput:
        return self._certified.construction_input(run_id)

    def inspect(
        self, run_id: str, basis_revision: int, refs: tuple[str, ...]
    ) -> InspectResult:
        return self._delivery.inspect(run_id, basis_revision, refs)

    def read_source(
        self,
        run_id: str,
        basis_revision: int,
        paper_ref: str,
        locator: SourceLocator | None = None,
    ) -> ReadSourceResult:
        return self._delivery.read_source(
            run_id, basis_revision, paper_ref, locator
        )

    def submit_brief(
        self,
        run_id: str,
        input_digest: str,
        brief: ReportBrief,
    ) -> CertifiedDeliveryStatus:
        return self._certified.put_brief(run_id, brief, input_digest)

    def request_research_reopen(
        self,
        run_id: str,
        input_digest: str,
        rationale: str,
    ) -> CertifiedDeliveryStatus:
        return self._certified.request_research_reopen(
            run_id, rationale, input_digest
        )


class ReportAuthoringCapabilities:
    """Manuscript realization authority for the current frozen Brief."""

    def __init__(
        self,
        delivery: DeliveryCapabilities,
        certified: CertifiedReportDelivery,
    ) -> None:
        self._delivery = delivery
        self._certified = certified

    def get_input(self, run_id: str) -> ReportAuthoringInput:
        return self._certified.authoring_input(run_id)

    def inspect(
        self, run_id: str, basis_revision: int, refs: tuple[str, ...]
    ) -> InspectResult:
        return self._delivery.inspect(run_id, basis_revision, refs)

    def read_source(
        self,
        run_id: str,
        basis_revision: int,
        paper_ref: str,
        locator: SourceLocator | None = None,
    ) -> ReadSourceResult:
        return self._delivery.read_source(
            run_id, basis_revision, paper_ref, locator
        )

    def submit_manuscript(
        self,
        run_id: str,
        input_digest: str,
        manuscript: ReportManuscript,
    ) -> CertifiedDeliveryStatus:
        return self._certified.put_manuscript(run_id, manuscript, input_digest)

    def submit_brief_insufficient(
        self,
        run_id: str,
        input_digest: str,
        feedback: tuple[BriefRepairFeedback, ...],
    ) -> CertifiedDeliveryStatus:
        return self._certified.submit_brief_insufficient(
            run_id, feedback, input_digest
        )


class BlindReaderCapabilities:
    """Phase-1 Reader Surface projection and frozen Blind Read submission."""

    def __init__(self, certified: CertifiedReportDelivery) -> None:
        self._certified = certified

    def get_input(self, run_id: str) -> BlindReaderInput:
        return self._certified.blind_reader_input(run_id)

    def _preview(self, run_id: str) -> ReaderPreviewResult:
        """Deprecated adapter projection; production readers use ``get_input``."""

        return self._certified.render_reader_preview(run_id)

    def submit(
        self,
        run_id: str,
        input_digest: str,
        blind_read: BlindReadResult,
    ) -> CertifiedDeliveryStatus:
        return self._certified.submit_blind_read(
            run_id, blind_read, input_digest
        )


class BriefCheckReaderCapabilities:
    """Phase-2 attribution over only frozen Blind Read, Brief, and Contract."""

    def __init__(self, certified: CertifiedReportDelivery) -> None:
        self._certified = certified

    def get_input(self, run_id: str) -> BriefCheckInput:
        return self._certified.brief_check_input(run_id)

    def submit(
        self,
        run_id: str,
        input_digest: str,
        review: ReportReviewResult,
    ) -> CertifiedDeliveryStatus:
        return self._certified.submit_reader_review(
            run_id, review, input_digest
        )


class IntegrityReviewerCapabilities:
    """Research-fidelity verification with no search or Research mutation."""

    def __init__(
        self,
        delivery: DeliveryCapabilities,
        certified: CertifiedReportDelivery,
    ) -> None:
        self._delivery = delivery
        self._certified = certified

    def get_input(self, run_id: str) -> IntegrityReviewInput:
        return self._certified.integrity_input(run_id)

    def inspect(
        self, run_id: str, basis_revision: int, refs: tuple[str, ...]
    ) -> InspectResult:
        return self._delivery.inspect(run_id, basis_revision, refs)

    def read_source(
        self,
        run_id: str,
        basis_revision: int,
        paper_ref: str,
        locator: SourceLocator | None = None,
    ) -> ReadSourceResult:
        return self._delivery.read_source(
            run_id, basis_revision, paper_ref, locator
        )

    def submit(
        self,
        run_id: str,
        input_digest: str,
        review: ResearchIntegrityReview,
    ) -> CertifiedDeliveryStatus:
        return self._certified.submit_integrity_review(
            run_id, review, input_digest
        )


class DeliveryOrchestratorCapabilities:
    """Narrow lifecycle and certification routing authority for Main."""

    def __init__(
        self,
        delivery: DeliveryCapabilities,
        certified: CertifiedReportDelivery,
    ) -> None:
        self._delivery = delivery
        self._certified = certified

    def status(self, run_id: str) -> CertifiedDeliveryStatus:
        return self._certified.status(run_id)

    def reopen_research(
        self, run_id: str, expected_revision: int
    ) -> ReopenResearchResult:
        self._certified.require_research_reopen(run_id)
        return self._delivery.reopen_research(run_id, expected_revision)

    def render_certified(self, run_id: str) -> CertifiedReportRenderResult:
        return self._certified.render_certified(run_id)

    def publish_certified(
        self, run_id: str, expected_revision: int
    ) -> PublishReportResult:
        return self._certified.publish_certified(run_id, expected_revision)

    def validate(self, run_id: str) -> DeliveryValidationResult:
        return self._delivery.validate_delivery(run_id)

    def close(self, run_id: str, expected_revision: int) -> CloseRunResult:
        return self._delivery.close_run(run_id, expected_revision)
