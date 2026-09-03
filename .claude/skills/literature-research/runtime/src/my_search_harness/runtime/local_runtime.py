"""Small local composition root for the complete runtime."""

from __future__ import annotations

from pathlib import Path

from .artifacts import LocalArtifactStore
from .audit import AuditSink
from .capabilities import (
    CompletionCheckerCapabilities,
    DeepReaderCapabilities,
    DeliveryCapabilities,
    ResearcherCapabilities,
    build_runtime_capabilities,
)
from .citations import DeterministicCitationRenderer
from .certified_delivery import CertifiedReportDelivery
from .completion_runtime import CompletionCheckRuntime
from .context import ContextLimits, ContextProjectionService
from .deepxiv import DeepXivPaperSearchProvider, DeepXivSourceAccessProvider
from .delivery_capabilities import (
    BlindReaderCapabilities,
    BriefCheckReaderCapabilities,
    DeliveryOrchestratorCapabilities,
    IntegrityReviewerCapabilities,
    ReportAuthoringCapabilities,
    ReportConstructorCapabilities,
    RunOrchestratorCapabilities,
)
from .paper_search import PaperSearchProvider
from .operational_usage import OperationalUsageStore
from .persistence import JsonResearchRunRepository
from .reading_work import ReadingWorkStore
from .reporting import (
    LocalReportCaptureSink,
    ReportConstructor,
    ReportPipeline,
    ReportReviewerFactory,
    ReportReviser,
    ReportWriter,
    ResearchIntegrityReviewer,
    load_report_writing_guide,
)
from .source_access import SourceAccessProvider
from .wiki import (
    LocalWikiPublisher,
    WikiProjectionService,
    WikiService,
)
from .wiki_error_book import WikiErrorBook, WikiErrorBookStore
from .wiki_validation import WikiValidationAttemptStore


def _read_guide(path: str | Path) -> str:
    """Load a Delivery authority guide as text without interpreting it.

    Mirrors ``load_report_writing_guide`` semantics: the pipeline validates
    non-emptiness, so a missing or empty guide fails fast here with a clear
    error rather than at pipeline construction.
    """

    guide_path = Path(path)
    try:
        text = guide_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"guide not found: {guide_path}") from exc
    if not text.strip():
        raise ValueError(f"guide is empty: {guide_path}")
    return text


