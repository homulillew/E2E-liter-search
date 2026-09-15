"""Render the certified six-part reading guide, without inferring organization."""
from __future__ import annotations

import base64
import hashlib
import html
import re

from .citations import DeterministicCitationRenderer
from .context import DeliveryView
from .reporting import ReportManuscript
from .html_report import (
    HtmlReportError, _ROOT, _CITE, _NAV, _bind_math, _key, _markdown_parser, _paper_key, _url,
)

SECTIONS = (
    ("evolution", "演进脉络", "先看关键阶段，再理解不同研究方向的来由。"),
    ("paths", "发展路径 × 必读论文", "每条路径先说明核心逻辑，再给出代表论文与阅读重点。"),
    ("basics", "基础打底论文", "进入具体路径前，可先补齐这些共同基础。"),
    ("review", "综述与博客", "补充领域全貌、概念联系与研究背景。"),
    ("order", "推荐阅读顺序", "按知识依赖分步阅读，每一步都有具体目标。"),
    ("lookup", "链接速查表", "按用途汇总原文与代码链接，可整组复制。"),
)


class _Fragments:
    """Parse every displayed fragment before one ordered offline math batch."""
    _MARKER = re.compile(r'<reader-fragment data-index="(\d+)"></reader-fragment>')

    def __init__(self, resolve_tokens):
        self.md = _markdown_parser()
        self.parts = []
        self.resolve_tokens = resolve_tokens

    def add(self, text: str, *, inline: bool = False) -> str:
        source = self.resolve_tokens(text)
        tokens = self.md.parseInline(source) if inline else self.md.parse(source)
        index = len(self.parts)
        self.parts.append(tokens)
        return f'<reader-fragment data-index="{index}"></reader-fragment>'

    def finish(self, page: str) -> str:
        _bind_math(self.md, [token for part in self.parts for token in part])
        # One replacement pass: manuscript text cannot become a template marker.
        return self._MARKER.sub(
            lambda match: self.md.renderer.render(self.parts[int(match[1])], self.md.options, {}), page,
        )


