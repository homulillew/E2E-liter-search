# Upstream LLM-Wiki Study Notes (§2.5.11)

Reference repository: https://github.com/WeAgentAI/LLM-Wiki
Reference commit SHA: `79a5a2d5fb9e07c7e5d21fe704b4eca0c27452ef` (2026-07-10)
Paper: "Retrieval as Reasoning: Self-Evolving Agent-Native Retrieval via LLM-Wiki" (arXiv:2605.25480)

## 1. Official complete execution flow

```
ingest_batch(article_paths)
  → for each batch of articles:
      build_select_pages_prompt   (LLM picks existing pages to update)
      build_ingest_prompt         (LLM generates/updates Wiki pages)
      write_wiki_files            (parse ---FILE: path--- blocks)
      quick_lint_bench            (deterministic structural checks)
      auto_fix_bench              (deterministic structural repairs)
      record_lint_issues          (→ error_book.record_lint_issues)
      periodic_maintenance        (every 30 articles)
        → llm_fix_structural      (LLM repairs: digests, summaries, sections, broken links)
        → llm_fix_content         (every 60 articles: source grounding, contradictions)
  → finalize_wiki
      3 rounds of: quick_lint → auto_fix → llm_fix_all → merge/alias
      → final lint → print_error_book
```

## 2. Error Book data model (actual fields, from bench_error_book.py)

Entry (YAML dict in `error_book.yaml`):
- `id`: "E01".."E99" (sequential, max+1)
- `category`: string (from `_ISSUE_TEMPLATES` mapping)
- `description`: human-readable
- `constraint`: the protocol-guard text injected into future prompts
- `status`: "open" | "closed"
- `count` / `still_active`: occurrence count (dual schema for legacy compat)
- `samples` / `active_samples`: list of sample dicts
- `discovered_at`, `last_seen`: date strings (YYYY-MM-DD)
- `pass_count`: int (clean cycles)
- `closed_at`: date string (when closed)
- `brief`: bool (short-mode rendering for broken links)
- `needs_llm_fix`: bool (whether LLM repair pass should attempt it)

Sample (dict):
- `name`: string (e.g. "source_page → [[target_link]]" or page title)
- `fixed`: bool
- `context`: optional dict (e.g. batch_articles for broken-link repair)

## 3. Error taxonomy (official `_ISSUE_TEMPLATES`)

Predefined, fixed, finite. NOT open-ended LLM invention. Categories:
1. `broken_link` — wikilinks to non-existent pages
2. `index_error` — _index.md references non-existent pages
3. `duplicate` — same entity under different names
4. `digest_incomplete` — missing required digest sections
5. `type_path_mismatch` — frontmatter type ≠ directory
6. `missing_source_article` — digest missing source_article field
7. `unseen_page_overwrite` — LLM overwrote a page it never selected (blocked by code)
8. `missing_summary` — knowledge page missing blockquote summary
9. `missing_sections` — knowledge page missing Key Facts/Related Pages/Related Sources

→ **Conclusion §2.5.5: taxonomy is PREDEFINED (option B), not model-invented.** Our implementation keeps a finite fixed taxonomy.

## 4. Active constraint call chain (§2.5.3 D, E)

```
error_book.get_active_constraints()
  → load_error_book()
  → filter status != "closed"
  → for each open entry:
      if brief or broken_link: render count + sample names
      elif constraint: render "- [Eid] {constraint}"
  → return "## Known Issues (must avoid)\n\n{lines}\n"
```

Injection point (bench_ingest.py:494-530):
```
build_ingest_prompt(source_title, source_time, source_content, ...)
  system = "You are a knowledge base maintenance expert..."
  if _ENABLE_ERROR_BOOK:
      error_constraints = error_book.get_active_constraints()
  user = f"""## Schema ... ## Source Paragraph ... {error_constraints} ## Task ..."""
```

→ **Confirmed: active constraints literally enter the next ingestion prompt.** The loop is real.

## 5. Repair: deterministic vs semantic (§2.5.3 F, G)

Deterministic (pure Python, `auto_fix_bench`):
- broken wikilinks → drop links to non-existent pages
- index inconsistency → remove stale entries
- type/path mismatch → move files
- rebuild indexes
- digest placeholder checks
- missing blockquote summary → convert list-item to blockquote
- strip non-digest links from Related Sources
- frontmatter shape fixes
- completeness: fill missing type/tags
- drop invalid/empty files
- Related Pages format fixes

LLM semantic repair (`llm_fix_*`):
- `llm_fix_incomplete_digests` — complete missing digest sections
- `llm_fix_missing_summary` — generate one-sentence summary
- `llm_fix_missing_sections` — generate Key Facts/Related Pages/Related Sources
- `llm_fix_broken_links` — create missing pages (not just drop links)
- `llm_fix_empty_related_pages` — populate Related Pages
- `llm_verify_source_grounding` — remove unsupported Key Facts (semantic!)
- `llm_detect_contradictions` — detect/repair cross-page contradictions (semantic!)

