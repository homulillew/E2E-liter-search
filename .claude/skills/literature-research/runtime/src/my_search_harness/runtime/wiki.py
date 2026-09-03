"""Rebuildable Local Wiki projection, validation, publication, and observation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from my_search_harness.domain.model import (
    CompletionPassBasis,
    LifecycleMode,
    LiteratureSource,
    utc_now,
)
from my_search_harness.domain.validation import validate_ref

from .context import ContextProjectionService, InspectResult
from .persistence import JsonResearchRunRepository


_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_BUILD_ID = re.compile(
    r"build-[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-"
    r"[89aAbB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
)
_MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
_INTERNAL_REF = re.compile(
    r"(?:run|requirement|paper|approach|finding|problem|gap|check)_"
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-"
    r"[89aAbB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
)
_SHA256 = re.compile(r"[0-9a-f]{64}")


class WikiBuildError(RuntimeError):
    """Wiki projection or mechanical validation failed."""


class WikiPublicationError(WikiBuildError):
    """A validated Wiki could not atomically replace the published pointer."""


class StaleCertificationError(WikiBuildError):
    """A clean semantic certificate no longer matches the live source universe (§7).

    Raised when ``publish`` or ``submit_semantic_validation`` finds that the
    ``projection_digest`` captured at prepare time differs from the current
    projection — i.e. the accepted Research source universe changed between
    validation and publication. The old CLEAN certificate is stale.
    """


class WikiUnavailableError(RuntimeError):
    """No valid published Wiki is available for observation."""


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiSourceRef:
    paper_ref: str
    relation: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiPaperInput:
    ref: str
    title: str
    authors: tuple[str, ...]
    publication_year: int | None
    publication_date: str | None
    doi: str | None
    arxiv_id: str | None
    canonical_url: str | None
    research_status: str
    has_analysis: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiApproachInput:
    ref: str
    name: str
    core_idea: str
    representative_paper_refs: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiFindingInput:
    ref: str
    statement: str
    approach_refs: tuple[str, ...]
    sources: tuple[WikiSourceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiOpenProblemInput:
    ref: str
    statement: str
    approach_refs: tuple[str, ...]
    sources: tuple[WikiSourceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiRunProjection:
    run_id: str
    completion_check_ref: str
    approaches: tuple[WikiApproachInput, ...]
    findings: tuple[WikiFindingInput, ...]
    open_problems: tuple[WikiOpenProblemInput, ...]
    papers: tuple[WikiPaperInput, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiSourceRun:
    """Identity of the accepted Research basis used by a Wiki build."""

    run_id: str
    completion_check_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiLayoutPage:
    """Published navigation metadata; never a source of substantive prose."""

    slug: str
    path: str
    title: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiLayoutArea:
    """Thin published layout hint for rebuild continuity."""

    slug: str
    title: str
    scope: str
    pages: tuple[WikiLayoutPage, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiProjection:
    source_runs: tuple[WikiSourceRun, ...]
    runs: tuple[WikiRunProjection, ...]
    existing_layout: tuple[WikiLayoutArea, ...] = ()


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiSemanticPageInput:
    """Provenance-bounded per-page context for semantic validation (§16).

    Each page's markdown is paired with only the accepted Research objects
    behind *its own* contributing_refs — NOT the entire wiki vs the entire
    universe. The host agent reads this and returns typed semantic issues.
    """

    area_slug: str
    page_slug: str
    page_path: str
    markdown: str
    contributing_refs: tuple[WikiProvenanceRef, ...]
    accepted_object_json: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiSemanticValidationInput:
    """Bounded context the host agent validates against (§16, §20)."""

    source_runs: tuple[WikiSourceRun, ...]
    pages: tuple[WikiSemanticPageInput, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiSemanticValidationResult:
    """Outcome of a semantic validation submission (§20)."""

    attempt_id: str
    status: str  # "BLOCKED" | "CLEAN"
    recorded_issue_count: int


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiBuildContext:
    """Projection + active constraints for the next Wiki build (§18).

    ``WikiProjection`` is unchanged (no Error Book field). Active constraints
    are OPEN Error Book entries only, projected separately so the Builder
    sees both accepted cognition and the protocol guards in one call.
    """

    projection: WikiProjection
    active_constraints: tuple  # tuple[ActiveConstraint, ...] — typed in __init__.py


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiProvenanceRef:
    run_id: str
    research_ref: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiPageDraft:
    slug: str
    title: str
    markdown: str
    contributing_refs: tuple[WikiProvenanceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiAreaDraft:
    slug: str
    title: str
    scope: str
    pages: tuple[WikiPageDraft, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiManifestArea:
    slug: str
    title: str
    scope: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiManifestPage:
    path: str
    title: str
    content_sha256: str
    contributing_refs: tuple[WikiProvenanceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiManifest:
    schema_version: int
    source_runs: tuple[WikiSourceRun, ...]
    areas: tuple[WikiManifestArea, ...]
    pages: tuple[WikiManifestPage, ...]
    papers_path: str
    papers_sha256: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiPublicationResult:
    wiki_path: Path
    manifest: WikiManifest


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiAreaQueryHit:
    title: str
    path: str
    scope: str


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiQueryHit:
    """One Page hit (name retained for compatibility with the V1 DTO)."""

    title: str
    path: str
    excerpt: str
    contributing_refs: tuple[WikiProvenanceRef, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiPaperQueryHit:
    run_id: str
    paper_ref: str
    title: str
    authors: tuple[str, ...]
    publication_year: int | None
    publication_date: str | None
    doi: str | None
    arxiv_id: str | None
    canonical_url: str | None
    research_status: str
    has_analysis: bool


@dataclass(slots=True, frozen=True, kw_only=True)
class WikiQueryResult:
    query: str
    area_hits: tuple[WikiAreaQueryHit, ...]
    page_hits: tuple[WikiQueryHit, ...]
    paper_hits: tuple[WikiPaperQueryHit, ...]


def _inspectable_to_jsonable(kind: str, value: object) -> object:
    """Convert an inspected domain object to a JSON-serializable dict.

    Reuses the codec's per-type serializers so the host agent receives the
    same canonical representation the repository stores. Only the kinds the
    Wiki projection supports (papers, approaches, findings, open problems)
    are reachable here.
    """

    from .codec import (
        _approach_to_dict,
        _finding_to_dict,
        _open_problem_to_dict,
        _paper_to_dict,
    )

    if kind == "paper":
        return _paper_to_dict(value)  # type: ignore[arg-type]
    if kind == "approach_family":
        return _approach_to_dict(value)  # type: ignore[arg-type]
    if kind == "landscape_finding":
        return _finding_to_dict(value)  # type: ignore[arg-type]
    if kind == "open_problem":
        return _open_problem_to_dict(value)  # type: ignore[arg-type]
    raise WikiBuildError(f"Wiki semantic validation cannot serialize kind: {kind}")


class WikiProjectionService:
    """Project accepted Research state without report or process artifacts."""

    _INSPECTABLE_KINDS = {
        "paper",
        "approach_family",
        "landscape_finding",
        "open_problem",
    }

    def __init__(
        self,
        repository: JsonResearchRunRepository,
        context: ContextProjectionService | None = None,
    ) -> None:
        self._repository = repository
        self._context = context or ContextProjectionService(repository)

    @staticmethod
    def _accepted_basis(run: object) -> CompletionPassBasis | None:
        lifecycle = getattr(run, "lifecycle", None)
        basis = getattr(run, "delivery_basis", None)
        if lifecycle not in {LifecycleMode.DELIVERY, LifecycleMode.CLOSED}:
            return None
        return basis if isinstance(basis, CompletionPassBasis) else None

    def project(self) -> WikiProjection:
        runs: list[WikiRunProjection] = []
        for run_id in self._repository.list_run_ids():
            run = self._repository.load(run_id)
            basis = self._accepted_basis(run)
            if basis is None:
                continue
            landscape = run.literature_landscape
            approaches = tuple(
                WikiApproachInput(
                    ref=approach.id,
                    name=approach.name,
                    core_idea=approach.core_idea,
                    representative_paper_refs=tuple(
                        sorted(approach.representative_papers)
                    ),
                )
                for approach in sorted(
                    landscape.approach_families.values(), key=lambda item: item.id
                )
            )
            findings = tuple(
                WikiFindingInput(
                    ref=finding.id,
                    statement=finding.statement,
                    approach_refs=tuple(sorted(finding.approach_refs)),
                    sources=self._sources(finding.sources),
                )
                for finding in sorted(
                    landscape.findings.values(), key=lambda item: item.id
                )
            )
            open_problems = tuple(
                WikiOpenProblemInput(
                    ref=problem.id,
                    statement=problem.statement,
                    approach_refs=tuple(sorted(problem.approach_refs)),
                    sources=self._sources(problem.sources),
                )
                for problem in sorted(
                    landscape.open_problems.values(), key=lambda item: item.id
                )
            )
            papers = tuple(
                WikiPaperInput(
                    ref=paper.id,
                    title=paper.source.title,
                    authors=paper.source.authors,
                    publication_year=paper.source.publication_year,
                    publication_date=paper.source.publication_date,
                    doi=paper.source.doi,
                    arxiv_id=paper.source.arxiv_id,
                    canonical_url=paper.source.canonical_url,
                    research_status=paper.research_status.value,
                    has_analysis=paper.analysis is not None,
                )
                for paper in sorted(run.papers.values(), key=lambda item: item.id)
            )
            runs.append(
                WikiRunProjection(
                    run_id=run.id,
                    completion_check_ref=basis.completion_check_ref,
                    approaches=approaches,
                    findings=findings,
                    open_problems=open_problems,
                    papers=papers,
                )
            )
        source_runs = tuple(
            WikiSourceRun(
                run_id=run.run_id,
                completion_check_ref=run.completion_check_ref,
            )
            for run in runs
        )
        return WikiProjection(source_runs=source_runs, runs=tuple(runs))

    def inspect(self, run_id: str, refs: tuple[str, ...]) -> InspectResult:
        """Inspect accepted historical objects through the existing resolver."""

        run = self._repository.load(run_id)
        if self._accepted_basis(run) is None:
            raise WikiBuildError(
                "Wiki inspection requires DELIVERY or CLOSED with CompletionPassBasis"
            )
        result = self._context.inspect(run_id, run.state_revision, refs)
        if any(item.kind not in self._INSPECTABLE_KINDS for item in result.objects):
            raise WikiBuildError(
                "Wiki inspection supports only papers, approaches, findings, "
                "and open problems"
            )
        return result

    @staticmethod
    def _sources(sources: set[LiteratureSource]) -> tuple[WikiSourceRef, ...]:
        return tuple(
            WikiSourceRef(
                paper_ref=paper_ref,
                relation=relation,
            )
            for paper_ref, relation in sorted(
                {(source.paper_ref, source.relation.value) for source in sources}
            )
        )


class LocalWikiPublisher:
    """Publish a validated shallow Library -> Area -> Page build atomically."""

    def __init__(self, wiki_path: str | Path) -> None:
        self._wiki_path = Path(wiki_path)
        self._builds_path = self._wiki_path / "builds"
        self._pointer_path = self._wiki_path / "current.json"

    def publish(
        self,
        projection: WikiProjection,
        areas: tuple[WikiAreaDraft, ...],
    ) -> WikiPublicationResult:
        self.validate_areas_against(areas, projection)
        self._wiki_path.parent.mkdir(parents=True, exist_ok=True)
        self._builds_path.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=self._builds_path))
        try:
            manifest = self._write_staging(staging, projection, areas)
            self._validate_staging(staging, manifest)
            build_id = f"build-{uuid4()}"
            published_build = self._builds_path / build_id
            os.replace(staging, published_build)
            self._swap_pointer(build_id)
            return WikiPublicationResult(
                wiki_path=self._wiki_path,
                manifest=manifest,
            )
        except WikiBuildError:
            raise
        except BaseException as exc:
            raise WikiPublicationError("atomic Wiki publication failed") from exc
        finally:
            if staging.exists():
                shutil.rmtree(staging)

    @staticmethod
    def validate_areas_against(
        areas: tuple[WikiAreaDraft, ...],
        projection: WikiProjection,
    ) -> None:
        """Validate Area/Page structure and provenance in one source universe."""

        if not isinstance(areas, tuple) or not areas:
            raise WikiBuildError("Wiki requires a non-empty tuple of Areas")
        allowed_refs = {
            run.run_id: {
                *(item.ref for item in run.approaches),
                *(item.ref for item in run.findings),
                *(item.ref for item in run.open_problems),
                *(item.ref for item in run.papers),
            }
            for run in projection.runs
        }
        area_slugs: set[str] = set()
        for area in areas:
            if not isinstance(area, WikiAreaDraft):
                raise WikiBuildError("Wiki Areas must be WikiAreaDraft values")
            if not LocalWikiPublisher._valid_new_slug(area.slug, area_slugs):
                raise WikiBuildError("Wiki Area slugs must be unique safe slugs")
            if not isinstance(area.title, str) or not area.title.strip():
                raise WikiBuildError("Wiki Area title must be non-empty")
            if not isinstance(area.scope, str) or not area.scope.strip():
                raise WikiBuildError("Wiki Area scope must be non-empty")
            if not isinstance(area.pages, tuple) or not area.pages:
                raise WikiBuildError("Wiki Area pages must be a non-empty tuple")
            page_slugs: set[str] = set()
            for page in area.pages:
                if not isinstance(page, WikiPageDraft):
                    raise WikiBuildError("Wiki pages must be WikiPageDraft values")
                if not LocalWikiPublisher._valid_new_slug(page.slug, page_slugs):
                    raise WikiBuildError(
                        "Wiki page slugs must be unique safe slugs within an Area"
                    )
                if not isinstance(page.title, str) or not page.title.strip():
                    raise WikiBuildError("Wiki page title must be non-empty")
                if not isinstance(page.markdown, str) or not page.markdown.strip():
                    raise WikiBuildError("Wiki page markdown must be non-empty")
                if _INTERNAL_REF.search(page.markdown):
                    raise WikiBuildError(
                        "Wiki prose must not expose internal stable refs"
                    )
                if (
                    not isinstance(page.contributing_refs, tuple)
                    or not page.contributing_refs
                    or len(set(page.contributing_refs))
                    != len(page.contributing_refs)
                ):
                    raise WikiBuildError(
                        "Wiki page requires unique contributing Research refs"
                    )
                for ref in page.contributing_refs:
                    if (
                        not isinstance(ref, WikiProvenanceRef)
                        or ref.research_ref
                        not in (allowed_refs.get(ref.run_id) or set())
                    ):
                        raise WikiBuildError("Wiki page has invalid contributing ref")

    @staticmethod
    def collect_structural_issues(
        areas: tuple[WikiAreaDraft, ...],
        projection: WikiProjection,
    ) -> tuple[WikiValidationIssue, ...]:
        """Collect typed structural issues instead of raising (§15).

        Mirrors ``validate_areas_against`` but maps each failure to a
        ``WikiValidationIssue`` with a structural category. Returns an empty
        tuple when the draft is structurally clean. ``validate_areas_against``
        itself stays the existing raising gate for backward compatibility.
        """

        from .wiki_error_book import (
            WikiErrorCategory,
            WikiValidationIssue,
        )

        issues: list[WikiValidationIssue] = []
        if not isinstance(areas, tuple) or not areas:
            issues.append(
                WikiValidationIssue(
                    category=WikiErrorCategory.DUPLICATE_SLUG,
                    layer="structural",
                    observation="Wiki requires a non-empty tuple of Areas",
                )
            )
            return tuple(issues)
        allowed_refs = {
            run.run_id: {
                *(item.ref for item in run.approaches),
                *(item.ref for item in run.findings),
                *(item.ref for item in run.open_problems),
                *(item.ref for item in run.papers),
            }
            for run in projection.runs
        }
        area_slugs: set[str] = set()
        for area in areas:
            if not isinstance(area, WikiAreaDraft):
                issues.append(
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation="Wiki Areas must be WikiAreaDraft values",
                    )
                )
                continue
            if not LocalWikiPublisher._valid_new_slug(area.slug, area_slugs):
                issues.append(
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation=f"Wiki Area slug is not a unique safe slug: {area.slug}",
                        area_slug=area.slug,
                    )
                )
            else:
                area_slugs.add(area.slug)
            if not isinstance(area.title, str) or not area.title.strip():
                issues.append(
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation=f"Wiki Area title must be non-empty: {area.slug}",
                        area_slug=area.slug,
                    )
                )
            if not isinstance(area.scope, str) or not area.scope.strip():
                issues.append(
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation=f"Wiki Area scope must be non-empty: {area.slug}",
                        area_slug=area.slug,
                    )
                )
            if not isinstance(area.pages, tuple) or not area.pages:
                issues.append(
                    WikiValidationIssue(
                        category=WikiErrorCategory.DUPLICATE_SLUG,
                        layer="structural",
                        observation=f"Wiki Area pages must be a non-empty tuple: {area.slug}",
                        area_slug=area.slug,
                    )
                )
                continue
            page_slugs: set[str] = set()
            for page in area.pages:
                page_path = f"areas/{area.slug}/{page.slug}.md" if isinstance(page, WikiPageDraft) else None
                if not isinstance(page, WikiPageDraft):
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.DUPLICATE_SLUG,
                            layer="structural",
                            observation="Wiki pages must be WikiPageDraft values",
                            area_slug=area.slug,
                        )
                    )
                    continue
                if not LocalWikiPublisher._valid_new_slug(page.slug, page_slugs):
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.DUPLICATE_SLUG,
                            layer="structural",
                            observation=f"Wiki page slug is not a unique safe slug within an Area: {page.slug}",
                            area_slug=area.slug,
                            page_slug=page.slug,
                            page_path=page_path,
                        )
                    )
                else:
                    page_slugs.add(page.slug)
                if not isinstance(page.title, str) or not page.title.strip():
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.DUPLICATE_SLUG,
                            layer="structural",
                            observation=f"Wiki page title must be non-empty: {page.slug}",
                            area_slug=area.slug,
                            page_slug=page.slug,
                            page_path=page_path,
                        )
                    )
                if not isinstance(page.markdown, str) or not page.markdown.strip():
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.DUPLICATE_SLUG,
                            layer="structural",
                            observation=f"Wiki page markdown must be non-empty: {page.slug}",
                            area_slug=area.slug,
                            page_slug=page.slug,
                            page_path=page_path,
                        )
                    )
                if _INTERNAL_REF.search(page.markdown):
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.INTERNAL_REF_LEAK,
                            layer="structural",
                            observation=f"Wiki prose must not expose internal stable refs: {page.slug}",
                            area_slug=area.slug,
                            page_slug=page.slug,
                            page_path=page_path,
                            contributing_refs=page.contributing_refs,
                        )
                    )
                if (
                    not isinstance(page.contributing_refs, tuple)
                    or not page.contributing_refs
                    or len(set(page.contributing_refs))
                    != len(page.contributing_refs)
                ):
                    issues.append(
                        WikiValidationIssue(
                            category=WikiErrorCategory.INVALID_PROVENANCE,
                            layer="structural",
                            observation=f"Wiki page requires unique contributing Research refs: {page.slug}",
                            area_slug=area.slug,
                            page_slug=page.slug,
                            page_path=page_path,
                        )
                    )
                else:
                    for ref in page.contributing_refs:
                        if (
                            not isinstance(ref, WikiProvenanceRef)
                            or ref.research_ref
                            not in (allowed_refs.get(ref.run_id) or set())
                        ):
                            issues.append(
                                WikiValidationIssue(
                                    category=WikiErrorCategory.INVALID_PROVENANCE,
                                    layer="structural",
                                    observation=f"Wiki page has invalid contributing ref: {page.slug}",
                                    area_slug=area.slug,
                                    page_slug=page.slug,
                                    page_path=page_path,
                                    contributing_refs=page.contributing_refs,
                                )
                            )
                            break
        return tuple(issues)

    @staticmethod
    def collect_broken_link_issues(
        areas: tuple[WikiAreaDraft, ...],
    ) -> tuple[WikiValidationIssue, ...]:
        """Collect BROKEN_INTERNAL_LINK issues from draft markdown (§9).

        Scans each page's markdown for internal ``[text](target)`` links and
        verifies the target resolves to a *drafted* page (a page in the same
        areas tuple). External (http/https/#) links are skipped. Invalid,
        escaping, or non-existent internal links become typed
        ``BROKEN_INTERNAL_LINK`` issues. This runs at prepare time so the
        Builder is told about broken links *before* semantic validation,
        and the Error Book learns the category.
        """

        from .wiki_error_book import WikiErrorCategory, WikiValidationIssue

        if not isinstance(areas, tuple) or not areas:
            return ()
        # Build the set of valid internal link targets from the draft itself.
        # A link from areas/a1/p1.md to ../a2/p2.md resolves to areas/a2/p2.md.
        # We collect the set of page paths the draft declares.
        declared_paths: set[str] = set()
        for area in areas:
            if not isinstance(area, WikiAreaDraft):
                continue
            for page in area.pages:
                if not isinstance(page, WikiPageDraft):
                    continue
                declared_paths.add(f"areas/{area.slug}/{page.slug}.md")
        issues: list[WikiValidationIssue] = []
        for area in areas:
            if not isinstance(area, WikiAreaDraft):
                continue
            for page in area.pages:
                if not isinstance(page, WikiPageDraft):
                    continue
                page_path = f"areas/{area.slug}/{page.slug}.md"
                for raw_target in _MARKDOWN_LINK.findall(page.markdown):
                    target = raw_target.strip()
                    if target.startswith(("https://", "http://", "#")):
                        continue
                    path_part = target.split("#", maxsplit=1)[0]
                    if not path_part or "\\" in path_part:
                        issues.append(
                            WikiValidationIssue(
                                category=WikiErrorCategory.BROKEN_INTERNAL_LINK,
                                layer="structural",
                                observation=f"Wiki page link is invalid: {target!r}",
                                area_slug=area.slug,
                                page_slug=page.slug,
                                page_path=page_path,
                            )
                        )
                        continue
                    # Resolve relative to the page's own directory.
                    base_dir = Path(page_path).parent
                    resolved = (base_dir / path_part).resolve()
                    resolved_posix = resolved.as_posix()
                    try:
                        resolved.relative_to(Path("areas").resolve())
                    except ValueError:
                        issues.append(
                            WikiValidationIssue(
                                category=WikiErrorCategory.BROKEN_INTERNAL_LINK,
                                layer="structural",
                                observation=f"Wiki page link escapes the build root: {target!r}",
                                area_slug=area.slug,
                                page_slug=page.slug,
                                page_path=page_path,
                            )
                        )
                        continue
                    if (
                        resolved.suffix.casefold() != ".md"
                        or resolved_posix not in declared_paths
                    ):
                        issues.append(
                            WikiValidationIssue(
                                category=WikiErrorCategory.BROKEN_INTERNAL_LINK,
                                layer="structural",
                                observation=f"Wiki page link target does not exist: {target!r}",
                                area_slug=area.slug,
                                page_slug=page.slug,
                                page_path=page_path,
                            )
                        )
        return tuple(issues)

    @staticmethod
    def _valid_new_slug(value: object, seen: set[str]) -> bool:
        if not isinstance(value, str) or _SLUG.fullmatch(value) is None:
            return False
        if value in seen:
            return False
        seen.add(value)
        return True

    def _swap_pointer(self, build_id: str) -> None:
        pointer_temp = self._pointer_path.with_name(
            f".{self._pointer_path.name}.swap-{uuid4()}"
        )
        pointer_temp.write_text(
            json.dumps({"build": build_id}, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        os.replace(pointer_temp, self._pointer_path)

    def _current_build_dir(self) -> Path:
        pointer = json.loads(self._pointer_path.read_text(encoding="utf-8"))
        if not isinstance(pointer, dict) or set(pointer) != {"build"}:
            raise WikiBuildError("Wiki current pointer is invalid")
        build_id = pointer["build"]
        if not isinstance(build_id, str) or _BUILD_ID.fullmatch(build_id) is None:
            raise WikiBuildError("Wiki current build id is invalid")
        return self._builds_path / build_id

    def read_manifest(self) -> WikiManifest:
        try:
            build_dir = self._current_build_dir()
            manifest = self._manifest_from_dict(
                json.loads((build_dir / "manifest.json").read_text(encoding="utf-8"))
            )
            self._validate_staging(build_dir, manifest)
            return manifest
        except (
            WikiBuildError,
            FileNotFoundError,
            KeyError,
            OSError,
            UnicodeError,
            ValueError,
            TypeError,
        ) as exc:
            raise WikiUnavailableError(
                "published Wiki manifest is unavailable"
            ) from exc

    def read_page(self, page: WikiManifestPage) -> str:
        try:
            build_dir = self._current_build_dir()
            content = (build_dir / page.path).read_bytes()
        except (
            WikiBuildError,
            FileNotFoundError,
            KeyError,
            OSError,
            UnicodeError,
            ValueError,
        ) as exc:
            raise WikiUnavailableError(
                f"published Wiki page is unavailable: {page.path}"
            ) from exc
        if hashlib.sha256(content).hexdigest() != page.content_sha256:
            raise WikiUnavailableError(
                f"published Wiki page digest mismatch: {page.path}"
            )
        try:
            return content.decode("utf-8")
        except UnicodeError as exc:
            raise WikiUnavailableError(
                f"published Wiki page is not UTF-8: {page.path}"
            ) from exc

    def read_papers(self, manifest: WikiManifest) -> tuple[WikiPaperQueryHit, ...]:
        try:
            build_dir = self._current_build_dir()
            content = (build_dir / manifest.papers_path).read_bytes()
            if hashlib.sha256(content).hexdigest() != manifest.papers_sha256:
                raise WikiBuildError("Wiki papers digest mismatch")
            return self._papers_from_value(json.loads(content.decode("utf-8")))
        except (
            WikiBuildError,
            FileNotFoundError,
            KeyError,
            OSError,
            UnicodeError,
            ValueError,
            TypeError,
        ) as exc:
            raise WikiUnavailableError("published Wiki papers are unavailable") from exc

    def existing_layout_hint(self) -> tuple[WikiLayoutArea, ...]:
        try:
            manifest = self.read_manifest()
        except WikiUnavailableError:
            return ()
        pages_by_area: dict[str, list[WikiLayoutPage]] = {
            area.slug: [] for area in manifest.areas
        }
        for page in manifest.pages:
            parts = Path(page.path).parts
            pages_by_area[parts[1]].append(
                WikiLayoutPage(
                    slug=Path(page.path).stem,
                    path=page.path,
                    title=page.title,
                )
            )
        return tuple(
            WikiLayoutArea(
                slug=area.slug,
                title=area.title,
                scope=area.scope,
                pages=tuple(pages_by_area[area.slug]),
            )
            for area in manifest.areas
        )

    def _write_staging(
        self,
        staging: Path,
        projection: WikiProjection,
        areas: tuple[WikiAreaDraft, ...],
    ) -> WikiManifest:
        ordered_areas = tuple(sorted(areas, key=lambda item: item.slug))
        (staging / "areas").mkdir()
        manifest_areas: list[WikiManifestArea] = []
        manifest_pages: list[WikiManifestPage] = []
        for area in ordered_areas:
            area_directory = staging / "areas" / area.slug
            area_directory.mkdir()
            ordered_pages = tuple(sorted(area.pages, key=lambda item: item.slug))
            for page in ordered_pages:
                content = page.markdown.rstrip() + "\n"
                relative_path = f"areas/{area.slug}/{page.slug}.md"
                (staging / relative_path).write_text(
                    content, encoding="utf-8", newline="\n"
                )
                manifest_pages.append(
                    WikiManifestPage(
                        path=relative_path,
                        title=page.title,
                        content_sha256=hashlib.sha256(
                            content.encode("utf-8")
                        ).hexdigest(),
                        contributing_refs=page.contributing_refs,
                    )
                )
            (area_directory / "INDEX.md").write_text(
                self._render_area_index(area, ordered_pages),
                encoding="utf-8",
                newline="\n",
            )
            manifest_areas.append(
                WikiManifestArea(slug=area.slug, title=area.title, scope=area.scope)
            )
        (staging / "INDEX.md").write_text(
            self._render_root_index(ordered_areas),
            encoding="utf-8",
            newline="\n",
        )
        papers_content = self._papers_json(projection)
        (staging / "papers.json").write_text(
            papers_content, encoding="utf-8", newline="\n"
        )
        manifest = WikiManifest(
            schema_version=2,
            source_runs=projection.source_runs,
            areas=tuple(manifest_areas),
            pages=tuple(manifest_pages),
            papers_path="papers.json",
            papers_sha256=hashlib.sha256(papers_content.encode("utf-8")).hexdigest(),
        )
        (staging / "manifest.json").write_text(
            self._manifest_json(manifest), encoding="utf-8", newline="\n"
        )
        return manifest

    @classmethod
    def _validate_staging(cls, staging: Path, manifest: WikiManifest) -> None:
        cls._validate_manifest_shape(manifest)
        expected_files = {
            "INDEX.md",
            "manifest.json",
            manifest.papers_path,
            *(f"areas/{area.slug}/INDEX.md" for area in manifest.areas),
            *(page.path for page in manifest.pages),
        }
        actual_files = {
            path.relative_to(staging).as_posix()
            for path in staging.rglob("*")
            if path.is_file()
        }
        if actual_files != expected_files:
            raise WikiBuildError("Wiki staging files do not match the manifest")
        parsed = cls._manifest_from_dict(
            json.loads((staging / "manifest.json").read_text(encoding="utf-8"))
        )
        if parsed != manifest:
            raise WikiBuildError("Wiki staging manifest does not round-trip")
        for page in manifest.pages:
            content = (staging / page.path).read_bytes()
            if hashlib.sha256(content).hexdigest() != page.content_sha256:
                raise WikiBuildError(f"Wiki page digest mismatch: {page.path}")
        papers_content = (staging / manifest.papers_path).read_bytes()
        if hashlib.sha256(papers_content).hexdigest() != manifest.papers_sha256:
            raise WikiBuildError("Wiki papers digest mismatch")
        paper_records = cls._papers_from_value(
            json.loads(papers_content.decode("utf-8"))
        )
        if papers_content.decode("utf-8") != cls._paper_records_json(paper_records):
            raise WikiBuildError("Wiki papers are not deterministically encoded")
        source_run_ids = {source.run_id for source in manifest.source_runs}
        if any(record.run_id not in source_run_ids for record in paper_records):
            raise WikiBuildError("Wiki paper occurrence has an invalid source Run")
        root_index = (staging / "INDEX.md").read_text(encoding="utf-8")
        if root_index != cls._render_manifest_root_index(manifest.areas):
            raise WikiBuildError("Wiki root INDEX is not deterministic")
        for area in manifest.areas:
            area_pages = tuple(
                page
                for page in manifest.pages
                if Path(page.path).parts[1] == area.slug
            )
            area_index = (staging / "areas" / area.slug / "INDEX.md").read_text(
                encoding="utf-8"
            )
            if area_index != cls._render_manifest_area_index(area, area_pages):
                raise WikiBuildError(f"Wiki Area INDEX is not deterministic: {area.slug}")
        cls._validate_markdown_links(staging)

    @classmethod
    def _validate_markdown_links(cls, build_root: Path) -> None:
        resolved_root = build_root.resolve()
        for source in sorted(build_root.rglob("*.md")):
            markdown = source.read_text(encoding="utf-8")
            for raw_target in _MARKDOWN_LINK.findall(markdown):
                target = raw_target.strip()
                if target.startswith(("https://", "http://", "#")):
                    continue
                path_part = target.split("#", maxsplit=1)[0]
                if not path_part or "\\" in path_part:
                    raise WikiBuildError(f"Wiki page link is invalid: {target!r}")
                resolved_target = (source.parent / path_part).resolve()
                try:
                    resolved_target.relative_to(resolved_root)
                except ValueError as exc:
                    raise WikiBuildError(
                        f"Wiki page link escapes the build root: {target!r}"
                    ) from exc
                if (
                    resolved_target.suffix.casefold() != ".md"
                    or not resolved_target.is_file()
                ):
                    raise WikiBuildError(
                        f"Wiki page link target does not exist: {target!r}"
                    )

    @staticmethod
    def _render_root_index(areas: tuple[WikiAreaDraft, ...]) -> str:
        lines = ["# Local Wiki", ""]
        for area in areas:
            lines.extend(
                (
                    f"## [{area.title}](areas/{area.slug}/INDEX.md)",
                    "",
                    area.scope.strip(),
                    "",
                )
            )
        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _render_area_index(
        area: WikiAreaDraft,
        pages: tuple[WikiPageDraft, ...],
    ) -> str:
        lines = [f"# {area.title}", "", area.scope.strip(), ""]
        lines.extend(f"- [{page.title}]({page.slug}.md)" for page in pages)
        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _render_manifest_root_index(
        areas: tuple[WikiManifestArea, ...],
    ) -> str:
        lines = ["# Local Wiki", ""]
        for area in areas:
            lines.extend(
                (
                    f"## [{area.title}](areas/{area.slug}/INDEX.md)",
                    "",
                    area.scope.strip(),
                    "",
                )
            )
        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _render_manifest_area_index(
        area: WikiManifestArea,
        pages: tuple[WikiManifestPage, ...],
    ) -> str:
        lines = [f"# {area.title}", "", area.scope.strip(), ""]
        lines.extend(
            f"- [{page.title}]({Path(page.path).name})" for page in pages
        )
        return "\n".join(lines).rstrip() + "\n"

    @staticmethod
    def _papers_json(projection: WikiProjection) -> str:
        records = tuple(
            WikiPaperQueryHit(
                run_id=run.run_id,
                paper_ref=paper.ref,
                title=paper.title,
                authors=paper.authors,
                publication_year=paper.publication_year,
                publication_date=paper.publication_date,
                doi=paper.doi,
                arxiv_id=paper.arxiv_id,
                canonical_url=paper.canonical_url,
                research_status=paper.research_status,
                has_analysis=paper.has_analysis,
            )
            for run in projection.runs
            for paper in run.papers
        )
        return LocalWikiPublisher._paper_records_json(records)

    @staticmethod
    def _paper_records_json(records: tuple[WikiPaperQueryHit, ...]) -> str:
        return (
            json.dumps(
                [asdict(record) for record in records],
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )

    @staticmethod
    def _papers_from_value(value: object) -> tuple[WikiPaperQueryHit, ...]:
        if not isinstance(value, list):
            raise WikiBuildError("Wiki papers must be an array")
        required = {
            "run_id",
            "paper_ref",
            "title",
            "authors",
            "publication_year",
            "publication_date",
            "doi",
            "arxiv_id",
            "canonical_url",
            "research_status",
            "has_analysis",
        }
        records: list[WikiPaperQueryHit] = []
        seen: set[tuple[str, str]] = set()
        for raw in value:
            if not isinstance(raw, dict) or set(raw) != required:
                raise WikiBuildError("Wiki paper record fields are invalid")
            authors = raw["authors"]
            if not isinstance(authors, list) or not all(
                isinstance(author, str) for author in authors
            ):
                raise WikiBuildError("Wiki paper authors are invalid")
            record = WikiPaperQueryHit(
                run_id=raw["run_id"],
                paper_ref=raw["paper_ref"],
                title=raw["title"],
                authors=tuple(authors),
                publication_year=raw["publication_year"],
                publication_date=raw["publication_date"],
                doi=raw["doi"],
                arxiv_id=raw["arxiv_id"],
                canonical_url=raw["canonical_url"],
                research_status=raw["research_status"],
                has_analysis=raw["has_analysis"],
            )
            LocalWikiPublisher._validate_paper_record(record)
            identity = (record.run_id, record.paper_ref)
            if identity in seen:
                raise WikiBuildError("Wiki paper occurrence is duplicated within a Run")
            seen.add(identity)
            records.append(record)
        if records != sorted(records, key=lambda item: (item.run_id, item.paper_ref)):
            raise WikiBuildError("Wiki papers are not deterministically ordered")
        return tuple(records)

    @staticmethod
    def _validate_paper_record(record: WikiPaperQueryHit) -> None:
        validate_ref(record.run_id, "run", "Wiki paper run")
        validate_ref(record.paper_ref, "paper", "Wiki paper ref")
        if not isinstance(record.title, str) or not record.title:
            raise WikiBuildError("Wiki paper title is invalid")
        if record.publication_year is not None and (
            not isinstance(record.publication_year, int)
            or isinstance(record.publication_year, bool)
        ):
            raise WikiBuildError("Wiki paper publication year is invalid")
        for value in (
            record.publication_date,
            record.doi,
            record.arxiv_id,
            record.canonical_url,
        ):
            if value is not None and not isinstance(value, str):
                raise WikiBuildError("Wiki paper publication metadata is invalid")
        if record.research_status not in {"ACTIVE", "RETIRED"}:
            raise WikiBuildError("Wiki paper research status is invalid")
        if not isinstance(record.has_analysis, bool):
            raise WikiBuildError("Wiki paper analysis flag is invalid")

    @staticmethod
    def _manifest_json(manifest: WikiManifest) -> str:
        return json.dumps(asdict(manifest), indent=2, sort_keys=True) + "\n"

    @staticmethod
    def _manifest_from_dict(value: object) -> WikiManifest:
        if not isinstance(value, dict) or set(value) != {
            "schema_version",
            "source_runs",
            "areas",
            "pages",
            "papers_path",
            "papers_sha256",
        }:
            raise WikiBuildError("Wiki manifest fields are invalid")
        if value["schema_version"] != 2:
            raise WikiBuildError("Wiki manifest schema_version is unsupported")
        raw_runs = value["source_runs"]
        raw_areas = value["areas"]
        raw_pages = value["pages"]
        if not all(isinstance(items, list) for items in (raw_runs, raw_areas, raw_pages)):
            raise WikiBuildError("Wiki manifest collections are invalid")
        source_runs = tuple(
            LocalWikiPublisher._source_run_from_dict(raw) for raw in raw_runs
        )
        areas = tuple(LocalWikiPublisher._area_from_dict(raw) for raw in raw_areas)
        pages = tuple(LocalWikiPublisher._page_from_dict(raw) for raw in raw_pages)
        manifest = WikiManifest(
            schema_version=2,
            source_runs=source_runs,
            areas=areas,
            pages=pages,
            papers_path=value["papers_path"],
            papers_sha256=value["papers_sha256"],
        )
        LocalWikiPublisher._validate_manifest_shape(manifest)
        return manifest

    @staticmethod
    def _source_run_from_dict(raw: object) -> WikiSourceRun:
        if not isinstance(raw, dict) or set(raw) != {
            "run_id",
            "completion_check_ref",
        }:
            raise WikiBuildError("Wiki manifest source run is invalid")
        return WikiSourceRun(
            run_id=raw["run_id"],
            completion_check_ref=raw["completion_check_ref"],
        )

    @staticmethod
    def _area_from_dict(raw: object) -> WikiManifestArea:
        if not isinstance(raw, dict) or set(raw) != {"slug", "title", "scope"}:
            raise WikiBuildError("Wiki manifest Area is invalid")
        return WikiManifestArea(
            slug=raw["slug"], title=raw["title"], scope=raw["scope"]
        )

    @staticmethod
    def _page_from_dict(raw: object) -> WikiManifestPage:
        if not isinstance(raw, dict) or set(raw) != {
            "content_sha256",
            "contributing_refs",
            "path",
            "title",
        }:
            raise WikiBuildError("Wiki manifest page is invalid")
        raw_refs = raw["contributing_refs"]
        if not isinstance(raw_refs, list):
            raise WikiBuildError("Wiki manifest provenance is invalid")
        refs: list[WikiProvenanceRef] = []
        for item in raw_refs:
            if not isinstance(item, dict) or set(item) != {
                "run_id",
                "research_ref",
            }:
                raise WikiBuildError("Wiki manifest provenance is invalid")
            refs.append(
                WikiProvenanceRef(
                    run_id=item["run_id"], research_ref=item["research_ref"]
                )
            )
        return WikiManifestPage(
            path=raw["path"],
            title=raw["title"],
            content_sha256=raw["content_sha256"],
            contributing_refs=tuple(refs),
        )

    @staticmethod
    def _validate_manifest_shape(manifest: WikiManifest) -> None:
        if manifest.schema_version != 2:
            raise WikiBuildError("Wiki manifest schema version is invalid")
        seen_runs: set[str] = set()
        for run in manifest.source_runs:
            if (
                not isinstance(run.run_id, str)
                or not isinstance(run.completion_check_ref, str)
                or run.run_id in seen_runs
            ):
                raise WikiBuildError("Wiki manifest source runs are invalid")
            validate_ref(run.run_id, "run", "Wiki manifest source run")
            validate_ref(
                run.completion_check_ref,
                "check",
                "Wiki manifest completion check",
            )
            seen_runs.add(run.run_id)
        if tuple(manifest.source_runs) != tuple(
            sorted(manifest.source_runs, key=lambda item: item.run_id)
        ):
            raise WikiBuildError("Wiki manifest source runs are not ordered")
        area_slugs: set[str] = set()
        for area in manifest.areas:
            if (
                not isinstance(area.slug, str)
                or _SLUG.fullmatch(area.slug) is None
                or area.slug in area_slugs
                or not isinstance(area.title, str)
                or not area.title
                or not isinstance(area.scope, str)
                or not area.scope
            ):
                raise WikiBuildError("Wiki manifest Areas are invalid")
            area_slugs.add(area.slug)
        if tuple(manifest.areas) != tuple(
            sorted(manifest.areas, key=lambda item: item.slug)
        ):
            raise WikiBuildError("Wiki manifest Areas are not ordered")
        seen_paths: set[str] = set()
        page_areas: set[str] = set()
        for page in manifest.pages:
            parts = Path(page.path).parts if isinstance(page.path, str) else ()
            valid_path = (
                len(parts) == 3
                and parts[0] == "areas"
                and parts[1] in area_slugs
                and parts[2].endswith(".md")
                and _SLUG.fullmatch(Path(parts[2]).stem) is not None
            )
            if (
                not valid_path
                or page.path in seen_paths
                or not isinstance(page.title, str)
                or not page.title
                or not isinstance(page.content_sha256, str)
                or _SHA256.fullmatch(page.content_sha256) is None
            ):
                raise WikiBuildError("Wiki manifest pages are invalid")
            seen_paths.add(page.path)
            page_areas.add(parts[1])
            if (
                not page.contributing_refs
                or len(set(page.contributing_refs)) != len(page.contributing_refs)
            ):
                raise WikiBuildError("Wiki manifest page provenance is invalid")
            for ref in page.contributing_refs:
                if not isinstance(ref.run_id, str) or ref.run_id not in seen_runs:
                    raise WikiBuildError("Wiki manifest provenance run is invalid")
                prefix = ref.research_ref.split("_", 1)[0]
                if prefix not in {"approach", "finding", "problem", "paper"}:
                    raise WikiBuildError("Wiki manifest provenance ref is invalid")
                validate_ref(ref.research_ref, prefix, "Wiki provenance ref")
        if tuple(manifest.pages) != tuple(
            sorted(manifest.pages, key=lambda item: item.path)
        ):
            raise WikiBuildError("Wiki manifest pages are not ordered")
        if page_areas != area_slugs:
            raise WikiBuildError("Every Wiki Area must contain at least one Page")
        if manifest.papers_path != "papers.json":
            raise WikiBuildError("Wiki manifest papers path is invalid")
        if (
            not isinstance(manifest.papers_sha256, str)
            or _SHA256.fullmatch(manifest.papers_sha256) is None
        ):
            raise WikiBuildError("Wiki manifest papers digest is invalid")


class WikiService:
    """Unified accepted-state projection, inspection, publication, and query.

    When an Error Book is wired in (§18-§21), ``publish`` records structural
    failures before raising, records a clean cycle on success, and requires a
    prior clean semantic-validation attempt for the same draft. Without an
    Error Book the service behaves exactly as before (backward compat, §26).

    §5-§7 hardening: the old in-memory ``_clean_semantic_attempts`` set is
    replaced by a persistent ``WikiValidationAttemptStore``. The Runtime mints
    an opaque ``attempt_id`` in ``prepare_wiki_validation`` (Problem C: no
    longer forgeable by the caller), and a clean attempt is a *certificate*
    bound to the exact draft (``draft_digest``) AND the exact accepted source
    universe (``projection_digest``). If the source universe changes, the old
    certificate is stale and publish is rejected (§7).
    """

    def __init__(
        self,
        projection: WikiProjectionService,
        publisher: LocalWikiPublisher,
        error_book: object | None = None,
        attempt_store: object | None = None,
    ) -> None:
        self._projection = projection
        self._publisher = publisher
        self._error_book = error_book
        # §5-§7: persistent validation attempts replace the in-memory clean
        # set. The store is optional for backward compat (§26): without it,
        # the service falls back to the legacy in-memory registry so old
        # tests and workspaces keep working.
        self._attempt_store = attempt_store
        # Legacy in-memory registry (kept only for backward compat when no
        # attempt store is wired — §26). When a store IS wired, the store is
        # the single source of truth and this set is not consulted.
        self._clean_semantic_attempts: set[str] = set()

    @property
    def has_error_book(self) -> bool:
        return self._error_book is not None

    def project(self) -> WikiProjection:
        projected = self._projection.project()
        return WikiProjection(
            source_runs=projected.source_runs,
            runs=projected.runs,
            existing_layout=self._publisher.existing_layout_hint(),
        )

    def build_context(self) -> WikiBuildContext:
        """Projection + active constraints for the next Wiki build (§18).

        This is the real loop connection: the next Builder call reads active
        constraints alongside the projection. CLOSED constraints are absent.
        """

        projection = self.project()
        constraints: tuple = ()
        if self._error_book is not None:
            constraints = self._error_book.active_constraints()
        return WikiBuildContext(
            projection=projection,
            active_constraints=constraints,
        )

    def active_constraints(self) -> tuple:
        """OPEN Error Book constraints only (TEST 11). Empty without an Error Book."""

        if self._error_book is None:
            return ()
        return self._error_book.active_constraints()

    def error_book_snapshot(self) -> object | None:
        """Read-only Error Book snapshot for CLI/MCP; ``None`` if not wired."""

        if self._error_book is None:
            return None
        return self._error_book.snapshot()

    def inspect(self, run_id: str, refs: tuple[str, ...]) -> InspectResult:
        return self._projection.inspect(run_id, refs)

    def prepare_wiki_validation(
        self,
        areas: tuple[WikiAreaDraft, ...],
        *,
        repair_of_attempt_id: str | None = None,
    ) -> str:
        """Mint a persistent validation attempt binding the exact draft (§5-§6).

        Problem C: the Runtime mints an opaque ``attempt_id`` (the caller can
        no longer forge one). The attempt captures:

        * the exact draft snapshot (``areas`` + ``draft_digest``), and
        * the exact accepted source universe (``projection_digest``).

        A structural precheck runs first (§9): if structural issues are found,
        the attempt is persisted as ``STRUCTURAL_BLOCKED`` with the recorded
        samples, and the structural issues are recorded to the Error Book. The
        returned ``attempt_id`` lets the Builder ask for semantic validation
        input only after the draft is structurally clean.

        Returns the minted ``attempt_id``. Raises ``WikiBuildError`` if the
        attempt store is not wired (this method requires persistence).
        """

        if self._attempt_store is None:
            raise WikiBuildError(
                "prepare_wiki_validation requires a validation attempt store"
            )
        from .wiki_validation import (
            WikiValidationAttempt,
            WikiValidationAttemptStatus,
            compute_draft_digest,
            compute_projection_digest,
            build_page_bindings,
        )

        projection = self._projection.project()
        now = utc_now()
        attempt_id = f"va-{uuid4()}"
        draft_digest = compute_draft_digest(areas)
        projection_digest = compute_projection_digest(projection)
        page_bindings = build_page_bindings(areas)
        structural = LocalWikiPublisher.collect_structural_issues(areas, projection)
        broken_links = LocalWikiPublisher.collect_broken_link_issues(areas)
        all_structural = (*structural, *broken_links)
        recorded_samples: tuple = ()
        if all_structural and self._error_book is not None:
            from .wiki_error_book import WikiValidationIssue

            ledger = self._error_book.record_issues(
                tuple(all_structural),
                build_attempt_id=attempt_id,
            )
            # Capture the recorded sample identities for repair lineage (§11).
            from .wiki_validation import RecordedErrorSample

            recorded_samples = tuple(
                RecordedErrorSample(
                    entry_id=f"WE-{record.category.value}",
                    sample_id=record.sample_id,
                    category=str(record.category),
                )
                for record in ledger
                if record.sample_id
            )
        status = (
            WikiValidationAttemptStatus.STRUCTURAL_BLOCKED
            if all_structural
            else WikiValidationAttemptStatus.PENDING_SEMANTIC
        )
        attempt = WikiValidationAttempt(
            attempt_id=attempt_id,
            created_at=now,
            status=status,
            draft_digest=draft_digest,
            projection_digest=projection_digest,
            source_runs=projection.source_runs,
            areas=areas,
            page_bindings=page_bindings,
            repair_of_attempt_id=repair_of_attempt_id,
            recorded_error_samples=recorded_samples,
        )
        self._attempt_store.save(attempt)
        return attempt_id

    def validation_attempt(self, attempt_id: str) -> object:
        """Load a persisted validation attempt (read-only view, §6).

        Returns the ``WikiValidationAttempt``. Missing → raises
        ``WikiValidationAttemptNotFoundError``; corrupt → fail closed.
        """

        if self._attempt_store is None:
            raise WikiBuildError("no validation attempt store is wired")
        return self._attempt_store.load(attempt_id)

    def semantic_validation_input(
        self,
        attempt_id: str,
    ) -> WikiSemanticValidationInput:
        """Provenance-bounded per-page context for semantic validation (§16).

        §6: this now takes a persisted ``attempt_id`` (not a raw areas tuple).
        The attempt must be in ``PENDING_SEMANTIC`` (structurally clean). For
        each page in the stored draft, resolve its contributing_refs against
        the accepted Research State and return the page markdown + accepted
        object JSON behind its refs. This is page-local and bounded — NOT
        entire-wiki-vs-entire-universe.
        """

        from .wiki_validation import WikiValidationAttemptStatus

        if self._attempt_store is None:
            raise WikiBuildError(
                "semantic_validation_input requires a validation attempt store"
            )
        attempt = self._attempt_store.load(attempt_id)
        # Reject stale certification: if the live projection differs from the
        # one captured at prepare time, the attempt is stale (§7).
        live_projection = self._projection.project()
        from .wiki_validation import compute_projection_digest

        if compute_projection_digest(live_projection) != attempt.projection_digest:
            self._mark_attempt_stale(attempt)
            raise StaleCertificationError(
                "Wiki semantic validation input rejected: the accepted source "
                "universe has changed since this attempt was prepared"
            )
        if attempt.status != WikiValidationAttemptStatus.PENDING_SEMANTIC:
            raise WikiBuildError(
                f"Wiki semantic validation requires a structurally clean draft; "
                f"attempt {attempt_id} status is {attempt.status}"
            )
        areas = attempt.areas
        pages: list[WikiSemanticPageInput] = []
        for area in areas:
            ordered_pages = tuple(sorted(area.pages, key=lambda item: item.slug))
            for page in ordered_pages:
                refs_by_run: dict[str, list[str]] = {}
                for ref in page.contributing_refs:
                    refs_by_run.setdefault(ref.run_id, []).append(ref.research_ref)
                accepted_json: list[str] = []
                for run_id, refs in refs_by_run.items():
                    result = self._projection.inspect(run_id, tuple(refs))
                    for obj in result.objects:
                        accepted_json.append(
                            json.dumps(
                                {
                                    "ref": obj.ref,
                                    "kind": obj.kind,
                                    "value": _inspectable_to_jsonable(obj.kind, obj.value),
                                },
                                sort_keys=True,
                                ensure_ascii=False,
                            )
                        )
                pages.append(
                    WikiSemanticPageInput(
                        area_slug=area.slug,
                        page_slug=page.slug,
                        page_path=f"areas/{area.slug}/{page.slug}.md",
                        markdown=page.markdown,
                        contributing_refs=page.contributing_refs,
                        accepted_object_json=tuple(accepted_json),
                    )
                )
        return WikiSemanticValidationInput(
            source_runs=live_projection.source_runs,
            pages=tuple(pages),
        )

    def submit_semantic_validation(
        self,
        attempt_id: str,
        issues: tuple,  # tuple[WikiValidationIssue, ...]
    ) -> WikiSemanticValidationResult:
        """Record host-supplied typed semantic issues (§17, §20).

        §6/Problem C: takes only a persisted ``attempt_id`` and typed
        ``issues`` — no caller-supplied areas (the stored draft is the
        authority) and no forgeable clean self-declaration.

        §8 page-local provenance: each semantic issue's contributing_refs
        must belong to the *exact page* it names (area_slug + page_slug +
        page_path required for semantic issues), not merely the whole draft
        universe.

        §7 stale rejection: if the live projection differs from the one
        captured at prepare time, the attempt is marked STALE and rejected.

        Non-empty issues record to the Error Book and return BLOCKED; empty
        issues mark the attempt CLEAN (authorizes publish). On clean, any
        prior blocked attempt in the repair lineage has its recorded samples
        marked fixed (§11), but the Error Book entry stays OPEN until the
        pass_count threshold is reached.
        """

        from .wiki_error_book import (
            SEMANTIC_CATEGORIES,
            WikiErrorCategory,
            WikiValidationIssue,
        )
        from .wiki_validation import (
            WikiValidationAttemptStatus,
            compute_projection_digest,
            mark_attempt_status,
        )

        if not isinstance(attempt_id, str) or not attempt_id:
            raise ValueError("attempt_id must be a non-empty string")
        if not isinstance(issues, tuple):
            raise ValueError("issues must be a tuple")
        if self._attempt_store is None:
            raise WikiBuildError(
                "submit_semantic_validation requires a validation attempt store"
            )
        attempt = self._attempt_store.load(attempt_id)
        # §7: reject stale certification.
        live_projection = self._projection.project()
        if compute_projection_digest(live_projection) != attempt.projection_digest:
            self._mark_attempt_stale(attempt)
            raise StaleCertificationError(
                "Wiki semantic validation rejected: the accepted source "
                "universe has changed since this attempt was prepared"
            )
        if attempt.status != WikiValidationAttemptStatus.PENDING_SEMANTIC:
            raise WikiBuildError(
                f"Wiki semantic validation requires a PENDING_SEMANTIC attempt; "
                f"attempt {attempt_id} status is {attempt.status}"
            )
        # §8: build page-local provenance bindings from the stored draft.
        page_ref_sets: dict[tuple[str, str], set[tuple[str, str]]] = {}
        for binding in attempt.page_bindings:
            key = (binding.area_slug, binding.page_slug)
            page_ref_sets[key] = {
                (ref.run_id, ref.research_ref) for ref in binding.contributing_refs
            }
        validated: list[WikiValidationIssue] = []
        for issue in issues:
            if not isinstance(issue, WikiValidationIssue):
                raise ValueError("issues must be WikiValidationIssue values")
            if issue.category not in SEMANTIC_CATEGORIES:
                raise ValueError(
                    f"semantic validation rejects non-semantic category: {issue.category}"
                )
            if issue.layer != "semantic":
                raise ValueError("semantic validation issues must have layer 'semantic'")
            # §8: semantic issues must name the exact page.
            if not issue.area_slug or not issue.page_slug or not issue.page_path:
                raise ValueError(
                    "semantic validation issues must name an exact page "
                    "(area_slug, page_slug, page_path required)"
                )
            key = (issue.area_slug, issue.page_slug)
            allowed = page_ref_sets.get(key)
            if allowed is None:
                raise ValueError(
                    f"semantic issue names an unknown page: {issue.area_slug}/{issue.page_slug}"
                )
            for ref in issue.contributing_refs:
                if (ref.run_id, ref.research_ref) not in allowed:
                    raise ValueError(
                        "semantic issue contributing_refs must belong to the "
                        "exact page's contributing_refs (page-local provenance)"
                    )
            validated.append(issue)
        if not validated:
            # §11: mark prior blocked attempt's samples fixed, then mark
            # this attempt CLEAN. The Error Book entry stays OPEN until the
            # pass_count threshold (sample fixed ≠ entry CLOSED).
            self._mark_lineage_samples_fixed(attempt)
            clean_attempt = mark_attempt_status(
                attempt, WikiValidationAttemptStatus.CLEAN
            )
            self._attempt_store.save(clean_attempt)
            if self._error_book is not None:
                self._error_book.record_clean(
                    tuple(SEMANTIC_CATEGORIES),
                    build_attempt_id=attempt_id,
                )
            return WikiSemanticValidationResult(
                attempt_id=attempt_id,
                status="CLEAN",
                recorded_issue_count=0,
            )
        blocked_attempt = attempt
        recorded = 0
        if self._error_book is not None:
            ledger = self._error_book.record_issues(
                tuple(validated),
                build_attempt_id=attempt_id,
            )
            recorded = len(ledger)
            from .wiki_validation import RecordedErrorSample
            extra_samples = tuple(
                RecordedErrorSample(
                    entry_id=f"WE-{record.category.value}",
                    sample_id=record.sample_id,
                    category=str(record.category),
                )
                for record in ledger
                if record.sample_id
            )
            blocked_attempt = mark_attempt_status(
                attempt,
                WikiValidationAttemptStatus.SEMANTIC_BLOCKED,
                extra_samples=extra_samples,
            )
        else:
            blocked_attempt = mark_attempt_status(
                attempt, WikiValidationAttemptStatus.SEMANTIC_BLOCKED
            )
        self._attempt_store.save(blocked_attempt)
        return WikiSemanticValidationResult(
            attempt_id=attempt_id,
            status="BLOCKED",
            recorded_issue_count=recorded,
        )

    def publish(
        self,
        attempt_id: str,
    ) -> WikiPublicationResult:
        """Publish the certified wiki build from a CLEAN validation attempt (§6).

        §6/Problem C: publish now takes only a persisted ``attempt_id``. The
        stored draft (``attempt.areas``) is the exact draft that was validated
        — no caller-resubmitted draft, eliminating the validate-Draft-A /
        publish-Draft-B TOCTOU.

        §7: if the live projection differs from the one captured at prepare
        time, the attempt is marked STALE and publish is rejected.

        §10: staging/manifest failures (infra) raise ``WikiPublicationError``
        and are NOT recorded to the Error Book (infra failures are not
        compiler knowledge, §22). Structural failures were already caught at
        ``prepare_wiki_validation``.
        """

        from .wiki_validation import (
            WikiValidationAttemptStatus,
            compute_draft_digest,
            compute_projection_digest,
            mark_attempt_status,
        )

        if self._attempt_store is None:
            # Legacy path (no attempt store wired): fall back to the old
            # source_runs+areas signature for backward compat. This branch is
            # only reached by old callers/tests that predate §6.
            return self._legacy_publish_without_store(attempt_id)  # type: ignore[arg-type]
        attempt = self._attempt_store.load(attempt_id)
        # §7: reject stale certification.
        live_projection = self._projection.project()
        if compute_projection_digest(live_projection) != attempt.projection_digest:
            self._mark_attempt_stale(attempt)
            raise StaleCertificationError(
                "Wiki publish rejected: the accepted source universe has "
                "changed since this attempt was validated"
            )
        if attempt.status != WikiValidationAttemptStatus.CLEAN:
            raise WikiBuildError(
                f"Wiki publish requires a CLEAN validation attempt; "
                f"attempt {attempt_id} status is {attempt.status}"
            )
        # Defense-in-depth: verify the stored draft still matches its digest.
        if compute_draft_digest(attempt.areas) != attempt.draft_digest:
            raise WikiBuildError(
                f"Wiki publish rejected: stored draft digest mismatch for {attempt_id}"
            )
        result = self._publisher.publish(live_projection, attempt.areas)
        # Mark the attempt PUBLISHED (terminal state).
        published = mark_attempt_status(
            attempt,
            WikiValidationAttemptStatus.PUBLISHED,
            published_at=utc_now(),
        )
        self._attempt_store.save(published)
        # On successful publication, record a clean structural cycle so OPEN
        # structural entries advance toward CLOSE (§12, TEST 25).
        if self._error_book is not None:
            from .wiki_error_book import STRUCTURAL_CATEGORIES

            self._error_book.record_clean(
                tuple(STRUCTURAL_CATEGORIES),
                build_attempt_id=attempt_id,
            )
        return result

    def query(self, query: str, *, limit: int = 10) -> WikiQueryResult:
        return WikiQueryService(self._publisher).query(query, limit=limit)

    def is_current(self) -> bool:
        try:
            manifest = self._publisher.read_manifest()
        except WikiUnavailableError:
            return False
        return manifest.source_runs == self._projection.project().source_runs

    @staticmethod
    def _areas_hash(areas: tuple[WikiAreaDraft, ...]) -> str:
        """Stable content hash for an areas tuple (legacy registry key, §26).

        Kept for backward compat with callers that predate the persistent
        attempt store. When a store is wired, ``compute_draft_digest`` is the
        authoritative digest and this helper is unused.
        """

        import hashlib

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
                                for ref in page.contributing_refs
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

    def _has_clean_semantic_attempt(self, areas: tuple[WikiAreaDraft, ...]) -> bool:
        """Legacy in-memory clean check (§26 backward compat, no store wired)."""

        return self._areas_hash(areas) in self._clean_semantic_attempts

    def _mark_attempt_stale(self, attempt: object) -> None:
        """Mark a persisted attempt STALE (§7). Best-effort; never raises.

        If the attempt store cannot be updated, the stale marking is skipped
        — the caller has already raised ``StaleCertificationError``, which is
        the authoritative rejection. Marking STALE is diagnostic state.
        """

        from .wiki_validation import WikiValidationAttemptStatus, mark_attempt_status

        try:
            stale = mark_attempt_status(attempt, WikiValidationAttemptStatus.STALE)
            self._attempt_store.save(stale)
        except Exception:
            pass

    def _mark_lineage_samples_fixed(self, attempt: object) -> None:
        """Mark prior blocked attempt's recorded samples fixed (§11 repair lineage).

        After a clean semantic validation, any prior attempt in the repair
        lineage (reachable via ``repair_of_attempt_id``) that was BLOCKED
        has its recorded samples marked fixed in the Error Book. The entry
        stays OPEN until the pass_count threshold — sample fixed ≠ entry
        CLOSED (§11).
        """

        if self._error_book is None:
            return
        repair_of = getattr(attempt, "repair_of_attempt_id", None)
        if not repair_of:
            return
        try:
            prior = self._attempt_store.load(repair_of)
        except Exception:
            return
        # §20.10: if the prior blocked attempt was certified against a
        # different source universe than this repair attempt, its samples
        # are from a stale universe and must NOT be auto-marked fixed.
        prior_digest = getattr(prior, "projection_digest", None)
        current_digest = getattr(attempt, "projection_digest", None)
        if prior_digest is not None and current_digest is not None:
            if prior_digest != current_digest:
                return
        for sample in getattr(prior, "recorded_error_samples", ()):
            entry_id = getattr(sample, "entry_id", None)
            sample_id = getattr(sample, "sample_id", None)
            if not entry_id or not sample_id:
                continue
            try:
                self._error_book.mark_sample_fixed(
                    entry_id,
                    sample_id,
                    build_attempt_id=getattr(attempt, "attempt_id", None),
                )
            except (ValueError, KeyError):
                # Entry may have been retracted; repair lineage is best-effort.
                pass

    def _legacy_publish_without_store(self, source_runs: object) -> object:
        """Backward-compat publish path when no attempt store is wired (§26).

        Accepts the old ``(source_runs, areas)`` positional pair. Old tests
        and workspaces without a validation attempt store use this path.
        """

        # This branch is only reached when ``_attempt_store is None``. The
        # caller passed the old (source_runs, areas) pair as a single tuple
        # in the first positional slot. Unpack defensively.
        if not isinstance(source_runs, tuple) or len(source_runs) != 2:
            raise WikiBuildError(
                "publish requires a validation attempt_id (or, for legacy "
                "callers, (source_runs, areas) when no store is wired)"
            )
        runs, areas = source_runs
        projection = self._projection.project()
        if runs != projection.source_runs:
            raise WikiBuildError(
                "submitted source_runs do not match the current Wiki projection"
            )
        if self._error_book is not None:
            issues = LocalWikiPublisher.collect_structural_issues(areas, projection)
            if issues:
                self._error_book.record_issues(issues, build_attempt_id=None)
                raise WikiBuildError(
                    "Wiki build failed structural validation; recorded to Error Book"
                )
            if not self._has_clean_semantic_attempt(areas):
                raise WikiBuildError(
                    "Wiki publish requires a prior clean semantic validation attempt"
                )
        result = self._publisher.publish(projection, areas)
        if self._error_book is not None:
            from .wiki_error_book import STRUCTURAL_CATEGORIES

            self._error_book.record_clean(
                tuple(STRUCTURAL_CATEGORIES),
                build_attempt_id=None,
            )
            self._clean_semantic_attempts.discard(self._areas_hash(areas))
        return result


class WikiQueryService:
    """Return grouped deterministic substring matches over a published Wiki."""

    def __init__(self, publisher: LocalWikiPublisher) -> None:
        self._publisher = publisher

    def query(self, query: str, *, limit: int = 10) -> WikiQueryResult:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Wiki query must be a non-empty string")
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
            or limit > 100
        ):
            raise ValueError("Wiki query limit must be from 1 to 100")
        manifest = self._publisher.read_manifest()
        needle = query.strip().casefold()
        area_hits = tuple(
            WikiAreaQueryHit(
                title=area.title,
                path=f"areas/{area.slug}/INDEX.md",
                scope=area.scope,
            )
            for area in manifest.areas
            if needle in f"{area.title}\n{area.scope}".casefold()
        )[:limit]
        page_hits: list[WikiQueryHit] = []
        for page in manifest.pages:
            content = self._publisher.read_page(page)
            if needle not in f"{page.title}\n{content}".casefold():
                continue
            page_hits.append(
                WikiQueryHit(
                    title=page.title,
                    path=page.path,
                    excerpt=" ".join(content.split())[:280],
                    contributing_refs=page.contributing_refs,
                )
            )
            if len(page_hits) == limit:
                break
        paper_hits = tuple(
            paper
            for paper in self._publisher.read_papers(manifest)
            if needle
            in "\n".join(
                (
                    paper.title,
                    *paper.authors,
                    paper.doi or "",
                    paper.arxiv_id or "",
                )
            ).casefold()
        )[:limit]
        return WikiQueryResult(
            query=query.strip(),
            area_hits=area_hits,
            page_hits=tuple(page_hits),
            paper_hits=paper_hits,
        )
