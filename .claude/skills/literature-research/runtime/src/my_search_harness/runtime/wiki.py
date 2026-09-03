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
    """

    def __init__(
        self,
        projection: WikiProjectionService,
        publisher: LocalWikiPublisher,
        error_book: object | None = None,
    ) -> None:
        self._projection = projection
        self._publisher = publisher
        self._error_book = error_book
        # In-memory registry of clean semantic-validation attempts, keyed by a
        # content hash of the areas tuple (§19, TEST 24). A clean attempt for
        # a given draft authorizes a subsequent publish of that same draft.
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

    def semantic_validation_input(
        self,
        areas: tuple[WikiAreaDraft, ...],
    ) -> WikiSemanticValidationInput:
        """Provenance-bounded per-page context for semantic validation (§16).

        For each WikiPageDraft, resolve its contributing_refs against the
        accepted Research State (reuse the existing inspect resolver) and
        return the page markdown + the accepted object JSON behind its refs.
        This is page-local and bounded — NOT entire-wiki-vs-entire-universe.
        """

        from .wiki_error_book import WikiErrorCategory

        projection = self._projection.project()
        structural = LocalWikiPublisher.collect_structural_issues(areas, projection)
        # Semantic validation is only meaningful once structural validation is
        # clean: broken provenance or leaked refs make semantic judgment moot.
        if structural:
            raise WikiBuildError(
                "Wiki semantic validation requires a structurally clean draft"
            )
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
            source_runs=projection.source_runs,
            pages=tuple(pages),
        )

    def submit_semantic_validation(
        self,
        attempt_id: str,
        areas: tuple[WikiAreaDraft, ...],
        issues: tuple  # tuple[WikiValidationIssue, ...]
    ) -> WikiSemanticValidationResult:
        """Record host-supplied typed semantic issues (§17, §20).

        The runtime validates: each issue's category is a SEMANTIC category,
        and each issue's contributing_refs belong to the draft's source
        universe (structural provenance was already checked clean by
        ``semantic_validation_input``). Non-empty issues record to the Error
        Book and return BLOCKED; empty issues mark the attempt clean (advances
        pass_count on full clean, authorizes publish).
        """

        from .wiki_error_book import (
            SEMANTIC_CATEGORIES,
            WikiErrorCategory,
            WikiValidationIssue,
        )

        if not isinstance(attempt_id, str) or not attempt_id:
            raise ValueError("attempt_id must be a non-empty string")
        if not isinstance(issues, tuple):
            raise ValueError("issues must be a tuple")
        projection = self._projection.project()
        allowed_refs = {
            run.run_id: {
                *(item.ref for item in run.approaches),
                *(item.ref for item in run.findings),
                *(item.ref for item in run.open_problems),
                *(item.ref for item in run.papers),
            }
            for run in projection.runs
        }
        draft_refs: set[tuple[str, str]] = set()
        for area in areas:
            for page in area.pages:
                for ref in page.contributing_refs:
                    draft_refs.add((ref.run_id, ref.research_ref))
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
            for ref in issue.contributing_refs:
                if (ref.run_id, ref.research_ref) not in draft_refs:
                    raise ValueError(
                        "semantic issue contributing_refs must belong to the draft's source universe"
                    )
            validated.append(issue)
        areas_hash = self._areas_hash(areas)
        if not validated:
            self._clean_semantic_attempts.add(areas_hash)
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
        self._clean_semantic_attempts.discard(areas_hash)
        recorded = 0
        if self._error_book is not None:
            ledger = self._error_book.record_issues(
                tuple(validated),
                build_attempt_id=attempt_id,
            )
            recorded = len(ledger)
        return WikiSemanticValidationResult(
            attempt_id=attempt_id,
            status="BLOCKED",
            recorded_issue_count=recorded,
        )

    def publish(
        self,
        source_runs: tuple[WikiSourceRun, ...],
        areas: tuple[WikiAreaDraft, ...],
    ) -> WikiPublicationResult:
        projection = self._projection.project()
        if source_runs != projection.source_runs:
            raise WikiBuildError(
                "submitted source_runs do not match the current Wiki projection"
            )
        # Structural validation with Error Book recording (§19, §21).
        if self._error_book is not None:
            issues = LocalWikiPublisher.collect_structural_issues(areas, projection)
            if issues:
                self._error_book.record_issues(
                    issues,
                    build_attempt_id=None,
                )
                raise WikiBuildError(
                    "Wiki build failed structural validation; recorded to Error Book"
                )
            # Require a prior clean semantic-validation attempt for this
            # draft (§19, TEST 24). Without it, the build cannot publish.
            if not self._has_clean_semantic_attempt(areas):
                raise WikiBuildError(
                    "Wiki publish requires a prior clean semantic validation attempt"
                )
        result = self._publisher.publish(projection, areas)
        # On successful publication, record a clean structural cycle so OPEN
        # structural entries advance toward CLOSE (§12, TEST 25).
        if self._error_book is not None:
            from .wiki_error_book import STRUCTURAL_CATEGORIES

            self._error_book.record_clean(
                tuple(STRUCTURAL_CATEGORIES),
                build_attempt_id=None,
            )
            self._clean_semantic_attempts.discard(self._areas_hash(areas))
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
        """Stable content hash for an areas tuple (attempt registry key)."""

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
        return self._areas_hash(areas) in self._clean_semantic_attempts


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