def render_reading_guide_html(view: DeliveryView, manuscript: ReportManuscript, rendered_markdown: str) -> str:
    guide = manuscript.reading_guide
    if guide is None:
        raise HtmlReportError("structured HTML requires a reading guide")
    renderer = DeterministicCitationRenderer()
    if renderer.render(view, manuscript) != rendered_markdown:
        raise HtmlReportError("HTML input does not match the current rendered manuscript")
    audit = renderer.audit(view, manuscript)
    papers = {paper.ref: paper for paper in view.papers}
    resolved = {entry.citation_id: entry for entry in audit.citations}
    keys = {ref: _paper_key(papers[ref]) for ref in audit.bibliography_paper_refs}
    numbers = {ref: index for index, ref in enumerate(audit.bibliography_paper_refs, 1)}
    all_cards = [card for path in guide.paths for card in path.papers] + list(guide.basics) + list(guide.reviews)
    card_refs = {resolved[card.citation_id].paper_ref for card in all_cards}
    if not set(audit.bibliography_paper_refs).issubset(card_refs):
        raise HtmlReportError("every cited source in a reading guide needs a paper card")
    labels = {}
    for card in all_cards:
        labels.setdefault(resolved[card.citation_id].paper_ref, card.label)

    def resolve_tokens(text: str) -> str:
        def cite(match):
            entry = resolved[match[1]]
            return f'[{entry.citation_number}](#paper-{keys[entry.paper_ref]})'

        def navigate(match):
            entry = resolved[match[1]]
            label = renderer._markdown_link_label(match[2])
            return f'[{label}](#paper-{keys[entry.paper_ref]})'

        return _NAV.sub(navigate, _CITE.sub(cite, text))

    fragments = _Fragments(resolve_tokens)
    title = fragments.add(guide.title, inline=True)
    intro = fragments.add(guide.intro)

    def chips(citation_ids, *, chain: bool = False) -> str:
        items = []
        for index, citation_id in enumerate(citation_ids):
            ref = resolved[citation_id].paper_ref
            if chain and index:
                items.append('<span class="chip-arrow" aria-hidden="true">→</span>')
            items.append(f'<a class="paper-chip" href="#paper-{keys[ref]}">{html.escape(labels[ref])}</a>')
        return '<div class="paper-chips">' + "".join(items) + "</div>"

    timeline = []
    for milestone in guide.evolution:
        timeline.append(
            '<article class="timeline-item"><div class="timeline-period">'
            + fragments.add(milestone.period, inline=True) + '</div><div class="timeline-body"><h3>'
            + fragments.add(milestone.title, inline=True) + '</h3><div class="prose">'
            + fragments.add(milestone.summary) + '</div>' + chips(milestone.citation_ids) + '</div></article>'
        )
    changes = []
    for index, change in enumerate(guide.changes, 1):
        changes.append(
            f'<article class="change-item"><span class="change-number">{index}</span><div><strong>'
            + fragments.add(change.title, inline=True) + '</strong><div class="prose">'
            + fragments.add(change.summary) + '</div>' + chips(change.citation_ids) + '</div></article>'
        )

    anchored = set()

    def card_markup(card, *, compact: bool = False) -> str:
        citation = resolved[card.citation_id]
        paper = papers[citation.paper_ref]
        key = keys[paper.ref]
        anchor = f' id="paper-{key}"' if key not in anchored else ""
        anchored.add(key)
        authors = ", ".join(paper.authors[:3]) + (" 等" if len(paper.authors) > 3 else "")
        date = str(paper.publication_date or paper.publication_year or "")
        metadata = " · ".join(value for value in (authors, date) if value)
        original = _url(paper.canonical_url)
        code = _url(getattr(card, "code_url", ""))
        links = []
        if original:
            links.append(f'<a class="paper-link" href="{html.escape(original, quote=True)}" target="_blank" rel="noopener noreferrer">阅读原文 ↗</a>')
        if code:
            links.append(f'<a class="paper-link code-link" href="{html.escape(code, quote=True)}" target="_blank" rel="noopener noreferrer">代码仓库 ↗</a>')
        focus = '<p class="paper-focus">' + fragments.add(card.focus, inline=True) + '</p>' if card.focus else ""
        note = fragments.add(card.note + f" {{{{cite:{card.citation_id}}}}}")
        details = fragments.add(card.details) if card.details else ""
        source_parts = []
        if len(paper.authors) > 3:
            source_parts.append("作者：" + ", ".join(paper.authors))
        if paper.doi:
            source_parts.append("DOI " + paper.doi)
        if paper.arxiv_id:
            source_parts.append("arXiv " + paper.arxiv_id)
        locator_names = {"section": "章节", "page": "页码", "figure": "图", "table": "表", "appendix": "附录", "paragraph": "段落"}
        if citation.locator is not None:
            source_parts.append(locator_names.get(citation.locator.kind, citation.locator.kind) + "：" + citation.locator.value)
        evidence = '<p>' + html.escape(" · ".join(source_parts)) + '</p>' if source_parts else ""
        more = ('<details class="paper-evidence"><summary>细节与引用位置</summary><div class="prose">'
                + details + evidence + '</div></details>') if details or evidence else ""
        label = f'<span class="paper-label">{html.escape(card.label)}</span>' if card.label not in paper.title else ""
        return (
            f'<article class="paper-card{" ref-card" if compact else ""}" data-paper-key="{key}"{anchor}>'
            f'<label class="read-control"><input class="read-toggle" type="checkbox" data-paper-key="{key}" '
            f'aria-label="标记已读：{html.escape(paper.title, quote=True)}"><span>已读</span></label>'
            f'<span class="paper-number">[{numbers[paper.ref]}]</span><h3 class="paper-title">{html.escape(paper.title)}{label}</h3>'
            f'<p class="paper-meta">{html.escape(metadata)}</p>{focus}<div class="paper-note prose">{note}</div>'
            f'<div class="paper-actions">{"".join(links)}</div>{more}</article>'
        )

    paths = []
    for index, path in enumerate(guide.paths, 1):
        heading = fragments.add(path.title, inline=True)
        logic = fragments.add(path.logic)
        cards = "".join(card_markup(card) for card in path.papers)
        paths.append(
            f'<article class="guide-path report-section" id="path-{html.escape(path.path_id, quote=True)}" data-path-id="{html.escape(path.path_id, quote=True)}">'
            f'<details class="section-disclosure" open><summary><span class="path-number">P{index}</span>'
            f'<span class="section-title">{heading}</span><span class="section-count">路径 {index} · {len(path.papers)} 篇</span></summary>'
            f'<div class="section-content"><div class="path-logic"><strong>核心逻辑</strong><div class="prose">{logic}</div></div>'
            f'<div class="path-papers">{cards}</div></div></details></article>'
        )
    basics = "".join(card_markup(card, compact=True) for card in guide.basics)
    reviews = "".join(card_markup(card, compact=True) for card in guide.reviews)
    steps = []
    for index, step in enumerate(guide.reading_steps, 1):
        steps.append(
            f'<article class="reading-step"><div class="step-number">{index}</div><div class="step-body"><h3>'
            + fragments.add(step.title, inline=True) + '</h3><div class="prose">' + fragments.add(step.purpose)
            + '</div>' + chips(step.citation_ids, chain=True) + '</div></article>'
        )

    lookup_groups = []
    for group_id, heading, entries in (
        ("paths", "核心论文", [card for path in guide.paths for card in path.papers]),
        ("basics", "基础论文", guide.basics),
        ("review", "综述与博客", guide.reviews),
    ):
        seen = set()
        lines = []
        for card in entries:
            ref = resolved[card.citation_id].paper_ref
            original = _url(papers[ref].canonical_url)
            code = _url(getattr(card, "code_url", ""))
            identity = (keys[ref], original, code)
            if identity in seen:
                continue
            seen.add(identity)
            links = "  |  ".join(value for value in (original, code) if value)
            lines.append(f'{card.label}  {links or "原文地址未提供"}')
        if lines:
            lookup_groups.append(
                f'<div class="lookup-group"><header><h3>{heading}</h3><button class="copy-links" data-copy-target="lookup-{group_id}">复制链接</button></header>'
                f'<pre id="lookup-{group_id}">{html.escape(chr(10).join(lines))}</pre></div>'
            )

    bodies = (
        '<div class="timeline">' + "".join(timeline) + '</div><div class="changes">' + "".join(changes) + '</div>',
        '<div id="pathsBox">' + "".join(paths) + '</div>',
        '<div class="ref-list">' + (basics or '<p class="empty-group">本次调研未单列基础论文。</p>') + '</div>',
        '<div class="ref-list">' + (reviews or '<p class="empty-group">本次调研未收录独立综述或博客。</p>') + '</div>',
        '<div class="reading-steps">' + "".join(steps) + '</div>',
        "".join(lookup_groups) + '<p id="copy-status" role="status" aria-live="polite"></p>',
    )
    sections = []
    navigation = []
    for index, ((section_id, heading, subtitle), body) in enumerate(zip(SECTIONS, bodies, strict=True), 1):
        navigation.append(f'<a href="#{section_id}"><span>{index:02d}</span>{heading}</a>')
        sections.append(f'<section class="guide-section" id="{section_id}"><div class="sec-head"><span class="sec-idx">{index:02d}</span><h2>{heading}</h2></div><p class="sec-sub">{subtitle}</p>{body}</section>')

    css = (_ROOT / "report_assets/report.css").read_text(encoding="utf-8")
    js = (_ROOT / "report_assets/report.js").read_text(encoding="utf-8")
    script_hash = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
    count = len(set(keys.values()))
    page = f'''<!doctype html>
<html lang="zh-CN" data-report-key="{_key(view.contract.mission)}" data-presentation="reading-guide">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{script_hash}'; style-src 'unsafe-inline'; img-src data:; font-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>{html.escape(guide.title)} · 论文阅读指南</title><style>{css}</style></head>
<body><a class="skip-link" href="#main">跳到正文</a><button id="sidebar-backdrop" class="sidebar-backdrop" aria-label="关闭目录" hidden></button>
<aside id="sidebar" class="sidebar" aria-label="阅读指南导航"><a class="brand" href="#overview"><span class="brand-mark" aria-hidden="true">研</span><span class="brand-text">论文阅读指南<small>RESEARCH PATHS</small></span></a>
<button id="sidebar-close" class="icon-button" aria-label="关闭目录">×</button><div class="progress-card"><div class="progress-heading">阅读进度 <span id="progress-text">0 / {count}</span></div><progress id="progress-bar" max="{max(count, 1)}" value="0" aria-label="阅读进度"></progress><p>按问题选路径，按需读论文。</p></div>
<p class="nav-label">目录</p><nav class="sidebar-nav">{"".join(navigation)}</nav><div class="sidebar-footer"><button id="reset-progress">重置阅读进度</button><p id="storage-note">已读记录保存在当前浏览器。</p></div></aside>
<main id="main"><header class="topbar"><button id="menu-toggle" class="icon-button" aria-expanded="false" aria-controls="sidebar" aria-label="打开目录">☰</button><div class="search-box"><span aria-hidden="true">⌕</span><label class="sr-only" for="search">搜索论文、方法或关键词</label><input id="search" type="search" placeholder="搜索论文、方法或关键词…" autocomplete="off"><button id="clear-search" aria-label="清空搜索">×</button><kbd>/</kbd></div><button id="print-report" class="toolbar-button">打印 / PDF</button></header>
<div class="page-content"><header class="hero" id="overview"><p class="eyebrow">READING PATHS <span>研究脉络与论文</span></p><h1>{title}</h1><div class="hero-summary prose">{intro}</div><div class="stats"><div class="stat"><strong>{len(guide.paths):02d}</strong><span>发展路径</span></div><div class="stat"><strong>{count:02d}</strong><span>阅读资料</span></div><div class="stat"><strong>{len(guide.reading_steps):02d}</strong><span>阅读阶段</span></div></div></header>
<div class="report-toolbar"><div><label class="unread-filter"><input id="unread-only" type="checkbox"> 只看未读论文</label><span id="search-status" role="status" aria-live="polite"></span></div><div class="toolbar-actions"><button id="expand-all">展开路径</button><button id="collapse-all">收起路径</button></div></div>
<div id="empty-state" hidden><h2>没有找到匹配内容</h2><p>试试更短的关键词，或清空搜索。</p></div>{"".join(sections)}
<footer class="source-notice">按路径查找问题，按阅读顺序补齐基础。论文短评中的适用条件与引用位置可随原文核对。</footer></div></main>
<noscript><p class="noscript-note">当前浏览器未启用 JavaScript。正文、引用和路径折叠仍可使用。</p></noscript><script>{js}</script></body></html>'''
    return fragments.finish(page)
