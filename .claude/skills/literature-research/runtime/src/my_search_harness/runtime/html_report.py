"""A fixed, offline reading surface for certified research manuscripts.

New manuscripts supply a structured reading guide and citations, never page code.
This module dispatches their six-part renderer and retains the legacy Markdown
renderer. All research prose is authored and reviewed before either presentation;
rendering adds only layout, identity metadata, and declared citation locators.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
import subprocess
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.dollarmath import dollarmath_plugin

from .citations import DeterministicCitationRenderer
from .context import DeliveryView, PaperIndexEntry
from .reporting import ReportManuscript

_ROOT = Path(__file__).resolve().parent
_CITE = re.compile(r"\{\{cite:([A-Za-z][A-Za-z0-9_-]{0,63})\}\}")
_NAV = re.compile(r"\{\{paper:([A-Za-z][A-Za-z0-9_-]{0,63})\|([^{}|\r\n]+)\}\}")


class HtmlReportError(RuntimeError):
    """The certified manuscript could not be rendered without losing content."""


def _key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:20]


def _url(value: str | None) -> str | None:
    if not value or any(ord(char) < 32 for char in value):
        return None
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() in {"https", "http"} and parsed.hostname:
            return value.strip()
    except ValueError:
        pass
    return None


def _paper_key(paper: PaperIndexEntry) -> str:
    # DOI/arXiv survive bibliography reordering and repeated citations. A Run
    # stable ref remains the fallback for sources without canonical identity.
    if paper.doi:
        identity = "doi:" + paper.doi.lower().removeprefix("https://doi.org/")
    elif paper.arxiv_id:
        identity = "arxiv:" + re.sub(r"v\d+$", "", paper.arxiv_id)
    else:
        identity = _url(paper.canonical_url) or paper.ref
    return _key(identity)


def _walk(tokens: Iterable[Token]) -> Iterable[Token]:
    for token in tokens:
        yield token
        if token.children:
            yield from _walk(token.children)


def _plain(tokens: Iterable[Token]) -> str:
    return "".join(
        token.content if token.type not in {"softbreak", "hardbreak"} else " "
        for token in _walk(tokens)
        if token.type in {"text", "code_inline", "math_inline", "math_inline_double", "softbreak", "hardbreak"}
    ).strip()


def _bracket_math(state, silent: bool) -> bool:
    opener = state.src[state.pos : state.pos + 2]
    if opener not in {r"\(", r"\["}:
        return False
    closer = r"\)" if opener == r"\(" else r"\]"
    end = state.src.find(closer, state.pos + 2)
    if end < 0:
        return False
    if not silent:
        token = state.push("math_inline" if opener == r"\(" else "math_inline_double", "math", 0)
        token.content = state.src[state.pos + 2 : end]
    state.pos = end + 2
    return True


def _bracket_math_block(state, start_line: int, end_line: int, silent: bool) -> bool:
    if state.sCount[start_line] - state.blkIndent >= 4:
        return False
    first = state.src[state.bMarks[start_line] + state.tShift[start_line] : state.eMarks[start_line]]
    if not first.startswith(r"\["):
        return False
    parts = []
    for line in range(start_line, end_line):
        part = state.src[state.bMarks[line] + state.tShift[line] : state.eMarks[line]]
        if line == start_line:
            part = part[2:]
        closing = part.find(r"\]")
        if closing >= 0:
            if part[closing + 2 :].strip():
                return False  # Inline parsing preserves trailing prose.
            parts.append(part[:closing])
            if not silent:
                token = state.push("math_block", "math", 0)
                token.block = True
                token.content = "\n".join(parts)
                token.map = [start_line, line + 1]
                state.line = line + 1
            return True
        parts.append(part)
    return False


def _safe_svg(source: str) -> str:
    """Keep geometric MathJax output; strip TeX-generated links, CSS and events."""
    try:
        root = ET.fromstring(source)
    except ET.ParseError as error:
        raise HtmlReportError("MathJax returned malformed SVG") from error
    allowed_tags = {"svg", "g", "path", "defs", "use", "rect", "line", "circle",
                    "ellipse", "polygon", "polyline", "text", "tspan", "title", "desc"}
    allowed_attrs = {"width", "height", "viewBox", "d", "fill", "stroke", "stroke-width",
                     "transform", "x", "y", "x1", "y1", "x2", "y2", "rx", "ry", "r",
                     "cx", "cy", "points", "preserveAspectRatio", "focusable", "role",
                     "font-size", "font-family", "font-weight", "font-style", "text-anchor"}

    def clean(node: ET.Element) -> str:
        tag = node.tag.rsplit("}", 1)[-1]
        children = "".join(clean(child) + html.escape(child.tail or "") for child in node)
        text = html.escape(node.text or "") + children
        if tag not in allowed_tags:
            return text if tag in {"a", "span"} else ""
        attrs = []
        for name, value in node.attrib.items():
            if name in allowed_attrs and not re.search(r"url\s*\(|[<>]", value, re.I):
                attrs.append(f' {name}="{html.escape(value, quote=True)}"')
            elif name == "style" and re.fullmatch(r"vertical-align:\s*-?[\d.]+(?:ex|em|px);?", value):
                attrs.append(f' style="{html.escape(value, quote=True)}"')
        if tag == "svg":
            attrs.append(' xmlns="http://www.w3.org/2000/svg" aria-hidden="true"')
        return f'<{tag}{"".join(attrs)}>{text}</{tag}>'

    if root.tag.rsplit("}", 1)[-1] != "svg":
        raise HtmlReportError("MathJax did not return an SVG root")
    return clean(root)


def _render_math(tokens: list[Token]) -> dict[int, str]:
    # TeX macros can change between equal expressions. Preserve occurrences
    # and document order, just as the existing certification preflight does.
    math_tokens = [token for token in _walk(tokens) if token.type.startswith("math_")]
    if not math_tokens:
        return {}
    node = shutil.which("node")
    if node is None:
        raise HtmlReportError("HTML math rendering requires Node.js; run skill setup")
    try:
        result = subprocess.run(
            [node, str(_ROOT / "math" / "render.js")],
            input=json.dumps([{"expression": token.content.strip(), "display": token.type != "math_inline"} for token in math_tokens]),
            text=True, encoding="utf-8", capture_output=True, timeout=30, check=True,
        )
        output = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise HtmlReportError("Offline MathJax rendering failed; check skill setup") from error
    if not isinstance(output, list) or len(output) != len(math_tokens) or not all(isinstance(v, str) for v in output):
        raise HtmlReportError("MathJax returned an invalid SVG batch")
    return {id(token): _safe_svg(value) for token, value in zip(math_tokens, output, strict=True)}


def _markdown_parser() -> MarkdownIt:
    """One supported Markdown surface for legacy reports and reading guides."""
    md = MarkdownIt("commonmark", {"html": False, "typographer": False}).enable(["table", "strikethrough"])
    md.use(dollarmath_plugin, allow_labels=False, double_inline=True)
    md.inline.ruler.before("escape", "bracket_math", _bracket_math)
    md.block.ruler.before("fence", "bracket_math_block", _bracket_math_block)

    def link_open(renderer, tokens, index, options, env):
        token = tokens[index]
        href = token.attrGet("href") or ""
        if not href.startswith("#") and not _url(href):
            token.attrs.pop("href", None)
        elif not href.startswith("#"):
            token.attrSet("target", "_blank")
            token.attrSet("rel", "noopener noreferrer")
        return renderer.renderToken(tokens, index, options, env)

    def image_link(renderer, tokens, index, options, env):
        token = tokens[index]
        label = html.escape(token.content or "查看图片")
        url = _url(token.attrGet("src"))
        if not url:
            return label
        return f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{label}</a>'

    md.add_render_rule("link_open", link_open)
    md.add_render_rule("image", image_link)
    return md


def _bind_math(md: MarkdownIt, tokens: list[Token]) -> None:
    rendered = _render_math(tokens)

    def math_render(renderer, tokens, index, options, env):
        token = tokens[index]
        display = token.type != "math_inline"
        return (f'<span class="math-{"display" if display else "inline"}" role="math" '
                f'aria-label="{html.escape(token.content.strip(), quote=True)}">{rendered[id(token)]}</span>')

    for kind in ("math_inline", "math_inline_double", "math_block"):
        md.add_render_rule(kind, math_render)


class DeterministicHtmlRenderer:
    def render(self, view: DeliveryView, manuscript: ReportManuscript, rendered_markdown: str) -> str:
        if getattr(manuscript, "reading_guide", None) is not None:
            from .reading_guide_html import render_reading_guide_html

            return render_reading_guide_html(view, manuscript, rendered_markdown)
        citations = DeterministicCitationRenderer()
        if citations.render(view, manuscript) != rendered_markdown:
            raise HtmlReportError("HTML input does not match the current rendered manuscript")
        audit = citations.audit(view, manuscript)
        papers = {paper.ref: paper for paper in view.papers}
        resolved = {entry.citation_id: entry for entry in audit.citations}
        bibliography = [papers[ref] for ref in audit.bibliography_paper_refs]
        numbers = {paper.ref: index for index, paper in enumerate(bibliography, 1)}
        keys = {paper.ref: _paper_key(paper) for paper in bibliography}

        def citation_link(match: re.Match[str]) -> str:
            entry = resolved[match[1]]
            return f'[{entry.citation_number}](#paper-{keys[entry.paper_ref]})'

        def paper_link(match: re.Match[str]) -> str:
            ref = resolved[match[1]].paper_ref
            label = citations._markdown_link_label(match[2])
            return f'[{label}](#paper-{keys[ref]})'

        source = _NAV.sub(paper_link, _CITE.sub(citation_link, manuscript.markdown))
        md = _markdown_parser()
        tokens = md.parse(source)
        _bind_math(md, tokens)

        def render(part: list[Token]) -> str:
            return md.renderer.render(part, md.options, {})

        title = view.contract.mission
        title_html = html.escape(title)
        if len(tokens) >= 3 and tokens[0].type == "heading_open" and tokens[0].tag == "h1":
            title = _plain([tokens[1]])
            title_html = render([tokens[1]])
            tokens = tokens[3:]
        headings = [i for i, token in enumerate(tokens) if token.type == "heading_open" and token.tag == "h2" and token.level == 0]
        intro = tokens[:headings[0]] if headings else []
        sections = []
        if not headings:
            sections.append(("调研正文", [], tokens))
        else:
            for position, start in enumerate(headings):
                stop = headings[position + 1] if position + 1 < len(headings) else len(tokens)
                sections.append((_plain([tokens[start + 1]]), [tokens[start + 1]], tokens[start + 3 : stop]))

        def card(paper: PaperIndexEntry, *, reference: bool = False) -> str:
            key = keys[paper.ref]
            attrs = f' id="paper-{key}"' if reference else ""
            metadata = []
            if paper.publication_date or paper.publication_year:
                metadata.append(str(paper.publication_date or paper.publication_year))
            if paper.authors:
                metadata.append(", ".join(paper.authors))
            if paper.doi:
                metadata.append("DOI " + paper.doi)
            if paper.arxiv_id:
                metadata.append("arXiv " + paper.arxiv_id)
            url = _url(paper.canonical_url)
            link = (f'<a class="paper-link" href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">阅读原文 <span aria-hidden="true">↗</span></a>' if url else "")
            locator_names = {"section": "章节", "page": "页码", "figure": "图", "table": "表", "appendix": "附录", "paragraph": "段落"}
            locators = dict.fromkeys(
                f"{locator_names.get(entry.locator.kind, entry.locator.kind)}: {entry.locator.value}" for entry in audit.citations
                if entry.paper_ref == paper.ref and entry.locator is not None
            )
            evidence = ('<details class="paper-evidence"><summary>引用位置</summary><ul>' +
                        "".join(f"<li>{html.escape(locator)}</li>" for locator in locators) + "</ul></details>") if locators else ""
            return (f'<div class="paper-card" data-paper-key="{key}"{attrs}>'
                    f'<label class="read-control"><input type="checkbox" class="read-toggle" data-paper-key="{key}" aria-label="标记已读：{html.escape(paper.title, quote=True)}"><span>已读</span></label>'
                    f'<span class="paper-number">[{numbers[paper.ref]}]</span><h3>{html.escape(paper.title)}</h3>'
                    f'<p class="paper-meta">{html.escape(" · ".join(metadata))}</p>{link}{evidence}</div>')

        navigation = []
        articles = []
        occurrences: dict[str, int] = {}
        for index, (heading, heading_tokens, body) in enumerate(sections, 1):
            base = _key(heading)
            occurrences[base] = occurrences.get(base, 0) + 1
            section_id = f"section-{base}-{occurrences[base]}"
            used_keys = {token.attrGet("href").removeprefix("#paper-") for token in _walk(heading_tokens + body)
                         if token.type == "link_open" and (token.attrGet("href") or "").startswith("#paper-")}
            used = [paper for paper in bibliography if keys[paper.ref] in used_keys]
            navigation.append(f'<a href="#{section_id}"><span>{index:02d}</span>{html.escape(heading)}</a>')
            cards = '<div class="section-papers">' + "".join(card(paper) for paper in used) + "</div>" if used else ""
            articles.append(
                f'<article class="report-section" id="{section_id}"><details class="section-disclosure" open>'
                f'<summary><span class="section-number">{index:02d}</span><span class="section-title">{render(heading_tokens) if heading_tokens else html.escape(heading)}</span>'
                f'<span class="section-count">{len(used)} 篇引用</span></summary>'
                f'<div class="section-content"><div class="prose">{render(body)}</div>{cards}</div></details></article>'
            )
        navigation.append('<a href="#references"><span>↗</span>参考文献</a>')
        references = "".join(card(paper, reference=True) for paper in bibliography)
        if not references:
            references = '<p class="paper-meta">本报告未列出论文引用。</p>'
        css = (_ROOT / "report_assets" / "report.css").read_text(encoding="utf-8")
        js = (_ROOT / "report_assets" / "report.js").read_text(encoding="utf-8")
        script_hash = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
        # Mission scopes reading progress independently of bibliography order.
        report_key = _key(view.contract.mission)
        title_escaped = html.escape(title)
        intro_html = render(intro)
        return f'''<!doctype html>
<html lang="zh-CN" data-report-key="{report_key}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{script_hash}'; style-src 'unsafe-inline'; img-src data:; font-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>{title_escaped} · 文献调研</title><style>{css}</style></head>
<body><a class="skip-link" href="#main">跳到正文</a>
<button id="sidebar-backdrop" class="sidebar-backdrop" aria-label="关闭目录" hidden></button>
<aside id="sidebar" class="sidebar" aria-label="报告导航">
<a class="brand" href="#overview"><span class="brand-mark" aria-hidden="true">研</span><span class="brand-text">文献调研<small>RESEARCH NOTES</small></span></a>
<button id="sidebar-close" class="icon-button" aria-label="关闭目录">×</button>
<div class="progress-card"><div class="progress-heading">阅读进度 <span id="progress-text">0 / {len(bibliography)}</span></div><progress id="progress-bar" max="{max(len(bibliography), 1)}" value="0" aria-label="论文阅读进度"></progress><p>按需阅读，随时回来。</p></div>
<p class="nav-label">报告目录</p><nav class="sidebar-nav"><a href="#overview"><span>◎</span>概览</a>{"".join(navigation)}</nav>
<div class="sidebar-footer"><button id="reset-progress">重置阅读进度</button><p id="storage-note">已读记录保存在当前浏览器。</p></div></aside>
<main id="main"><header class="topbar"><button id="menu-toggle" class="icon-button" aria-expanded="false" aria-controls="sidebar" aria-label="打开目录">☰</button>
<div class="search-box"><span aria-hidden="true">⌕</span><label class="sr-only" for="search">搜索报告或论文</label><input id="search" type="search" placeholder="搜索报告、论文或关键词…" autocomplete="off"><button id="clear-search" aria-label="清空搜索">×</button><kbd>/</kbd></div>
<button id="print-report" class="toolbar-button">打印 / PDF</button></header>
<div class="page-content"><section class="hero" id="overview"><p class="eyebrow">LITERATURE REVIEW <span>文献调研</span></p><h1>{title_html}</h1>
<div class="hero-summary prose">{intro_html}</div><div class="stats"><div class="stat"><strong>{len(sections):02d}</strong><span>报告章节</span></div><div class="stat"><strong>{len(bibliography):02d}</strong><span>引用论文</span></div><div class="stat"><strong>离线</strong><span>随时阅读</span></div></div></section>
<div class="report-toolbar"><div><label class="unread-filter"><input id="unread-only" type="checkbox"> 只看未读论文</label><span id="search-status" role="status" aria-live="polite"></span></div><div class="toolbar-actions"><button id="expand-all">展开全部</button><button id="collapse-all">收起全部</button></div></div>
<div id="empty-state" hidden><h2>没有找到匹配内容</h2><p>试试更短的关键词，或清空搜索。</p></div>
<div id="report-sections">{"".join(articles)}</div>
<section id="references" class="references-section"><div class="references-heading"><p class="eyebrow">REFERENCES</p><h2>参考文献</h2><p>编号与正文引用对应；同一篇论文共享已读状态。</p></div>{references}</section>
<footer class="source-notice">阅读时可搜索、折叠章节或标记论文。引用链接指向原始来源。</footer></div></main>
<noscript><p class="noscript-note">当前浏览器未启用 JavaScript。正文、引用和章节折叠仍可使用。</p></noscript>
<script>{js}</script></body></html>'''