→ **Two distinct layers confirmed.** Deterministic = mechanical; LLM = semantic (source grounding + contradiction).

## 6. Lifecycle (§2.5.3 H)

`record_lint_issues(issues)`:
- For each issue category:
  - If entry exists → update `last_seen`, update samples/count
    - If status == "closed" → reopen: status="open", pass_count=0, print "reappeared, reopened"
  - If new → create entry: status="open", count=1, pass_count=0, discovered_at=today
- For pre-existing OPEN entries NOT seen this round:
  - If `needs_llm_fix` → skip (not closed via pass_count; closed only after LLM repair)
  - Else → pass_count += 1; if pass_count >= 2 → status="closed", closed_at=today
- `_cleanup_old_closed`: hard-delete entries closed >30 days

→ **Entry OPEN/CLOSED ≠ Sample fixed/unfixed.** Sample fixed is per-sample; entry status is per-category lifecycle. `needs_llm_fix` entries are closed differently (only via LLM repair marking samples fixed, not via pass_count).

## 7. Audit ledger (§2.5.3 I)

`lint_ledger.jsonl` (append-only, `append_ledger`):
- Fields: ts, issue_type, file, auto_fixed, fix_method, note, count
- Write: `open(path, "a")` + `json.dumps` + "\n" (NOT atomic — best-effort, swallows exceptions)
- Purpose: audit log of every fix attempt. NOT semantic authority. NOT the Error Book state.

→ **Ledger is pure audit.** Error Book state drives constraints; ledger records what happened.

## 8. Non-parametric self-evolution (§2.5.4)

Confirmed: NO gradient update, NO fine-tuning, NO RL, NO LoRA, NO model-weight update. The "self-evolution" is:
- persistent external memory (error_book.yaml)
- failure-driven constraint activation (open entries → active constraints)
- future prompt-policy adaptation (constraints injected into next prompt)
- current artifact repair (deterministic + LLM fixes)

= **non-parametric self-evolution.**

## 9. Architecture mapping (§2.5.7): Official vs E2E-liter-search

| Official LLM-Wiki | E2E-liter-search | Status |
|---|---|---|
| source documents (raw articles) | Completion-accepted Research State | ADAPT |
| incremental ingestion (batch) | full accepted-state rebuild | ADAPT (keep full rebuild) |
| existing pages (content exposure) | existing layout hint (slug/title/scope only) | ADAPT (prose NOT exposed) |
| Error Book (error_book.yaml) | Wiki Error Book (error_book.json) | BORROW concept |
| quick_lint_bench (structural) | LocalWikiPublisher.validate_areas_against + _validate_staging | ADAPT (map to typed categories) |
| auto_fix_bench (deterministic repair) | Builder regenerates draft; runtime re-validates | ADAPT (host does repair, not Python) |
| llm_verify_source_grounding | provenance-bounded semantic validation | ADAPT (page-local, not open judge) |
| llm_detect_contradictions | cross-page semantic validation | ADAPT (provenance-bounded) |
| get_active_constraints → prompt injection | active constraints → WikiBuildContext | ADAPT (separate from WikiProjection) |
| lint_ledger.jsonl | repair_ledger.jsonl | BORROW concept |
| openai/anthropic SDK (llm_client.py) | host agent / Claude (NO external SDK) | INTENTIONALLY NOT PORTED |
| incremental page update/patch | full rebuild | INTENTIONALLY NOT PORTED |
| benchmark datasets (HotpotQA etc.) | Research Runs | INTENTIONALLY NOT PORTED |

## 10. What to borrow / adapt / not port

**BORROW (concept):**
- Error Book persistence + lifecycle (open/close/reopen, pass_count, samples)
- Active constraint generation from OPEN entries
- Repair ledger (append-only audit)
- Two-layer repair (deterministic structural + semantic)
- Finite predefined taxonomy

**ADAPT (to our architecture):**
- Structural validation → reuse LocalWikiPublisher, map failures to typed categories
- Semantic validation → provenance-bounded (contributing_refs → accepted objects), NOT open-world judge
- Constraint injection → WikiBuildContext (separate from WikiProjection), NOT inside projection
- Repair → host agent regenerates draft (Python never writes semantic prose), runtime re-validates
- Persistence → atomic write (persistence.py pattern), NOT yaml.dump
- Corrupt file → fail closed (NOT silent empty)

**INTENTIONALLY NOT PORTED:**
- External LLM SDK (openai/anthropic/langchain/litellm)
- Incremental page patch engine
- Benchmark-specific logic (HotpotQA/MuSiQue/2WikiMultiHopQA, page_types.yaml, digests)
- YAML error book (use JSON for consistency with repo)
- 30-day hard-delete cleanup (keep CLOSED history for audit; don't auto-delete)
- `needs_llm_fix` dual-close-path (simplify: all categories close via pass_count threshold)
- Frontmatter/directory schema (our Wiki has no frontmatter)
