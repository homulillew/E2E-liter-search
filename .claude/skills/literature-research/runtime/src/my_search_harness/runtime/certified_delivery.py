"""Persisted certified delivery with version-bound publication gates.

Claude Code supplies semantic work products across CLI calls.  This module
owns their deterministic order, freshness and certification in workspace
Runtime persistence.  Nothing here is ResearchRun state or a published artifact.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass, fields, is_dataclass
from enum import Enum, StrEnum
from pathlib import Path
from typing import Mapping

from filelock import FileLock

from my_search_harness.domain.model import SourceLocator
from my_search_harness.domain.validation import validate_ref

from .capabilities import DeliveryCapabilities
from .citations import DeterministicCitationRenderer
from .context import DeliveryView
from .delivery import PublishReportResult, _ReportPublicationAuthorization
from .reporting import (
    AuthoringRepairContext,
    BlindReaderInput,
    BlindReadResult,
    BriefCheckInput,
    BriefRepairContext,
    BriefRepairFeedback,
    CitationReference,
    IntegrityDisposition,
    IntegrityPass,
    IntegrityReviewInput,
    LocalReportCaptureSink,
    ReaderIssue,
    ReaderPass,
    RepairTarget,
    ReportAuthoringContext,
    ReportAuthoringInput,
    ReportBrief,
    ReportConstructionContext,
    ReportConstructionInput,
    ReportManuscript,
    ReportReviewResult,
    ResearchIntegrityReview,
    blind_read_digest,
    brief_digest,
    delivery_basis_key,
    delivery_input_digest,
    manuscript_digest,
    validate_blind_read,
    validate_brief_repair_feedback,
    validate_integrity_review,
    validate_report_brief,
    validate_report_manuscript,
    require_reading_guide,
    validate_report_review,
)


class CertifiedDeliveryError(RuntimeError):
    """A staged Delivery command violated ordering or certification."""


class _PendingAction(StrEnum):
    """Runtime-only repair obligation; never part of ResearchRun state."""

    NONE = "NONE"
    MANUSCRIPT_REPAIR_REQUIRED = "MANUSCRIPT_REPAIR_REQUIRED"
    BRIEF_REBUILD_REQUIRED = "BRIEF_REBUILD_REQUIRED"
    RESEARCH_REOPEN_REQUIRED = "RESEARCH_REOPEN_REQUIRED"


@dataclass(slots=True, frozen=True, kw_only=True)
class CertifiedDeliveryStatus:
    run_id: str
    stage: str
    delivery_basis_key: str
    brief_digest: str | None
    manuscript_digest: str | None
    blind_read_digest: str | None
    reader_pass: ReaderPass | None
    integrity_pass: IntegrityPass | None
    rendered: bool
    published: bool
    pending_action: str


@dataclass(slots=True, frozen=True, kw_only=True)
class ReportSessionView:
    """Read-only typed projection of persisted Delivery work products.

    This value supports host/orchestrator recovery inside active DELIVERY. It
    is not a lifecycle stage and does not weaken the Fresh Reader input
    boundary.
    """

    delivery_basis_key: str

    brief: ReportBrief | None
    brief_digest: str | None

    manuscript: ReportManuscript | None
    manuscript_digest: str | None

    blind_read: BlindReadResult | None
    blind_read_digest: str | None

    reader_review: ReportReviewResult | None
    reader_pass: ReaderPass | None

    integrity_review: ResearchIntegrityReview | None
    integrity_pass: IntegrityPass | None

    rendered: bool
    published: bool
    pending_action: str


@dataclass(slots=True, frozen=True, kw_only=True)
class CertifiedReportRenderResult:
    content: str
    content_sha256: str
    brief_digest: str
    manuscript_digest: str
    html_content_sha256: str


@dataclass(slots=True, frozen=True, kw_only=True)
class ReaderPreviewResult:
    """Read-only citation projection bound to the source work-product versions."""

    content: str
    brief_digest: str
    manuscript_digest: str


class CertifiedReportDelivery:
    """Production orchestrator for Claude-driven staged report delivery."""

    _SCHEMA_VERSION = 7
    _OLDER_SCHEMA_MESSAGE = (
        "report delivery session uses an older schema and must rebuild "
        "the Report Brief"
    )

    def __init__(
        self,
        workspace_root: str | Path,
        delivery: DeliveryCapabilities,
    ) -> None:
        self._workspace_root = Path(workspace_root)
        self._delivery = delivery
        self._captures = LocalReportCaptureSink(self._workspace_root / "scratch")
        self._renderer = DeterministicCitationRenderer()

    def construction_input(self, run_id: str) -> ReportConstructionInput:
        """Build the authoritative staged input for a Constructor invocation."""

        context = self._delivery.report_construction_context(run_id)
        basis_key = delivery_basis_key(context.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_if_exists(
                run_id, basis_key, context.state_revision
            )
            return self._construction_input_from(context, basis_key, session)

    def _construction_input_from(
        self,
        context: ReportConstructionContext,
        basis_key: str,
        session: Mapping[str, object] | None,
    ) -> ReportConstructionInput:
        repair: BriefRepairContext | None = None
        if session is None:
            digest = delivery_input_digest(
                {
                    "delivery_basis_key": basis_key,
                    "construction_context": context,
                    "repair": None,
                }
            )
            return ReportConstructionInput(
                delivery_basis_key=basis_key,
                input_digest=digest,
                context=context,
            )
        self._require_action_allowed(session, "put-report-brief")
        if self._pending_action(session) is _PendingAction.BRIEF_REBUILD_REQUIRED:
            repair = BriefRepairContext(
                previous_brief=self._require_brief(session),
                feedback=self._brief_repair_feedback(session),
            )
        digest = delivery_input_digest(
            {
                "delivery_basis_key": basis_key,
                "construction_context": context,
                "current_brief_digest": session.get("brief_digest"),
                "repair": repair,
            }
        )
        return ReportConstructionInput(
            delivery_basis_key=basis_key,
            input_digest=digest,
            context=context,
            repair=repair,
        )

    def authoring_context(self, run_id: str) -> ReportAuthoringContext:
        """Build the thin realization projection for an Authoring invocation."""

        return self._delivery.report_authoring_context(run_id)

    def authoring_input(self, run_id: str) -> ReportAuthoringInput:
        """Build the exact version-bound input for one Author invocation."""

        context = self._delivery.report_authoring_context(run_id)
        basis_key = delivery_basis_key(context.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            return self._authoring_input_from(context, basis_key, session)

    def _authoring_input_from(
        self,
        context: ReportAuthoringContext,
        basis_key: str,
        session: Mapping[str, object],
    ) -> ReportAuthoringInput:
        self._require_action_allowed(session, "put-report-manuscript")
        brief = self._require_brief(session)
        b_digest = brief_digest(brief)
        repair: AuthoringRepairContext | None = None
        if self._pending_action(session) is _PendingAction.MANUSCRIPT_REPAIR_REQUIRED:
            previous = self._require_manuscript(session)
            repair = AuthoringRepairContext(
                previous_manuscript=previous,
                previous_manuscript_digest=manuscript_digest(previous),
                feedback=self._manuscript_repair_feedback(session),
            )
        digest = delivery_input_digest(
            {
                "delivery_basis_key": basis_key,
                "brief_digest": b_digest,
                "current_manuscript_digest": session.get("manuscript_digest"),
                "authoring_context": context,
                "repair": repair,
            }
        )
        return ReportAuthoringInput(
            delivery_basis_key=basis_key,
            input_digest=digest,
            context=context,
            brief=brief,
            brief_digest=b_digest,
            repair=repair,
        )

    def blind_reader_input(self, run_id: str) -> BlindReaderInput:
        """Render the Phase-1 Reader Surface without exposing its source inputs."""

        view = self._delivery.view(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            return self._blind_reader_input_from(view, basis_key, session)

    def _blind_reader_input_from(
        self,
        view: DeliveryView,
        basis_key: str,
        session: Mapping[str, object],
    ) -> BlindReaderInput:
        self._require_action_allowed(session, "submit-blind-review")
        brief = self._require_brief(session)
        manuscript = self._require_manuscript(session)
        surface = self._renderer.render(view, manuscript)
        if not surface.strip():
            raise CertifiedDeliveryError("citation renderer returned empty preview")
        m_digest = manuscript_digest(manuscript)
        contract = getattr(view, "contract", None)
        deliverable_description = getattr(contract, "deliverable_description", None)
        if not isinstance(deliverable_description, str):
            raise CertifiedDeliveryError("invalid Blind Reader delivery context")
        digest = delivery_input_digest(
            {
                "delivery_basis_key": basis_key,
                "manuscript_digest": m_digest,
                "reader_surface": surface,
                "deliverable_description": deliverable_description,
                "audience": brief.audience,
            }
        )
        return BlindReaderInput(
            deliverable_description=deliverable_description,
            audience=brief.audience,
            reader_surface=surface,
            manuscript_digest=m_digest,
            input_digest=digest,
        )

    def brief_check_input(self, run_id: str) -> BriefCheckInput:
        """Build Phase-2 input without Manuscript or Reader Surface."""

        view = self._delivery.view(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            return self._brief_check_input_from(view, basis_key, session)

    def _brief_check_input_from(
        self,
        view: DeliveryView,
        basis_key: str,
        session: Mapping[str, object],
    ) -> BriefCheckInput:
        self._require_action_allowed(session, "submit-reader-review")
        brief = self._require_brief(session)
        manuscript = self._require_manuscript(session)
        blind = self._require_blind_read(session)
        b_digest = brief_digest(brief)
        m_digest = manuscript_digest(manuscript)
        frozen_digest = blind_read_digest(blind)
        if session.get("blind_read_digest") != frozen_digest:
            raise CertifiedDeliveryError("stored Blind Read digest is stale")
        contract = getattr(view, "contract", None)
        if contract is None:
            raise CertifiedDeliveryError("invalid Brief Check delivery context")
        digest = delivery_input_digest(
            {
                "delivery_basis_key": basis_key,
                "blind_read_digest": frozen_digest,
                "brief_digest": b_digest,
                "manuscript_digest": m_digest,
                "contract": contract,
            }
        )
        return BriefCheckInput(
            frozen_blind_read=blind,
            blind_read_digest=frozen_digest,
            brief=brief,
            brief_digest=b_digest,
            contract=contract,
            manuscript_digest=m_digest,
            input_digest=digest,
        )

    def integrity_input(self, run_id: str) -> IntegrityReviewInput:
        """Build research-fidelity input without Fresh Reader reasoning."""

        view = self._delivery.view(run_id)
        context = self._delivery.report_authoring_context(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            return self._integrity_input_from(view, context, basis_key, session)

    def _integrity_input_from(
        self,
        view: DeliveryView,
        context: ReportAuthoringContext,
        basis_key: str,
        session: Mapping[str, object],
    ) -> IntegrityReviewInput:
        self._require_action_allowed(session, "submit-integrity-review")
        brief = self._require_brief(session)
        manuscript = self._require_manuscript(session)
        reader_pass = self._reader_pass(session)
        b_digest = brief_digest(brief)
        m_digest = manuscript_digest(manuscript)
        if (
            reader_pass.brief_digest != b_digest
            or reader_pass.manuscript_digest != m_digest
        ):
            raise CertifiedDeliveryError(
                "Integrity input requires a matching current Reader PASS"
            )
        contract = getattr(view, "contract", None)
        if contract is None:
            raise CertifiedDeliveryError("invalid Integrity delivery context")
        digest = delivery_input_digest(
            {
                "delivery_basis_key": basis_key,
                "brief_digest": b_digest,
                "manuscript_digest": m_digest,
                "accepted_delivery_context": context,
            }
        )
        return IntegrityReviewInput(
            delivery_basis_key=basis_key,
            brief=brief,
            brief_digest=b_digest,
            manuscript=manuscript,
            manuscript_digest=m_digest,
            contract=contract,
            accepted_delivery_context=context,
            input_digest=digest,
        )

    def session_view(self, run_id: str) -> ReportSessionView:
        """Recover current Delivery work products without mutating Runtime."""

        with self._session_lock(run_id):
            session = self._load_current(run_id)
            return self._session_view_from(session)

    def _session_view_from(self, session: Mapping[str, object]) -> ReportSessionView:
        brief = _optional_mapping(session, "brief")
        manuscript = _optional_mapping(session, "manuscript")
        blind_read = _optional_mapping(session, "blind_read")
        reader_review = _optional_mapping(session, "reader_review")
        integrity_review = _optional_mapping(session, "integrity_review")
        reader_pass = _optional_mapping(session, "reader_pass")
        integrity_pass = _optional_mapping(session, "integrity_pass")
        return ReportSessionView(
            delivery_basis_key=self._required_string(session, "delivery_basis_key"),
            brief=_brief_from(brief) if brief is not None else None,
            brief_digest=_optional_mapping_string(session, "brief_digest"),
            manuscript=(
                _manuscript_from(manuscript) if manuscript is not None else None
            ),
            manuscript_digest=_optional_mapping_string(
                session, "manuscript_digest"
            ),
            blind_read=(
                _blind_read_from(blind_read) if blind_read is not None else None
            ),
            blind_read_digest=_optional_mapping_string(
                session, "blind_read_digest"
            ),
            reader_review=(
                _report_review_from(reader_review)
                if reader_review is not None
                else None
            ),
            reader_pass=(
                self._reader_pass(session) if reader_pass is not None else None
            ),
            integrity_review=(
                _integrity_review_from(integrity_review)
                if integrity_review is not None
                else None
            ),
            integrity_pass=(
                self._integrity_pass(session) if integrity_pass is not None else None
            ),
            rendered=isinstance(session.get("rendered"), Mapping),
            published=isinstance(session.get("published"), Mapping),
            pending_action=self._pending_action(session).value,
        )

    def put_brief(
        self,
        run_id: str,
        brief: ReportBrief,
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        action = "constructor_submit_brief"
        view = self._delivery.view(run_id)
        context = self._delivery.report_construction_context(run_id)
        validate_report_brief(view, brief)
        b_digest = brief_digest(brief)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            existing = self._load_if_exists(
                run_id, basis_key, context.state_revision
            )
            if existing is not None:
                retried = self._submission_retry(
                    run_id, existing, action, input_digest, brief
                )
                if retried is not None:
                    return retried
            current_input = self._construction_input_from(
                context, basis_key, existing
            )
            self._require_input_digest(
                input_digest, current_input.input_digest, "Constructor"
            )
            if existing is not None:
                self._require_action_allowed(existing, "put-report-brief")
                pending = self._pending_action(existing)
                if (
                    pending is _PendingAction.BRIEF_REBUILD_REQUIRED
                    and existing.get("brief_digest") == b_digest
                ):
                    raise CertifiedDeliveryError(
                        "pending repair requires a new Report Brief version"
                    )
            session = self._empty_session(basis_key)
            if existing is not None:
                prior_submissions = existing.get("submissions")
                if not isinstance(prior_submissions, dict):
                    raise CertifiedDeliveryError(
                        "report delivery submission ledger is invalid"
                    )
                session["submissions"] = dict(prior_submissions)
            session["brief"] = _jsonable(brief)
            session["brief_digest"] = b_digest
            status = self._status(run_id, "BRIEF_ACCEPTED", session)
            self._record_submission(
                session, action, input_digest, brief, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(run_id, "report_brief.json", _pretty(brief))
        return status

    def request_research_reopen(
        self,
        run_id: str,
        rationale: str,
        input_digest: str,
    ) -> CertifiedDeliveryStatus:
        """Persist Constructor's deficiency request without changing lifecycle."""

        if not isinstance(rationale, str) or not rationale.strip():
            raise CertifiedDeliveryError("research reopen rationale must be non-empty")
        action = "constructor_request_research_reopen"
        normalized_rationale = rationale.strip()
        context = self._delivery.report_construction_context(run_id)
        basis_key = delivery_basis_key(context.delivery_basis)
        with self._session_lock(run_id):
            existing = self._load_if_exists(
                run_id, basis_key, context.state_revision
            )
            if existing is not None:
                retried = self._submission_retry(
                    run_id,
                    existing,
                    action,
                    input_digest,
                    normalized_rationale,
                )
                if retried is not None:
                    return retried
            current_input = self._construction_input_from(
                context, basis_key, existing
            )
            self._require_input_digest(
                input_digest, current_input.input_digest, "Constructor"
            )
            if existing is not None and self._pending_action(existing) not in {
                _PendingAction.BRIEF_REBUILD_REQUIRED,
                _PendingAction.NONE,
            }:
                raise CertifiedDeliveryError(
                    "Constructor cannot request Research reopen in this stage"
                )
            if (
                existing is not None
                and self._pending_action(existing) is _PendingAction.NONE
                and self._stage_for(existing) != "CONSTRUCTION_REQUIRED"
            ):
                raise CertifiedDeliveryError(
                    "Constructor cannot request Research reopen after Brief acceptance"
                )
            session = (
                dict(existing) if existing is not None else self._empty_session(basis_key)
            )
            session["research_reopen_request"] = normalized_rationale
            session["pending_action"] = _PendingAction.RESEARCH_REOPEN_REQUIRED.value
            session["rendered"] = None
            session["published"] = None
            status = self._status(run_id, "RESEARCH_REOPEN_REQUESTED", session)
            self._record_submission(
                session,
                action,
                input_digest,
                normalized_rationale,
                status,
            )
            self._save_locked(run_id, session)
            return status

    def status(self, run_id: str) -> CertifiedDeliveryStatus:
        """Return the narrow routing status needed by the Main orchestrator."""

        view = self._delivery.view(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_if_exists(
                run_id, basis_key, view.state_revision
            )
            if session is None:
                session = self._empty_session(basis_key)
                stage = "CONSTRUCTION_REQUIRED"
            else:
                stage = self._stage_for(session)
            return self._status(run_id, stage, session)

    def require_research_reopen(self, run_id: str) -> None:
        """Fail closed unless a role has routed this Delivery back to Research."""

        with self._session_lock(run_id):
            session = self._load_current(run_id)
            if self._pending_action(session) is not _PendingAction.RESEARCH_REOPEN_REQUIRED:
                raise CertifiedDeliveryError(
                    "Research reopen requires a Constructor or Integrity request"
                )

    def submit_brief_insufficient(
        self,
        run_id: str,
        feedback: tuple[BriefRepairFeedback, ...],
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        """Route Authoring's neutral Brief insufficiency back to Constructor."""

        action = "authoring_submit_brief_insufficient"
        validate_brief_repair_feedback(feedback)
        context = self._delivery.report_authoring_context(run_id)
        basis_key = delivery_basis_key(context.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            retried = self._submission_retry(
                run_id, session, action, input_digest, feedback
            )
            if retried is not None:
                return retried
            current_input = self._authoring_input_from(context, basis_key, session)
            self._require_input_digest(
                input_digest, current_input.input_digest, "Author"
            )
            self._require_action_allowed(session, "submit-brief-insufficient")
            brief = self._require_brief(session)
            session["brief_repair_feedback"] = _jsonable(feedback)
            session["manuscript"] = None
            session["manuscript_digest"] = None
            self._clear_from(session, "blind_read")
            session["pending_action"] = _PendingAction.BRIEF_REBUILD_REQUIRED.value
            status = self._status(run_id, "BRIEF_REBUILD_REQUIRED", session)
            self._record_submission(
                session, action, input_digest, feedback, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(
            run_id,
            f"brief_repair_feedback_{brief_digest(brief)[:12]}.json",
            _pretty(feedback),
        )
        return status

    def put_manuscript(
        self,
        run_id: str,
        manuscript: ReportManuscript,
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        action = "authoring_submit_manuscript"
        context = self._delivery.report_authoring_context(run_id)
        basis_key = delivery_basis_key(context.delivery_basis)
        validate_report_manuscript(manuscript)
        require_reading_guide(manuscript)
        self._renderer.audit(self._delivery.view(run_id), manuscript)
        new_digest = manuscript_digest(manuscript)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            retried = self._submission_retry(
                run_id, session, action, input_digest, manuscript
            )
            if retried is not None:
                return retried
            current_input = self._authoring_input_from(context, basis_key, session)
            self._require_input_digest(
                input_digest, current_input.input_digest, "Author"
            )
            self._require_action_allowed(session, "put-report-manuscript")
            self._require_brief(session)
            pending = self._pending_action(session)
            if (
                pending is _PendingAction.MANUSCRIPT_REPAIR_REQUIRED
                and session.get("manuscript_digest") == new_digest
            ):
                raise CertifiedDeliveryError(
                    "pending repair requires a new Report Manuscript version"
                )
            name = (
                "manuscript_post_revision.md"
                if session.get("manuscript") is not None
                else "manuscript_pre_reader.md"
            )
            session["manuscript"] = _jsonable(manuscript)
            session["manuscript_digest"] = new_digest
            self._clear_from(session, "blind_read")
            session["pending_action"] = _PendingAction.NONE.value
            status = self._status(run_id, "MANUSCRIPT_ACCEPTED", session)
            self._record_submission(
                session, action, input_digest, manuscript, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(run_id, name, manuscript.markdown)
        return status

    def render_reader_preview(self, run_id: str) -> ReaderPreviewResult:
        """Render reader-facing citations without persistence or certification."""

        session = self._load_current(run_id)
        self._require_action_allowed(session, "render-reader-preview")
        brief = self._require_brief(session)
        manuscript = self._require_manuscript(session)
        content = self._renderer.render(self._delivery.view(run_id), manuscript)
        if not content.strip():
            raise CertifiedDeliveryError("citation renderer returned empty preview")
        return ReaderPreviewResult(
            content=content,
            brief_digest=brief_digest(brief),
            manuscript_digest=manuscript_digest(manuscript),
        )

    def submit_blind_read(
        self,
        run_id: str,
        blind: BlindReadResult,
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        action = "blind_reader_submit"
        view = self._delivery.view(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            retried = self._submission_retry(
                run_id, session, action, input_digest, blind
            )
            if retried is not None:
                return retried
            current_input = self._blind_reader_input_from(view, basis_key, session)
            self._require_input_digest(
                input_digest, current_input.input_digest, "Blind Reader"
            )
            self._require_action_allowed(session, "submit-blind-review")
            manuscript = self._require_manuscript(session)
            m_digest = manuscript_digest(manuscript)
            validate_blind_read(blind, m_digest)
            frozen_digest = blind_read_digest(blind)
            session["blind_read"] = _jsonable(blind)
            session["blind_read_digest"] = frozen_digest
            self._clear_from(session, "reader_review")
            status = self._status(run_id, "BLIND_READ_FROZEN", session)
            self._record_submission(
                session, action, input_digest, blind, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(
            run_id, f"blind_review_{m_digest[:12]}.json", _pretty(blind)
        )
        return status

    def submit_reader_review(
        self,
        run_id: str,
        review: ReportReviewResult,
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        action = "brief_check_submit"
        view = self._delivery.view(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            retried = self._submission_retry(
                run_id, session, action, input_digest, review
            )
            if retried is not None:
                return retried
            current_input = self._brief_check_input_from(view, basis_key, session)
            self._require_input_digest(
                input_digest, current_input.input_digest, "Brief-check Reader"
            )
            self._require_action_allowed(session, "submit-reader-review")
            brief = self._require_brief(session)
            manuscript = self._require_manuscript(session)
            frozen_blind = self._require_blind_read(session)
            frozen_digest = self._required_string(session, "blind_read_digest")
            b_digest = brief_digest(brief)
            m_digest = manuscript_digest(manuscript)
            validate_blind_read(frozen_blind, m_digest)
            if blind_read_digest(frozen_blind) != frozen_digest:
                raise CertifiedDeliveryError("stored Blind Read digest is stale")
            if frozen_blind.blocking_issues and review.repair_target is None:
                raise CertifiedDeliveryError(
                    "Phase 2 cannot PASS while the frozen Blind Read has blocking issues"
                )
            if not frozen_blind.blocking_issues and review.repair_target is not None:
                raise CertifiedDeliveryError(
                    "Phase 2 cannot attribute repair without a Phase-1 blocking issue"
                )
            validate_report_review(review, frozen_blind, b_digest, m_digest)
            session["reader_review"] = _jsonable(review)
            if review.repair_target is None:
                session["reader_pass"] = _jsonable(
                    ReaderPass(
                        brief_digest=b_digest,
                        manuscript_digest=m_digest,
                    )
                )
                pending = _PendingAction.NONE
            else:
                session["reader_pass"] = None
                pending = self._pending_for_reader(review)
            self._clear_from(session, "integrity_review")
            session["pending_action"] = pending.value
            stage = "READER_PASS" if review.repair_target is None else "READER_BLOCKED"
            status = self._status(run_id, stage, session)
            self._record_submission(
                session, action, input_digest, review, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(
            run_id, f"reader_review_{m_digest[:12]}.json", _pretty(review)
        )
        return status

    def submit_integrity_review(
        self,
        run_id: str,
        review: ResearchIntegrityReview,
        input_digest: str | None = None,
    ) -> CertifiedDeliveryStatus:
        action = "integrity_submit"
        validate_integrity_review(review)
        view = self._delivery.view(run_id)
        context = self._delivery.report_authoring_context(run_id)
        basis_key = delivery_basis_key(view.delivery_basis)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            retried = self._submission_retry(
                run_id, session, action, input_digest, review
            )
            if retried is not None:
                return retried
            current_input = self._integrity_input_from(
                view, context, basis_key, session
            )
            self._require_input_digest(
                input_digest, current_input.input_digest, "Integrity Reviewer"
            )
            self._require_action_allowed(session, "submit-integrity-review")
            brief = self._require_brief(session)
            manuscript = self._require_manuscript(session)
            reader_pass = self._reader_pass(session)
            b_digest = brief_digest(brief)
            m_digest = manuscript_digest(manuscript)
            if (
                reader_pass.brief_digest != b_digest
                or reader_pass.manuscript_digest != m_digest
            ):
                raise CertifiedDeliveryError(
                    "Integrity review requires a matching current Reader PASS"
                )
            session["integrity_review"] = _jsonable(review)
            if review.disposition is IntegrityDisposition.PASS:
                session["integrity_pass"] = _jsonable(
                    IntegrityPass(
                        delivery_basis_key=self._required_string(
                            session, "delivery_basis_key"
                        ),
                        brief_digest=b_digest,
                        manuscript_digest=m_digest,
                    )
                )
                session["pending_action"] = _PendingAction.NONE.value
                stage = "INTEGRITY_PASS"
            else:
                session["integrity_pass"] = None
                session["reader_pass"] = None
                session["pending_action"] = self._pending_for_integrity(review).value
                stage = (
                    "RESEARCH_REOPEN_CONFIRMED"
                    if review.disposition is IntegrityDisposition.REOPEN_RESEARCH
                    else "INTEGRITY_REVISION_REQUIRED"
                )
            session["rendered"] = None
            status = self._status(run_id, stage, session)
            self._record_submission(
                session, action, input_digest, review, status
            )
            self._save_locked(run_id, session)
        self._captures.capture(
            run_id, f"integrity_review_{m_digest[:12]}.json", _pretty(review)
        )
        return status

    def render_certified(self, run_id: str) -> CertifiedReportRenderResult:
        from .html_report import DeterministicHtmlRenderer

        view = self._delivery.view(run_id)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            self._require_action_allowed(session, "render-certified-report")
            brief, manuscript, _, _ = self._require_certified(run_id, session)
            content = self._renderer.render(view, manuscript)
            if not content.strip():
                raise CertifiedDeliveryError("citation renderer returned empty content")
            content_sha256 = _text_digest(content)
            html_content = DeterministicHtmlRenderer().render(view, manuscript, content)
            if not isinstance(html_content, str) or not html_content.strip():
                raise CertifiedDeliveryError("HTML renderer returned empty content")
            html_sha256 = _text_digest(html_content)
            rendered_path = self._session_directory(run_id) / "rendered_report.md"
            self._write_atomic(rendered_path, content)
            self._write_atomic(rendered_path.with_suffix(".html"), html_content)
            session["rendered"] = {
                "content_sha256": content_sha256,
                "html_content_sha256": html_sha256,
                "brief_digest": brief_digest(brief),
                "manuscript_digest": manuscript_digest(manuscript),
            }
            self._save_locked(run_id, session)
            return CertifiedReportRenderResult(
                content=content,
                content_sha256=content_sha256,
                brief_digest=brief_digest(brief),
                manuscript_digest=manuscript_digest(manuscript),
                html_content_sha256=html_sha256,
            )

    def publish_certified(
        self, run_id: str, expected_revision: int
    ) -> PublishReportResult:
        view = self._delivery.view(run_id)
        with self._session_lock(run_id):
            session = self._load_current(run_id)
            self._require_action_allowed(session, "publish-certified-report")
            brief, manuscript, reader_pass, integrity_pass = self._require_certified(
                run_id, session
            )
            rendered = session.get("rendered")
            if not isinstance(rendered, Mapping):
                raise CertifiedDeliveryError(
                    "publish-certified-report requires render-certified-report first"
                )
            if not isinstance(rendered.get("html_content_sha256"), str):
                raise CertifiedDeliveryError(
                    "rendered report has no HTML receipt; run render-certified-report again"
                )
            rendered_path = self._session_directory(run_id) / "rendered_report.md"
            try:
                content = rendered_path.read_text(encoding="utf-8")
                html_content = rendered_path.with_suffix(".html").read_text(
                    encoding="utf-8"
                )
            except (OSError, UnicodeError) as exc:
                raise CertifiedDeliveryError(
                    "certified rendered report is unavailable"
                ) from exc
            b_digest = brief_digest(brief)
            m_digest = manuscript_digest(manuscript)
            if (
                rendered.get("content_sha256") != _text_digest(content)
                or rendered.get("html_content_sha256") != _text_digest(html_content)
                or rendered.get("brief_digest") != b_digest
                or rendered.get("manuscript_digest") != m_digest
            ):
                raise CertifiedDeliveryError(
                    "rendered report does not match the current certified versions"
                )
            result = self._delivery._publish_certified_report(
                run_id,
                expected_revision,
                content,
                _ReportPublicationAuthorization(
                    delivery_basis=view.delivery_basis,
                    publication_state_revision=expected_revision,
                    brief_digest=b_digest,
                    manuscript_digest=m_digest,
                    reader_brief_digest=reader_pass.brief_digest,
                    reader_manuscript_digest=reader_pass.manuscript_digest,
                    integrity_delivery_basis=view.delivery_basis,
                    integrity_brief_digest=integrity_pass.brief_digest,
                    integrity_manuscript_digest=integrity_pass.manuscript_digest,
                ),
                html_content=html_content,
            )
            session["published"] = {
                "state_revision": result.publication_state_revision,
                "content_sha256": result.content_sha256,
                "html_content_sha256": result.html_content_sha256,
                "brief_digest": result.brief_digest,
                "manuscript_digest": result.manuscript_digest,
                "reader_certification_sha256": (
                    result.reader_certification_sha256
                ),
                "integrity_certification_sha256": (
                    result.integrity_certification_sha256
                ),
            }
            self._save_locked(run_id, session)
            return result

    def _require_certified(
        self, run_id: str, session: dict[str, object]
    ) -> tuple[ReportBrief, ReportManuscript, ReaderPass, IntegrityPass]:
        brief = self._require_brief(session)
        manuscript = self._require_manuscript(session)
        reader_pass = self._reader_pass(session)
        integrity_pass = self._integrity_pass(session)
        b_digest = brief_digest(brief)
        m_digest = manuscript_digest(manuscript)
        basis_key = delivery_basis_key(self._delivery.view(run_id).delivery_basis)
        if session.get("brief_digest") != b_digest:
            raise CertifiedDeliveryError("stored Brief digest is stale")
        if session.get("manuscript_digest") != m_digest:
            raise CertifiedDeliveryError("stored Manuscript digest is stale")
        if (
            reader_pass.brief_digest != b_digest
            or reader_pass.manuscript_digest != m_digest
        ):
            raise CertifiedDeliveryError("Reader PASS is stale")
        if (
            integrity_pass.delivery_basis_key != basis_key
            or integrity_pass.brief_digest != b_digest
            or integrity_pass.manuscript_digest != m_digest
        ):
            raise CertifiedDeliveryError("Integrity PASS is stale")
        return brief, manuscript, reader_pass, integrity_pass

    def _load_current(self, run_id: str) -> dict[str, object]:
        session = self._load(run_id)
        view = self._delivery.view(run_id)
        current_key = delivery_basis_key(view.delivery_basis)
        if session.get("delivery_basis_key") != current_key:
            raise CertifiedDeliveryError(
                "Delivery session is stale for the current DeliveryBasis"
            )
        if self._published_for_prior_delivery(session, view.state_revision):
            raise CertifiedDeliveryError(
                "published report session belongs to a prior Delivery pass; "
                "rebuild the Report Brief"
            )
        return session

    def _load_if_exists(
        self,
        run_id: str,
        current_basis_key: str,
        state_revision: int,
    ) -> dict[str, object] | None:
        if not self._session_path(run_id).exists():
            return None
        try:
            session = self._load(run_id)
        except CertifiedDeliveryError as exc:
            if str(exc) == self._OLDER_SCHEMA_MESSAGE:
                return None
            raise
        if session.get("delivery_basis_key") != current_basis_key:
            return None
        if self._published_for_prior_delivery(session, state_revision):
            return None
        return session

    @staticmethod
    def _published_for_prior_delivery(
        session: Mapping[str, object], state_revision: int
    ) -> bool:
        published = session.get("published")
        if not isinstance(published, Mapping):
            return False
        published_revision = published.get("state_revision")
        if not isinstance(published_revision, int) or isinstance(
            published_revision, bool
        ):
            raise CertifiedDeliveryError("published snapshot revision is invalid")
        return published_revision != state_revision

    def _load(self, run_id: str) -> dict[str, object]:
        path = self._session_path(run_id)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise CertifiedDeliveryError(
                "report delivery session does not exist"
            ) from exc
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise CertifiedDeliveryError(
                "report delivery session is unreadable"
            ) from exc
        schema_version = (
            value.get("schema_version") if isinstance(value, dict) else None
        )
        if (
            isinstance(schema_version, int)
            and not isinstance(schema_version, bool)
            and schema_version < self._SCHEMA_VERSION
        ):
            raise CertifiedDeliveryError(self._OLDER_SCHEMA_MESSAGE)
        if not isinstance(value, dict) or schema_version != self._SCHEMA_VERSION:
            raise CertifiedDeliveryError("report delivery session is invalid")
        return value

    def _save_locked(self, run_id: str, session: dict[str, object]) -> None:
        """Persist a validated session while the caller holds its run lock."""

        self._write_atomic(
            self._session_path(run_id),
            json.dumps(session, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        )

    def _session_directory(self, run_id: str) -> Path:
        validate_ref(run_id, "run", "run_id")
        return self._workspace_root / "runs" / run_id / "delivery"

    def _session_path(self, run_id: str) -> Path:
        return self._session_directory(run_id) / "report_session.json"

    def _session_lock(self, run_id: str) -> FileLock:
        directory = self._session_directory(run_id)
        directory.mkdir(parents=True, exist_ok=True)
        return FileLock(directory / ".report_session.lock")

    @staticmethod
    def _write_atomic(path: Path, payload: str) -> None:
        temporary: Path | None = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                prefix=f".{path.name}.",
                suffix=".tmp",
                dir=path.parent,
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except BaseException as exc:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            if not isinstance(exc, OSError):
                raise
            raise CertifiedDeliveryError(
                "cannot persist report delivery session"
            ) from exc

    @staticmethod
    def _empty_session(basis_key: str) -> dict[str, object]:
        return {
            "schema_version": CertifiedReportDelivery._SCHEMA_VERSION,
            "delivery_basis_key": basis_key,
            "pending_action": _PendingAction.NONE.value,
            "brief": None,
            "brief_digest": None,
            "brief_repair_feedback": None,
            "research_reopen_request": None,
            "manuscript": None,
            "manuscript_digest": None,
            "blind_read": None,
            "blind_read_digest": None,
            "reader_review": None,
            "reader_pass": None,
            "integrity_review": None,
            "integrity_pass": None,
            "rendered": None,
            "published": None,
            "submissions": {},
        }

    @staticmethod
    def _clear_from(session: dict[str, object], field: str) -> None:
        order = (
            "blind_read",
            "reader_review",
            "integrity_review",
        )
        start = order.index(field)
        for item in order[start:]:
            session[item] = None
            if item == "blind_read":
                session["blind_read_digest"] = None
            if item == "reader_review":
                session["reader_pass"] = None
            if item == "integrity_review":
                session["integrity_pass"] = None
        session["rendered"] = None
        session["published"] = None

    @staticmethod
    def _pending_action(session: Mapping[str, object]) -> _PendingAction:
        raw = session.get("pending_action")
        if not isinstance(raw, str):
            raise CertifiedDeliveryError(
                "report delivery session has invalid pending_action"
            )
        try:
            return _PendingAction(raw)
        except ValueError as exc:
            raise CertifiedDeliveryError(
                "report delivery session has invalid pending_action"
            ) from exc

    @classmethod
    def _require_action_allowed(
        cls, session: Mapping[str, object], command: str
    ) -> None:
        if isinstance(session.get("published"), Mapping):
            raise CertifiedDeliveryError(
                f"{command} is blocked: the certified snapshot is already published"
            )
        pending = cls._pending_action(session)
        allowed = {
            _PendingAction.NONE: None,
            _PendingAction.MANUSCRIPT_REPAIR_REQUIRED: {
                "put-report-manuscript",
                "submit-brief-insufficient",
            },
            _PendingAction.BRIEF_REBUILD_REQUIRED: {"put-report-brief"},
            _PendingAction.RESEARCH_REOPEN_REQUIRED: set(),
        }[pending]
        if allowed is None or command in allowed:
            # Blind→Phase 2 staged lock: once a Blind Read is frozen and
            # before the matching Reader Review is submitted, no semantic
            # mutation may proceed — the frozen Blind must reach Phase 2.
            # Implemented on existing session facts; no new pending stage.
            if cls._blind_phase2_locked(session) and command not in {
                "submit-reader-review",
                "render-reader-preview",
            }:
                raise CertifiedDeliveryError(
                    f"{command} is blocked: a frozen Blind Read requires "
                    "submit-reader-review to complete Phase 2"
                )
            if pending is not _PendingAction.NONE:
                return
            if isinstance(session.get("integrity_pass"), Mapping):
                if command in {
                    "render-certified-report",
                    "publish-certified-report",
                }:
                    return
                raise CertifiedDeliveryError(
                    f"{command} is blocked after Integrity PASS"
                )
            return
        raise CertifiedDeliveryError(
            f"{command} is blocked by pending action {pending.value}"
        )

    @staticmethod
    def _blind_phase2_locked(session: Mapping[str, object]) -> bool:
        """True when a frozen Blind Read exists but no Reader Review yet."""
        return (
            session.get("blind_read") is not None
            and session.get("reader_review") is None
        )

    @staticmethod
    def _pending_for_reader(review: ReportReviewResult) -> _PendingAction:
        target = review.repair_target
        if target is RepairTarget.BRIEF:
            return _PendingAction.BRIEF_REBUILD_REQUIRED
        if target is RepairTarget.MANUSCRIPT:
            return _PendingAction.MANUSCRIPT_REPAIR_REQUIRED
        raise CertifiedDeliveryError("Reader review carries no repair target")

    @staticmethod
    def _brief_repair_feedback(
        session: Mapping[str, object],
    ) -> tuple[BriefRepairFeedback, ...]:
        """Adapt stored downstream review into neutral Constructor feedback."""

        submitted = session.get("brief_repair_feedback")
        if submitted is not None:
            if not isinstance(submitted, list) or not submitted:
                raise CertifiedDeliveryError("stored Brief repair feedback is invalid")
            submitted_feedback = tuple(
                _brief_repair_feedback_from(raw) for raw in submitted
            )
            validate_brief_repair_feedback(submitted_feedback)
            return submitted_feedback

        reader = session.get("reader_review")
        if isinstance(reader, Mapping):
            if reader.get("repair_target") == RepairTarget.BRIEF.value:
                return CertifiedReportDelivery._reader_repair_feedback(session)

        integrity = session.get("integrity_review")
        if isinstance(integrity, Mapping):
            if integrity.get("revise_target") != RepairTarget.BRIEF.value:
                raise CertifiedDeliveryError(
                    "stored Integrity review does not require Brief repair"
                )
            raw_issues = integrity.get("issues")
            issues = _strings_from(raw_issues, "Integrity issues")
            if issues:
                return tuple(
                    BriefRepairFeedback(problem=issue)
                    for issue in issues
                )
        raise CertifiedDeliveryError(
            "Brief rebuild is pending but semantic repair feedback is unavailable"
        )

    @staticmethod
    def _manuscript_repair_feedback(
        session: Mapping[str, object],
    ) -> tuple[BriefRepairFeedback, ...]:
        reader = session.get("reader_review")
        if isinstance(reader, Mapping) and (
            reader.get("repair_target") == RepairTarget.MANUSCRIPT.value
        ):
            return CertifiedReportDelivery._reader_repair_feedback(session)
        integrity = session.get("integrity_review")
        if isinstance(integrity, Mapping) and (
            integrity.get("revise_target") == RepairTarget.MANUSCRIPT.value
        ):
            issues = _strings_from(integrity.get("issues"), "Integrity issues")
            if issues:
                return tuple(BriefRepairFeedback(problem=issue) for issue in issues)
        raise CertifiedDeliveryError(
            "Manuscript repair is pending but normalized feedback is unavailable"
        )

    @staticmethod
    def _reader_repair_feedback(
        session: Mapping[str, object],
    ) -> tuple[BriefRepairFeedback, ...]:
        """Preserve Phase-1 failure detail; Phase 2 only attributes ownership."""

        reader = session.get("reader_review")
        blind = session.get("blind_read")
        if not isinstance(reader, Mapping) or not isinstance(blind, Mapping):
            raise CertifiedDeliveryError(
                "Reader repair requires a frozen Blind Read and attribution"
            )
        rationale = _mapping_string(reader, "rationale")
        frozen = _blind_read_from(blind)
        if not frozen.blocking_issues:
            raise CertifiedDeliveryError(
                "Reader repair attribution has no Phase-1 blocking issue"
            )
        feedback = tuple(
            BriefRepairFeedback(
                problem=(
                    f"{issue.observation}\nReader effect: {issue.reader_effect}"
                ),
                location=issue.location,
                attribution_note=rationale,
            )
            for issue in frozen.blocking_issues
        )
        validate_brief_repair_feedback(feedback)
        return feedback

    @staticmethod
    def _require_input_digest(
        expected: str | None,
        current: str,
        role: str,
    ) -> None:
        if expected is None:
            return
        if not isinstance(expected, str) or not expected:
            raise CertifiedDeliveryError(f"{role} input_digest must be non-empty")
        if expected != current:
            raise CertifiedDeliveryError(
                f"{role} input is stale; call the role get_input tool again"
            )

    @staticmethod
    def _submission_payload_digest(action: str, payload: object) -> str:
        return delivery_input_digest({"action": action, "payload": payload})

    @staticmethod
    def _submission_key(action: str, input_digest: str) -> str:
        return f"{action}:{input_digest}"

    @classmethod
    def _submission_retry(
        cls,
        run_id: str,
        session: Mapping[str, object],
        action: str,
        input_digest: str | None,
        payload: object,
    ) -> CertifiedDeliveryStatus | None:
        if input_digest is None:
            return None
        submissions = session.get("submissions")
        if not isinstance(submissions, Mapping):
            raise CertifiedDeliveryError("report delivery submission ledger is invalid")
        record = submissions.get(cls._submission_key(action, input_digest))
        if record is None:
            return None
        if not isinstance(record, Mapping):
            raise CertifiedDeliveryError("report delivery submission receipt is invalid")
        if record.get("input_digest") != input_digest:
            return None
        payload_digest = cls._submission_payload_digest(action, payload)
        if record.get("payload_digest") != payload_digest:
            raise CertifiedDeliveryError(
                f"{action} conflicts with an already committed submission"
            )
        status = record.get("status")
        if not isinstance(status, Mapping):
            raise CertifiedDeliveryError("stored submission status is invalid")
        reader = _optional_mapping(status, "reader_pass")
        integrity = _optional_mapping(status, "integrity_pass")
        rendered = status.get("rendered")
        published = status.get("published")
        if not isinstance(rendered, bool) or not isinstance(published, bool):
            raise CertifiedDeliveryError("stored submission status flags are invalid")
        return CertifiedDeliveryStatus(
            run_id=run_id,
            stage=_mapping_string(status, "stage"),
            delivery_basis_key=_mapping_string(status, "delivery_basis_key"),
            brief_digest=_optional_stored_string(status, "brief_digest"),
            manuscript_digest=_optional_stored_string(status, "manuscript_digest"),
            blind_read_digest=_optional_stored_string(status, "blind_read_digest"),
            reader_pass=(
                ReaderPass(
                    brief_digest=_mapping_string(reader, "brief_digest"),
                    manuscript_digest=_mapping_string(reader, "manuscript_digest"),
                )
                if reader is not None
                else None
            ),
            integrity_pass=(
                IntegrityPass(
                    delivery_basis_key=_mapping_string(
                        integrity, "delivery_basis_key"
                    ),
                    brief_digest=_mapping_string(integrity, "brief_digest"),
                    manuscript_digest=_mapping_string(
                        integrity, "manuscript_digest"
                    ),
                )
                if integrity is not None
                else None
            ),
            rendered=rendered,
            published=published,
            pending_action=_mapping_string(status, "pending_action"),
        )

    @classmethod
    def _record_submission(
        cls,
        session: dict[str, object],
        action: str,
        input_digest: str | None,
        payload: object,
        status: CertifiedDeliveryStatus,
    ) -> None:
        if input_digest is None:
            return
        submissions = session.get("submissions")
        if not isinstance(submissions, dict):
            raise CertifiedDeliveryError("report delivery submission ledger is invalid")
        submissions[cls._submission_key(action, input_digest)] = {
            "input_digest": input_digest,
            "payload_digest": cls._submission_payload_digest(action, payload),
            "status": _jsonable(status),
        }

    @staticmethod
    def _stage_for(session: Mapping[str, object]) -> str:
        if isinstance(session.get("published"), Mapping):
            return "PUBLISHED"
        pending = CertifiedReportDelivery._pending_action(session)
        if pending is not _PendingAction.NONE:
            return pending.value
        if isinstance(session.get("integrity_pass"), Mapping):
            return "INTEGRITY_PASS"
        if isinstance(session.get("reader_pass"), Mapping):
            return "INTEGRITY_REQUIRED"
        if isinstance(session.get("blind_read"), Mapping):
            return "BRIEF_CHECK_REQUIRED"
        if isinstance(session.get("manuscript"), Mapping):
            return "BLIND_READ_REQUIRED"
        if isinstance(session.get("brief"), Mapping):
            return "AUTHORING_REQUIRED"
        return "CONSTRUCTION_REQUIRED"

    @staticmethod
    def _pending_for_integrity(review: ResearchIntegrityReview) -> _PendingAction:
        if review.disposition is IntegrityDisposition.REOPEN_RESEARCH:
            return _PendingAction.RESEARCH_REOPEN_REQUIRED
        if review.revise_target is RepairTarget.BRIEF:
            return _PendingAction.BRIEF_REBUILD_REQUIRED
        if review.revise_target is RepairTarget.MANUSCRIPT:
            return _PendingAction.MANUSCRIPT_REPAIR_REQUIRED
        raise CertifiedDeliveryError("Integrity repair carries no repair target")

    @staticmethod
    def _required_string(session: Mapping[str, object], name: str) -> str:
        value = session.get(name)
        if not isinstance(value, str) or not value:
            raise CertifiedDeliveryError(f"report delivery session lacks {name}")
        return value

    @staticmethod
    def _require_brief(session: Mapping[str, object]) -> ReportBrief:
        value = session.get("brief")
        if not isinstance(value, Mapping):
            raise CertifiedDeliveryError("put-report-brief is required first")
        return _brief_from(value)

    @staticmethod
    def _require_manuscript(session: Mapping[str, object]) -> ReportManuscript:
        value = session.get("manuscript")
        if not isinstance(value, Mapping):
            raise CertifiedDeliveryError("put-report-manuscript is required first")
        return _manuscript_from(value)

    @staticmethod
    def _require_blind_read(session: Mapping[str, object]) -> BlindReadResult:
        value = session.get("blind_read")
        if not isinstance(value, Mapping):
            raise CertifiedDeliveryError("submit-blind-review is required first")
        return _blind_read_from(value)

    @staticmethod
    def _reader_pass(session: Mapping[str, object]) -> ReaderPass:
        value = session.get("reader_pass")
        if not isinstance(value, Mapping):
            raise CertifiedDeliveryError("matching Reader PASS is required")
        return ReaderPass(
            brief_digest=_mapping_string(value, "brief_digest"),
            manuscript_digest=_mapping_string(value, "manuscript_digest"),
        )

    @staticmethod
    def _integrity_pass(session: Mapping[str, object]) -> IntegrityPass:
        value = session.get("integrity_pass")
        if not isinstance(value, Mapping):
            raise CertifiedDeliveryError("matching Integrity PASS is required")
        return IntegrityPass(
            delivery_basis_key=_mapping_string(value, "delivery_basis_key"),
            brief_digest=_mapping_string(value, "brief_digest"),
            manuscript_digest=_mapping_string(value, "manuscript_digest"),
        )

    @staticmethod
    def _status(
        run_id: str, stage: str, session: Mapping[str, object]
    ) -> CertifiedDeliveryStatus:
        reader = session.get("reader_pass")
        integrity = session.get("integrity_pass")
        return CertifiedDeliveryStatus(
            run_id=run_id,
            stage=stage,
            delivery_basis_key=CertifiedReportDelivery._required_string(
                session, "delivery_basis_key"
            ),
            brief_digest=_optional_mapping_string(session, "brief_digest"),
            manuscript_digest=_optional_mapping_string(session, "manuscript_digest"),
            blind_read_digest=_optional_mapping_string(session, "blind_read_digest"),
            reader_pass=(
                ReaderPass(
                    brief_digest=_mapping_string(reader, "brief_digest"),
                    manuscript_digest=_mapping_string(reader, "manuscript_digest"),
                )
                if isinstance(reader, Mapping)
                else None
            ),
            integrity_pass=(
                IntegrityPass(
                    delivery_basis_key=_mapping_string(integrity, "delivery_basis_key"),
                    brief_digest=_mapping_string(integrity, "brief_digest"),
                    manuscript_digest=_mapping_string(integrity, "manuscript_digest"),
                )
                if isinstance(integrity, Mapping)
                else None
            ),
            rendered=isinstance(session.get("rendered"), Mapping),
            published=isinstance(session.get("published"), Mapping),
            pending_action=CertifiedReportDelivery._pending_action(session).value,
        )


def _jsonable(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _jsonable(getattr(value, field.name)) for field in fields(value)
        }
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if isinstance(value, Mapping):
        return {str(key): _jsonable(item) for key, item in value.items()}
    return value


def _pretty(value: object) -> str:
    return json.dumps(_jsonable(value), ensure_ascii=False, indent=2, sort_keys=True)


def _text_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _mapping_string(value: Mapping[str, object], name: str) -> str:
    item = value.get(name)
    if not isinstance(item, str) or not item.strip():
        raise CertifiedDeliveryError(f"stored {name} is invalid")
    return item


def _optional_mapping_string(value: Mapping[str, object], name: str) -> str | None:
    item = value.get(name)
    if item is None:
        return None
    return _mapping_string(value, name)


def _optional_mapping(
    value: Mapping[str, object], name: str
) -> Mapping[str, object] | None:
    item = value.get(name)
    if item is None:
        return None
    if not isinstance(item, Mapping):
        raise CertifiedDeliveryError(f"stored {name} is invalid")
    return item


def _optional_stored_string(value: Mapping[str, object], name: str) -> str | None:
    """Read an explicitly stored nullable string and fail closed on bad types."""

    if name not in value:
        raise CertifiedDeliveryError(f"stored {name} is missing")
    item = value[name]
    if item is None:
        return None
    if not isinstance(item, str) or not item.strip():
        raise CertifiedDeliveryError(f"stored {name} is invalid")
    return item


def _brief_repair_feedback_from(value: object) -> BriefRepairFeedback:
    if not isinstance(value, Mapping):
        raise CertifiedDeliveryError("stored BriefRepairFeedback is invalid")
    return BriefRepairFeedback(
        problem=_mapping_string(value, "problem"),
        location=_optional_stored_string(value, "location"),
        attribution_note=_optional_stored_string(value, "attribution_note"),
    )


def _locator_from(value: object) -> SourceLocator | None:
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise CertifiedDeliveryError("stored locator is invalid")
    return SourceLocator(
        kind=_mapping_string(value, "kind"),
        value=_mapping_string(value, "value"),
    )


def _strings_from(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise CertifiedDeliveryError(f"stored {name} is invalid")
    return tuple(value)


def _nonempty_strings_from(value: object, name: str) -> tuple[str, ...]:
    result = _strings_from(value, name)
    if not result:
        raise CertifiedDeliveryError(f"stored {name} is invalid")
    return result


def _brief_from(value: Mapping[str, object]) -> ReportBrief:
    return ReportBrief(
        audience=_mapping_string(value, "audience"),
        promise=_mapping_string(value, "promise"),
        frame=_mapping_string(value, "frame"),
        arc=_mapping_string(value, "arc"),
        focus=_mapping_string(value, "focus"),
    )


def _manuscript_from(value: Mapping[str, object]) -> ReportManuscript:
    from .reading_guide import ReadingGuideError, reading_guide_from_mapping

    raw_citations = value.get("citations", [])
    if not isinstance(raw_citations, list):
        raise CertifiedDeliveryError("stored citations are invalid")
    citations: list[CitationReference] = []
    for raw in raw_citations:
        if not isinstance(raw, Mapping):
            raise CertifiedDeliveryError("stored citation is invalid")
        citations.append(
            CitationReference(
                citation_id=_mapping_string(raw, "citation_id"),
                paper_ref=_mapping_string(raw, "paper_ref"),
                locator=_locator_from(raw.get("locator")),
            )
        )
    try:
        return ReportManuscript(
            markdown=_mapping_string(value, "markdown"),
            citations=tuple(citations),
            reading_guide=(reading_guide_from_mapping(value["reading_guide"])
                           if value.get("reading_guide") is not None else None),
        )
    except (ReadingGuideError, ValueError) as exc:
        raise CertifiedDeliveryError(f"stored Report Manuscript is invalid: {exc}") from exc


def _blind_read_from(value: Mapping[str, object]) -> BlindReadResult:
    raw_issues = value.get("blocking_issues", [])
    if not isinstance(raw_issues, list):
        raise CertifiedDeliveryError("stored Blind Read blocking_issues are invalid")
    issues: list[ReaderIssue] = []
    for raw in raw_issues:
        if not isinstance(raw, Mapping):
            raise CertifiedDeliveryError("stored ReaderIssue is invalid")
        issues.append(
            ReaderIssue(
                observation=_mapping_string(raw, "observation"),
                reader_effect=_mapping_string(raw, "reader_effect"),
                location=_optional_stored_string(raw, "location"),
            )
        )
    return BlindReadResult(
        received_understanding=_mapping_string(value, "received_understanding"),
        manuscript_digest=_mapping_string(value, "manuscript_digest"),
        blocking_issues=tuple(issues),
    )


def _report_review_from(value: Mapping[str, object]) -> ReportReviewResult:
    raw_target = value.get("repair_target")
    if raw_target is None:
        repair_target = None
    elif isinstance(raw_target, str):
        try:
            repair_target = RepairTarget(raw_target)
        except ValueError as exc:
            raise CertifiedDeliveryError("stored repair_target is invalid") from exc
    else:
        raise CertifiedDeliveryError("stored repair_target is invalid")
    rationale = value.get("rationale")
    if not isinstance(rationale, str):
        raise CertifiedDeliveryError("stored rationale is invalid")
    return ReportReviewResult(
        blind_read_digest=_mapping_string(value, "blind_read_digest"),
        brief_digest=_mapping_string(value, "brief_digest"),
        manuscript_digest=_mapping_string(value, "manuscript_digest"),
        repair_target=repair_target,
        rationale=rationale,
    )


def _integrity_review_from(value: Mapping[str, object]) -> ResearchIntegrityReview:
    try:
        disposition = IntegrityDisposition(
            _mapping_string(value, "disposition")
        )
    except ValueError as exc:
        raise CertifiedDeliveryError("stored Integrity disposition is invalid") from exc
    raw_target = value.get("revise_target")
    if raw_target is None:
        revise_target = None
    elif isinstance(raw_target, str):
        try:
            revise_target = RepairTarget(raw_target)
        except ValueError as exc:
            raise CertifiedDeliveryError("stored revise_target is invalid") from exc
    else:
        raise CertifiedDeliveryError("stored revise_target is invalid")
    return ResearchIntegrityReview(
        disposition=disposition,
        issues=_strings_from(value.get("issues"), "Integrity issues"),
        revise_target=revise_target,
    )