class LocalV1Runtime:
    """Compose runtime capabilities over one local workspace without exposing storage."""

    def __init__(
        self,
        workspace_root: str | Path,
        *,
        paper_search_provider: PaperSearchProvider | None,
        source_access_provider: SourceAccessProvider | None,
        context_limits: ContextLimits = ContextLimits(),
        audit_sink: AuditSink | None = None,
        provider_concurrency: int = 4,
    ) -> None:
        root = Path(workspace_root)
        self._workspace_root = root
        repository = JsonResearchRunRepository(root / "runs")
        usage_store = OperationalUsageStore(repository.root)
        reading_work = ReadingWorkStore(root / "scratch")
        artifacts = LocalArtifactStore(repository.root)
        capabilities = build_runtime_capabilities(
            repository,
            artifacts,
            paper_search_provider=paper_search_provider,
            source_access_provider=source_access_provider,
            context_limits=context_limits,
            audit_sink=audit_sink,
            usage_store=usage_store,
            reading_work=reading_work,
            provider_concurrency=provider_concurrency,
        )
        self._repository = repository
        self._researcher = capabilities.researcher
        self._deep_reader = capabilities.deep_reader
        self._completion_checker = capabilities.completion_checker
        self._delivery = capabilities.delivery
        self._certified_report_delivery = CertifiedReportDelivery(root, self._delivery)
        self._report_constructor = ReportConstructorCapabilities(
            self._delivery, self._certified_report_delivery
        )
        self._report_authoring = ReportAuthoringCapabilities(
            self._delivery, self._certified_report_delivery
        )
        self._blind_reader = BlindReaderCapabilities(self._certified_report_delivery)
        self._brief_check_reader = BriefCheckReaderCapabilities(
            self._certified_report_delivery
        )
        self._integrity_reviewer = IntegrityReviewerCapabilities(
            self._delivery, self._certified_report_delivery
        )
        self._delivery_orchestrator = DeliveryOrchestratorCapabilities(
            self._delivery, self._certified_report_delivery
        )
        self._run_orchestrator = RunOrchestratorCapabilities(
            repository, self._certified_report_delivery
        )
        self._completion = CompletionCheckRuntime.from_capabilities(capabilities)
        wiki_root = root / "wiki"
        error_book_store = WikiErrorBookStore(wiki_root)
        attempt_store = WikiValidationAttemptStore(wiki_root)
        self._wiki = WikiService(
            WikiProjectionService(
                self._repository,
                ContextProjectionService(
                    self._repository,
                    limits=context_limits,
                    usage_store=usage_store,
                ),
            ),
            LocalWikiPublisher(wiki_root),
            WikiErrorBook(error_book_store),
            attempt_store,
        )

    @classmethod
    def from_deepxiv_env(
        cls,
        workspace_root: str | Path,
        *,
        context_limits: ContextLimits = ContextLimits(),
        audit_sink: AuditSink | None = None,
        provider_concurrency: int = 4,
    ) -> LocalV1Runtime:
        """Build the production external-I/O boundary from ``DEEPXIV_TOKEN``."""

        return cls(
            workspace_root,
            paper_search_provider=DeepXivPaperSearchProvider.from_env(),
            source_access_provider=DeepXivSourceAccessProvider.from_env(),
            context_limits=context_limits,
            audit_sink=audit_sink,
            provider_concurrency=provider_concurrency,
        )

    @property
    def researcher(self) -> ResearcherCapabilities:
        return self._researcher

    @property
    def completion_checker(self) -> CompletionCheckerCapabilities:
        return self._completion_checker

    @property
    def deep_reader(self) -> DeepReaderCapabilities:
        return self._deep_reader

    @property
    def delivery(self) -> DeliveryCapabilities:
        return self._delivery

    @property
    def certified_report_delivery(self) -> CertifiedReportDelivery:
        """The only supported production path for formal REPORT publication."""

        return self._certified_report_delivery

    @property
    def report_constructor(self) -> ReportConstructorCapabilities:
        return self._report_constructor

    @property
    def report_authoring(self) -> ReportAuthoringCapabilities:
        return self._report_authoring

    @property
    def blind_reader(self) -> BlindReaderCapabilities:
        return self._blind_reader

    @property
    def brief_check_reader(self) -> BriefCheckReaderCapabilities:
        return self._brief_check_reader

    @property
    def integrity_reviewer(self) -> IntegrityReviewerCapabilities:
        return self._integrity_reviewer

    @property
    def delivery_orchestrator(self) -> DeliveryOrchestratorCapabilities:
        return self._delivery_orchestrator

    @property
    def run_orchestrator(self) -> RunOrchestratorCapabilities:
        return self._run_orchestrator

    @property
    def completion(self) -> CompletionCheckRuntime:
        return self._completion

    @property
    def wiki(self) -> WikiService:
        return self._wiki

    def report_pipeline(
        self,
        *,
        constructor: ReportConstructor,
        writer: ReportWriter,
        reviewer_factory: ReportReviewerFactory,
        reviser: ReportReviser,
        integrity_reviewer: ResearchIntegrityReviewer,
        construction_guide_path: str | Path,
        writing_guide_path: str | Path,
        review_guide_path: str | Path,
        integrity_guide_path: str | Path,
    ) -> ReportPipeline:
        """Bind the compatibility/reference in-process report runner.

        The four guides are loaded here (not interpreted): Construction owns
        Brief cognitive design, Writing owns manuscript realization, Review
        owns reader acceptance/received understanding, and Integrity owns
        research-fidelity certification. Each is a non-empty string validated
        at construction time. Formal production delivery uses
        ``certified_report_delivery`` and staged commands. This compatibility
        runner does not pass ``DeliveryEvidenceAccess`` directly to
        Writer/Reviser; the staged path provides targeted Authoring drilldown.
        """

        return ReportPipeline(
            self._delivery,
            constructor=constructor,
            writer=writer,
            reviewer_factory=reviewer_factory,
            reviser=reviser,
            integrity_reviewer=integrity_reviewer,
            citation_renderer=DeterministicCitationRenderer(),
            construction_guide=_read_guide(construction_guide_path),
            writing_guide=load_report_writing_guide(writing_guide_path),
            review_guide=_read_guide(review_guide_path),
            integrity_guide=_read_guide(integrity_guide_path),
            capture_sink=LocalReportCaptureSink(self._workspace_root / "scratch"),
        )
