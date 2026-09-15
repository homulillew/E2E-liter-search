"""Reader-facing report structure shared by authoring, review and HTML.

Models choose the milestones, paths and reading advice. This module owns only
the fixed shape, citation bindings and a complete Markdown review surface.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, fields
from urllib.parse import urlsplit


class ReadingGuideError(ValueError):
    """The structured guide cannot be reviewed or rendered consistently."""


@dataclass(slots=True, frozen=True, kw_only=True)
class GuideMilestone:
    period: str
    title: str
    summary: str
    citation_ids: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class GuideChange:
    title: str
    summary: str
    citation_ids: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class GuidePaperCard:
    citation_id: str
    label: str
    note: str
    focus: str = ""
    details: str = ""
    code_url: str = ""


@dataclass(slots=True, frozen=True, kw_only=True)
class GuidePath:
    path_id: str
    title: str
    logic: str
    papers: tuple[GuidePaperCard, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class GuideReadingStep:
    title: str
    purpose: str
    citation_ids: tuple[str, ...]


@dataclass(slots=True, frozen=True, kw_only=True)
class ReadingGuide:
    title: str
    intro: str
    evolution: tuple[GuideMilestone, ...]
    changes: tuple[GuideChange, ...]
    paths: tuple[GuidePath, ...]
    basics: tuple[GuidePaperCard, ...]
    reviews: tuple[GuidePaperCard, ...]
    reading_steps: tuple[GuideReadingStep, ...]


_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")


def _text(value: object, name: str, *, optional: bool = False) -> None:
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ReadingGuideError(f"{name} must be {'a string' if optional else 'non-empty text'}")


def _identifier(value: object, name: str) -> None:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise ReadingGuideError(f"{name} must match [A-Za-z][A-Za-z0-9_-]{{0,63}}")


def _heading(value: object, name: str) -> None:
    _text(value, name)
    if "\r" in value or "\n" in value:
        raise ReadingGuideError(f"{name} must be a single-line heading")


def _items(value: object, item_type: type, name: str, *, empty: bool = False) -> None:
    if not isinstance(value, tuple) or not all(isinstance(item, item_type) for item in value):
        raise ReadingGuideError(f"{name} must be a tuple of {item_type.__name__}")
    if not empty and not value:
        raise ReadingGuideError(f"{name} must contain at least one item")


def validate_reading_guide(
    guide: object, citation_ids: tuple[str, ...] | None = None,
) -> None:
    """Check shape and references without scoring or rewriting author prose."""
    if not isinstance(guide, ReadingGuide):
        raise ReadingGuideError("reading_guide must be a ReadingGuide")
    _heading(guide.title, "reading_guide.title")
    _text(guide.intro, "reading_guide.intro")
    for field_name, item_type, allow_empty in (
        ("evolution", GuideMilestone, False), ("changes", GuideChange, False),
        ("paths", GuidePath, False), ("basics", GuidePaperCard, True),
        ("reviews", GuidePaperCard, True), ("reading_steps", GuideReadingStep, False),
    ):
        _items(getattr(guide, field_name), item_type, field_name, empty=allow_empty)

    referenced: set[str] = set()
    card_ids: set[str] = set()

    def references(value: tuple[str, ...], name: str) -> None:
        _items(value, str, name)
        for item in value:
            _identifier(item, name)
        if len(set(value)) != len(value):
            raise ReadingGuideError(f"{name} contains duplicate citation ids")
        referenced.update(value)

    def cards(value: tuple[GuidePaperCard, ...], name: str) -> None:
        seen: set[str] = set()
        for card in value:
            _identifier(card.citation_id, f"{name}.citation_id")
            _text(card.label, f"{name}.label")
            if card.label != card.label.strip() or re.search(r"[{}|\r\n]", card.label):
                raise ReadingGuideError(f"{name}.label must be a single navigation label without {{, }}, or |")
            _text(card.note, f"{name}.note")
            _text(card.focus, f"{name}.focus", optional=True)
            _text(card.details, f"{name}.details", optional=True)
            _text(card.code_url, f"{name}.code_url", optional=True)
            if card.code_url:
                try:
                    url = urlsplit(card.code_url)
                    valid = url.scheme.lower() in ("http", "https") and bool(url.hostname)
                except ValueError:
                    valid = False
                if not valid or any(character.isspace() for character in card.code_url):
                    raise ReadingGuideError(f"{name}.code_url must be an HTTP or HTTPS URL")
            if card.citation_id in seen:
                raise ReadingGuideError(f"{name} contains duplicate citation id {card.citation_id!r}")
            seen.add(card.citation_id)
            card_ids.add(card.citation_id)
            referenced.add(card.citation_id)

    for milestone in guide.evolution:
        for name in ("period", "title"):
            _heading(getattr(milestone, name), f"evolution.{name}")
        _text(milestone.summary, "evolution.summary")
        references(milestone.citation_ids, "evolution.citation_ids")
    for change in guide.changes:
        _heading(change.title, "changes.title")
        _text(change.summary, "changes.summary")
        references(change.citation_ids, "changes.citation_ids")
    path_ids: set[str] = set()
    for path in guide.paths:
        _identifier(path.path_id, "paths.path_id")
        if path.path_id in path_ids:
            raise ReadingGuideError(f"duplicate path_id {path.path_id!r}")
        path_ids.add(path.path_id)
        _heading(path.title, "paths.title")
        _text(path.logic, "paths.logic")
        _items(path.papers, GuidePaperCard, "paths.papers")
        cards(path.papers, f"path {path.path_id}")
    cards(guide.basics, "basics")
    cards(guide.reviews, "reviews")
    for step in guide.reading_steps:
        _heading(step.title, "reading_steps.title")
        _text(step.purpose, "reading_steps.purpose")
        references(step.citation_ids, "reading_steps.citation_ids")
        missing_cards = set(step.citation_ids) - card_ids
        if missing_cards:
            raise ReadingGuideError(f"reading_steps must reference paper cards: {sorted(missing_cards)!r}")
    if citation_ids is not None:
        _items(citation_ids, str, "citations", empty=True)
        missing = referenced - set(citation_ids)
        if missing:
            raise ReadingGuideError(f"reading_guide references undeclared citations: {sorted(missing)!r}")
        without_cards = set(citation_ids) - card_ids
        if without_cards:
            raise ReadingGuideError(f"declared citations must have paper cards: {sorted(without_cards)!r}")
    missing_cards = referenced - card_ids
    if missing_cards:
        raise ReadingGuideError(f"guide references must have paper cards: {sorted(missing_cards)!r}")


def reading_guide_from_mapping(value: object) -> ReadingGuide:
    """Deserialize stored/CLI JSON with the same strict nested field contract."""
    def parse(raw: object, cls: type, child_fields: Mapping[str, type] | None = None):
        if not isinstance(raw, Mapping):
            raise ReadingGuideError(f"{cls.__name__} must be an object")
        allowed = {item.name for item in fields(cls)}
        extra = set(raw) - allowed
        if extra:
            raise ReadingGuideError(f"{cls.__name__} has unknown fields: {sorted(extra)!r}")
        kwargs = dict(raw)
        for name, child in (child_fields or {}).items():
            if name not in kwargs:
                continue
            items = kwargs[name]
            if not isinstance(items, (list, tuple)):
                raise ReadingGuideError(f"{cls.__name__}.{name} must be an array")
            kwargs[name] = tuple(
                item if child is str else parse(
                    item, child,
                    {"papers": GuidePaperCard} if child is GuidePath else
                    {"citation_ids": str} if child in (GuideMilestone, GuideChange, GuideReadingStep) else None,
                )
                for item in items
            )
        try:
            return cls(**kwargs)
        except TypeError as exc:
            raise ReadingGuideError(f"invalid {cls.__name__}: {exc}") from exc

    guide = parse(value, ReadingGuide, {
        "evolution": GuideMilestone, "changes": GuideChange, "paths": GuidePath,
        "basics": GuidePaperCard, "reviews": GuidePaperCard, "reading_steps": GuideReadingStep,
    })
    validate_reading_guide(guide)
    return guide


def reading_guide_markdown(guide: ReadingGuide) -> str:
    """Expose every authored field to the existing Reader and Integrity gates."""
    validate_reading_guide(guide)

    def citations(ids: tuple[str, ...]) -> str:
        return " ".join("{{cite:" + citation_id + "}}" for citation_id in ids)

    def link(card: GuidePaperCard) -> str:
        return "{{paper:" + card.citation_id + "|" + card.label + "}}"

    def card_lines(cards: tuple[GuidePaperCard, ...]) -> list[str]:
        result: list[str] = []
        for card in cards:
            result.append(f"#### {link(card)}")
            if card.focus:
                result.append(f"**阅读重点：** {card.focus}")
            result.append(f"{card.note} {citations((card.citation_id,))}")
            if card.code_url:
                destination = card.code_url.replace("\\", "%5C").replace("(", "%28").replace(")", "%29").replace("<", "%3C").replace(">", "%3E")
                result.append(f"[代码]({destination})")
            if card.details:
                result.append(
                    "<details>\n<summary>扩展细节（默认折叠）</summary>\n\n"
                    + card.details + "\n\n</details>"
                )
        return result

    lines = [f"# {guide.title}", guide.intro, "## 演进脉络"]
    for milestone in guide.evolution:
        lines.extend((f"### {milestone.period} · {milestone.title}",
                      f"{milestone.summary} {citations(milestone.citation_ids)}"))
    lines.append("### 主要变化")
    for change in guide.changes:
        lines.extend((f"#### {change.title}", f"{change.summary} {citations(change.citation_ids)}"))
    lines.append("## 发展路径与必读论文")
    for index, path in enumerate(guide.paths, 1):
        lines.extend((f"### P{index} · {path.title}", f"**阅读逻辑：** {path.logic}"))
        lines.extend(card_lines(path.papers))
    for title, cards in (("基础打底论文", guide.basics), ("综述与博客", guide.reviews)):
        lines.append(f"## {title}")
        lines.extend(card_lines(cards) if cards else ["本次调研未收录此类材料。"])
    all_cards: dict[str, GuidePaperCard] = {}
    for card in (*[card for path in guide.paths for card in path.papers], *guide.basics, *guide.reviews):
        all_cards.setdefault(card.citation_id, card)
    lines.append("## 推荐阅读顺序")
    for index, step in enumerate(guide.reading_steps, 1):
        chain = " → ".join(link(all_cards[citation_id]) for citation_id in step.citation_ids)
        lines.extend((f"### {index}. {step.title}", step.purpose, chain))
    lines.append("## 链接速查表")
    lines.append("\n".join(f"- {link(card)}" for card in all_cards.values()))
    return "\n\n".join(lines) + "\n"
