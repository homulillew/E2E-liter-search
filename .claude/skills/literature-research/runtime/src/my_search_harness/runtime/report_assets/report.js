(() => {
  "use strict";

  const root = document.documentElement;
  root.classList.add("js");
  const byId = (id) => document.getElementById(id);
  const all = (selector, within = document) => Array.from(within.querySelectorAll(selector));
  const guideMode = Boolean(byId("pathsBox"));
  const sections = all(guideMode ? "#pathsBox .guide-path" : "#report-sections .report-section");
  const guideSections = all(".guide-section");
  const disclosures = all("details.section-disclosure");
  const cards = all(".paper-card[data-paper-key]");
  const toggles = all(".paper-card .read-toggle");
  toggles.forEach((toggle) => {
    if (!toggle.dataset.paperKey) toggle.dataset.paperKey = toggle.closest(".paper-card").dataset.paperKey;
  });
  const keys = new Set(cards.map((card) => card.dataset.paperKey));
  const search = byId("search");
  const unreadOnly = byId("unread-only");
  const clearSearch = byId("clear-search");
  const references = byId("references");
  const status = byId("search-status");
  const storageKey = "research-report:" + (root.dataset.reportKey || "local") + ":reading-v1";
  const preferredOpen = new Map();
  let readKeys = new Set();
  let filtering = false;
  let printState = null;
  let storageAvailable = true;

  const normalized = (text) => text.normalize("NFKC").toLocaleLowerCase().replace(/\s+/g, " ").trim();
  const textCache = new WeakMap();
  const searchableText = (element) => {
    if (!textCache.has(element)) textCache.set(element, normalized(element.textContent || ""));
    return textCache.get(element);
  };
  const sectionText = new Map(sections.map((section) => {
    const clone = section.cloneNode(true);
    all(".section-papers, .paper-card", clone).forEach((element) => element.remove());
    return [section, normalized(clone.textContent || "")];
  }));

  function loadState() {
    try {
      const raw = localStorage.getItem(storageKey);
      const state = raw ? JSON.parse(raw) : {};
      if (!state || typeof state !== "object" || Array.isArray(state)) return;
      readKeys = new Set(Array.isArray(state.read) ? state.read.filter((key) => typeof key === "string") : []);
      const closed = new Set(Array.isArray(state.closed) ? state.closed.filter((id) => typeof id === "string") : []);
      disclosures.forEach((detail) => {
        const sectionId = detail.closest(".report-section")?.id || detail.id;
        preferredOpen.set(detail, !closed.has(sectionId));
      });
    } catch (_) {
      storageAvailable = false;
    }
  }

  function saveState() {
    if (!storageAvailable) return;
    try {
      localStorage.setItem(storageKey, JSON.stringify({
        read: Array.from(readKeys).sort(),
        closed: disclosures.filter((detail) => !preferredOpen.get(detail))
          .map((detail) => detail.closest(".report-section")?.id || detail.id).filter(Boolean).sort(),
      }));
    } catch (_) {
      storageAvailable = false;
      const note = byId("storage-note");
      if (note) note.textContent = "浏览器未开放本地存储，关闭页面后阅读进度将清除。";
    }
  }

  loadState();
  disclosures.forEach((detail) => {
    if (!preferredOpen.has(detail)) preferredOpen.set(detail, detail.open);
    detail.open = preferredOpen.get(detail);
    detail.addEventListener("toggle", () => {
      if (filtering || printState) return;
      preferredOpen.set(detail, detail.open);
      saveState();
    });
  });
  if (!storageAvailable && byId("storage-note")) {
    byId("storage-note").textContent = "浏览器未开放本地存储，关闭页面后阅读进度将清除。";
  }

  function updateProgress() {
    let count = 0;
    keys.forEach((key) => { if (readKeys.has(key)) count += 1; });
    toggles.forEach((toggle) => {
      toggle.checked = readKeys.has(toggle.dataset.paperKey);
      const title = toggle.closest(".paper-card")?.querySelector("h3")?.textContent?.trim() || (guideMode ? "这篇文献" : "这篇论文");
      toggle.setAttribute("aria-label", (toggle.checked ? "标记为未读：" : "标记为已读：") + title);
    });
    cards.forEach((card) => card.classList.toggle("is-read", readKeys.has(card.dataset.paperKey)));
    if (byId("progress-text")) byId("progress-text").textContent = count + " / " + keys.size + " 篇";
    if (byId("progress-bar")) {
      byId("progress-bar").max = Math.max(1, keys.size);
      byId("progress-bar").value = count;
      byId("progress-bar").setAttribute("aria-label", "已读 " + count + " 篇，共 " + keys.size + (guideMode ? " 篇文献" : " 篇论文"));
    }
    if (byId("reset-progress")) byId("reset-progress").disabled = count === 0;
  }

  function filterGuide(matches, query, unread, visibleKeys) {
    const pathSection = byId("paths");
    let visiblePaths = 0;
    sections.forEach((section) => {
      const introduction = sectionText.get(section) || "";
      const pathMatches = matches(introduction);
      let visibleCards = 0;
      all(".paper-card[data-paper-key]", section).forEach((card) => {
        const relevant = pathMatches || matches(introduction + " " + searchableText(card));
        card.hidden = !relevant || (unread && readKeys.has(card.dataset.paperKey));
        if (!card.hidden) {
          visibleCards += 1;
          visibleKeys.add(card.dataset.paperKey);
        }
      });
      section.hidden = visibleCards === 0 && (unread || !pathMatches);
      if (!section.hidden) {
        visiblePaths += 1;
        if (filtering) section.querySelector("details.section-disclosure").open = true;
      }
    });
    if (pathSection) pathSection.hidden = visiblePaths === 0;

    ["basics", "review"].forEach((id) => {
      const group = byId(id);
      if (!group) return;
      const heading = all(".sec-head, .sec-sub", group).map(searchableText).join(" ");
      const groupCards = all(".paper-card[data-paper-key]", group);
      let count = 0;
      groupCards.forEach((card) => {
        card.hidden = !matches(heading + " " + searchableText(card)) || (unread && readKeys.has(card.dataset.paperKey));
        if (!card.hidden) {
          count += 1;
          visibleKeys.add(card.dataset.paperKey);
        }
      });
      const empty = group.querySelector(".empty-group");
      const emptyMatches = Boolean(empty && (!query || matches(heading + " " + searchableText(empty))));
      group.hidden = count === 0 && !emptyMatches;
      if (empty) empty.hidden = groupCards.length > 0 || !emptyMatches;
    });

    [
      ["evolution", ".timeline-item, .change-item"],
      ["order", ".reading-step"],
      ["lookup", ".lookup-group"],
    ].forEach(([id, selector]) => {
      const group = byId(id);
      if (!group) return;
      const heading = all(".sec-head, .sec-sub", group).map(searchableText).join(" ");
      const items = all(selector, group);
      let count = 0;
      items.forEach((item) => {
        item.hidden = !matches(heading + " " + searchableText(item));
        if (!item.hidden) count += 1;
      });
      all(".timeline, .changes, .reading-steps", group).forEach((container) => {
        container.hidden = all(selector, container).every((item) => item.hidden);
      });
      const empty = group.querySelector(".empty-group");
      const emptyMatches = Boolean(empty && (!query || matches(heading + " " + searchableText(empty))));
      group.hidden = count === 0 && !emptyMatches;
      if (empty) empty.hidden = items.length > 0 || !emptyMatches;
    });
    return {
      visiblePaths,
      visibleGroups: guideSections.filter((section) => !section.hidden).length,
    };
  }

  function filterContent() {
    const query = normalized(search?.value || "");
    const terms = query.split(" ").filter(Boolean);
    const unread = Boolean(unreadOnly?.checked);
    const active = Boolean(query || unread);
    const matches = (text) => terms.every((term) => text.includes(term));
    const overview = document.querySelector('.hero');
    const overviewMatches = Boolean(query && overview && matches(searchableText(overview)));
    const previousFiltering = filtering;
    filtering = active;
    const visibleKeys = new Set();
    let visibleSections = 0;

    const guideResult = guideMode ? filterGuide(matches, query, unread, visibleKeys) : null;
    if (!guideMode) sections.forEach((section) => {
      const sectionCards = all(".paper-card[data-paper-key]", section);
      const proseMatches = matches(sectionText.get(section) || "");
      const sectionMatches = matches(searchableText(section));
      let visibleCards = 0;
      sectionCards.forEach((card) => {
        card.hidden = !(proseMatches || matches(searchableText(card))) || (unread && readKeys.has(card.dataset.paperKey));
        if (!card.hidden) {
          visibleCards += 1;
          visibleKeys.add(card.dataset.paperKey);
        }
      });
      section.hidden = !sectionMatches || (unread && sectionCards.length > 0 && visibleCards === 0);
      if (!section.hidden) visibleSections += 1;
      const detail = section.querySelector("details.section-disclosure");
      if (detail && active && !section.hidden) detail.open = true;
    });

    if (!guideMode && references) {
      let count = 0;
      all(".paper-card[data-paper-key]", references).forEach((card) => {
        card.hidden = !matches(searchableText(card)) || (unread && readKeys.has(card.dataset.paperKey));
        if (!card.hidden) {
          count += 1;
          visibleKeys.add(card.dataset.paperKey);
        }
      });
      references.hidden = active && count === 0;
    }
    if (!active && previousFiltering) {
      disclosures.forEach((detail) => { detail.open = preferredOpen.get(detail) !== false; });
    }
    if (clearSearch) clearSearch.hidden = !query;
    if (byId("empty-state")) byId("empty-state").hidden = !active || overviewMatches || (guideResult?.visibleGroups || visibleSections) > 0 || visibleKeys.size > 0;
    if (status) {
      if (guideMode) {
        status.textContent = query
          ? (overviewMatches ? "概览匹配 · " : "") + "匹配 " + guideResult.visibleGroups + " 个栏目 · " + visibleKeys.size + " 篇文献"
          : sections.length + " 条路径 · " + (unread ? visibleKeys.size + " 篇未读文献" : keys.size + " 篇文献");
        if (unread) status.textContent += "；未读筛选仅作用于文献卡片";
      } else {
        status.textContent = active
          ? (overviewMatches ? "概览匹配 · " : "") + "显示 " + visibleSections + " 个章节 · " + visibleKeys.size + " 篇论文"
          : sections.length + " 个章节 · " + keys.size + " 篇论文";
      }
    }
    all(".sidebar-nav a[href^='#']").forEach((link) => {
      const target = byId(safeFragment(link.getAttribute("href")));
      link.classList.toggle("is-filtered", Boolean(target?.hidden));
    });
    updateActiveNavigation();
  }

  toggles.forEach((toggle) => toggle.addEventListener("change", () => {
    if (toggle.checked) readKeys.add(toggle.dataset.paperKey);
    else readKeys.delete(toggle.dataset.paperKey);
    saveState();
    updateProgress();
    filterContent();
    if (toggle.closest(".paper-card")?.hidden) {
      const next = toggles.find((candidate) => !candidate.closest("[hidden]") && candidate.getClientRects().length > 0);
      (next || unreadOnly)?.focus();
    }
  }));
  search?.addEventListener("input", filterContent);
  unreadOnly?.addEventListener("change", filterContent);
  clearSearch?.addEventListener("click", () => {
    if (search) search.value = "";
    filterContent();
    search?.focus();
  });
  byId("reset-progress")?.addEventListener("click", () => {
    keys.forEach((key) => readKeys.delete(key));
    saveState();
    updateProgress();
    filterContent();
  });

  function setAllSections(open) {
    disclosures.forEach((detail) => {
      if (!filtering) preferredOpen.set(detail, open);
      detail.open = open;
    });
    if (!filtering) saveState();
  }
  byId("expand-all")?.addEventListener("click", () => setAllSections(true));
  byId("collapse-all")?.addEventListener("click", () => setAllSections(false));

  const sidebar = byId("sidebar");
  const menuToggle = byId("menu-toggle");
  const backdrop = byId("sidebar-backdrop");
  const mobile = window.matchMedia("(max-width: 900px)");
  let menuOpen = false;
  let previousFocus = null;

  function setMenu(open, restoreFocus = true) {
    const wasOpen = menuOpen;
    menuOpen = Boolean(open && mobile.matches);
    if (menuOpen) previousFocus = document.activeElement;
    sidebar?.classList.toggle("is-open", menuOpen);
    document.body.classList.toggle("nav-open", menuOpen);
    menuToggle?.setAttribute("aria-expanded", String(menuOpen));
    if (backdrop) backdrop.hidden = !menuOpen;
    if (sidebar) {
      sidebar.inert = mobile.matches && !menuOpen;
      if (mobile.matches && !menuOpen) sidebar.setAttribute("aria-hidden", "true");
      else sidebar.removeAttribute("aria-hidden");
    }
    if (menuOpen) (byId("sidebar-close") || sidebar?.querySelector("a, button"))?.focus();
    else if (restoreFocus && wasOpen && mobile.matches) {
      (previousFocus instanceof HTMLElement ? previousFocus : menuToggle)?.focus();
    }
  }
  menuToggle?.addEventListener("click", () => setMenu(!menuOpen));
  byId("sidebar-close")?.addEventListener("click", () => setMenu(false));
  backdrop?.addEventListener("click", () => setMenu(false));
  mobile.addEventListener("change", () => setMenu(false, false));
  setMenu(false, false);

  function safeFragment(href) {
    try { return decodeURIComponent((href || "").slice(1)); }
    catch (_) { return (href || "").slice(1); }
  }

  function revealTarget(target) {
    if (filtering || target.hidden || target.closest("[hidden]")) {
      if (search) search.value = "";
      if (unreadOnly) unreadOnly.checked = false;
      filterContent();
    }
    const details = [];
    let ancestor = target.closest("details");
    while (ancestor) {
      details.push(ancestor);
      ancestor = ancestor.parentElement?.closest("details");
    }
    const child = target.querySelector("details.section-disclosure");
    if (child) details.push(child);
    details.forEach((detail) => {
      detail.open = true;
      if (detail.classList.contains("section-disclosure")) preferredOpen.set(detail, true);
    });
    saveState();
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href^='#']");
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const target = byId(safeFragment(link.getAttribute("href")));
    if (!target) return;
    revealTarget(target);
    if (sidebar?.contains(link)) setMenu(false);
  });

  all(".copy-links[data-copy-target]").forEach((button) => button.addEventListener("click", async () => {
    const target = byId(button.dataset.copyTarget);
    if (!target) return;
    let copied = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(target.textContent || "");
        copied = true;
      }
    } catch (_) { /* Local files can use the synchronous fallback below. */ }
    if (!copied) {
      const input = document.createElement("textarea");
      input.value = target.textContent || "";
      input.readOnly = true;
      input.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
      document.body.appendChild(input);
      input.select();
      try { copied = document.execCommand("copy"); } catch (_) { /* Keep the links selectable. */ }
      input.remove();
      button.focus({ preventScroll: true });
    }
    if (!copied) {
      const range = document.createRange();
      range.selectNodeContents(target);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
    const copyStatus = byId("copy-status");
    if (copyStatus) {
      const groupTitle = button.closest(".lookup-group")?.querySelector("h3")?.textContent?.trim() || "本组";
      copyStatus.textContent = copied ? groupTitle + "的链接已复制。" : "链接已选中，可使用系统复制快捷键。";
    }
  }));

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (menuOpen) { event.preventDefault(); setMenu(false); }
      else if (document.activeElement === search && search.value) {
        search.value = "";
        filterContent();
        event.preventDefault();
      }
      return;
    }
    if (event.key === "Tab" && menuOpen && sidebar) {
      const focusable = all("a[href], button, input, select, textarea, [tabindex]:not([tabindex='-1'])", sidebar)
        .filter((element) => !element.disabled && !element.closest("[hidden]") && element.getClientRects().length > 0);
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !sidebar.contains(document.activeElement))) {
        event.preventDefault(); last?.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !sidebar.contains(document.activeElement))) {
        event.preventDefault(); first?.focus();
      }
      return;
    }
    const active = document.activeElement;
    const typing = active instanceof HTMLElement && (active.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName));
    if (event.key === "/" && !typing && !menuOpen && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault(); search?.focus();
    }
  });

  const navLinks = all(".sidebar-nav a[href^='#']");
  const navTargets = navLinks.map((link) => ({ link, target: byId(safeFragment(link.getAttribute("href"))) })).filter((entry) => entry.target);
  function updateActiveNavigation() {
    if (!navTargets) return;
    const candidates = navTargets.filter(({ target }) => !target.hidden);
    const offset = (document.querySelector(".topbar")?.getBoundingClientRect().height || 72) + 34;
    let current = candidates[0];
    candidates.forEach((entry) => { if (entry.target.getBoundingClientRect().top <= offset) current = entry; });
    navTargets.forEach((entry) => {
      const active = entry === current;
      entry.link.classList.toggle("active", active);
      if (active) entry.link.setAttribute("aria-current", "location");
      else entry.link.removeAttribute("aria-current");
    });
  }
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(updateActiveNavigation, { rootMargin: "-80px 0px -65% 0px", threshold: [0, 1] });
    navTargets.forEach(({ target }) => observer.observe(target));
  }
  let scrollPending = false;
  window.addEventListener("scroll", () => {
    if (scrollPending) return;
    scrollPending = true;
    requestAnimationFrame(() => { scrollPending = false; updateActiveNavigation(); });
  }, { passive: true });
  window.addEventListener("resize", updateActiveNavigation, { passive: true });
  window.addEventListener("hashchange", () => {
    const target = byId(safeFragment(location.hash));
    if (target) {
      revealTarget(target);
      requestAnimationFrame(() => target.scrollIntoView());
    }
  });

  window.addEventListener("storage", (event) => {
    if (event.key !== storageKey) return;
    loadState();
    if (!filtering) disclosures.forEach((detail) => { detail.open = preferredOpen.get(detail) !== false; });
    updateProgress();
    filterContent();
  });
  window.addEventListener("beforeprint", () => {
    if (printState) return;
    printState = new Map(all("details").map((detail) => [detail, detail.open]));
    printState.forEach((_, detail) => { detail.open = true; });
  });
  window.addEventListener("afterprint", () => {
    if (!printState) return;
    printState.forEach((open, detail) => { detail.open = open; });
    printState = null;
  });
  byId("print-report")?.addEventListener("click", () => window.print());

  updateProgress();
  filterContent();
  const initialTarget = byId(safeFragment(location.hash));
  if (initialTarget) {
    revealTarget(initialTarget);
    requestAnimationFrame(() => initialTarget.scrollIntoView());
  }
})();
