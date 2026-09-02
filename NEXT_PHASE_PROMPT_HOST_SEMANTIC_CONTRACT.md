# 下一阶段执行提示词：Host Semantic Contract Fix

> 目标分支：`codex`
>
> 本阶段基线实现已经完成 MCP Runtime、Reading Work recovery、9 个 Agent、Host Doctor 与 bad-case regression。
> 本提示词的目标不是继续扩展 Research Domain，而是修复 Claude Code Host 层与 Runtime 层之间剩余的契约错位。
>
> 编写本提示词时观察到的 `codex` HEAD：`fda07f4c6247abc0ba05c9a90cb9612d23b6f966`。
> 执行前必须重新检查当前 HEAD；如果已有更新，不要 reset、force checkout 或覆盖新工作，先阅读新增 diff，再在保持本文目标不变的前提下适配。

---

# 1. 任务目标

完成一次**小范围、强约束的 Host Semantic Contract 收口**，使下面五层真正一致：

```text
Agent Prompt
    ↓
Claude Code Agent Tool Allowlist
    ↓
Claude Code MCP Host Tool Name
    ↓
MCP Adapter Tool
    ↓
Python Runtime Capability
```

同时保证：

```text
Canonical Role Semantics
    ↓
实际注入给该 Agent 的运行时指令
```

本阶段完成后，不要求做完整论文调研 E2E，不要求跑真实 DeepXiv 搜索，不要求启动完整 Research → Completion → Delivery → Wiki 流程。

本阶段只要求：

1. 修正 `.mcp.json` Host 配置；
2. 修正 9 个 Agent 的真实 Claude Code tool binding；
3. 修正 Agent prompt 与 Runtime/Guide 的语义 drift；
4. 修正 Main / Specialist authority overlap；
5. 升级 Host Contract Tests 与 Doctor，使它们验证真正的 Host 命名层，而不是只验证 MCP server 裸 tool name；
6. 做 deterministic offline tests + 本地配置级 smoke checks；
7. 不做完整 E2E。

---

# 2. 执行环境硬约束

本任务必须按**本地离线实现任务**执行。

## 禁止

不要：

- 请求 `code.claude.com`；
- 请求 Anthropic / Claude Code 在线文档；
- 请求 GitHub Docs；
- 使用 WebSearch / WebFetch；
- 使用 curl / wget / PowerShell Invoke-WebRequest / Python HTTP 来查文档；
- 因配置语法不确定而反复尝试远程 URL；
- 修改 MCP workspace trust / approval 来绕过用户确认；
- 提交 token、credential、用户绝对路径；
- 跑真实 DeepXiv 网络检索作为测试；
- 跑完整 LLM 多 Agent research E2E；
- 为了“验证”而启动一个真实长时间论文调研任务。

## 本提示词已经给出的 Claude Code Host 事实，直接当作本阶段已确认约束

不要再次联网确认以下事实：

### Host Fact A — project `.mcp.json` 中的 `CLAUDE_PROJECT_DIR`

对于 project-scoped `.mcp.json`，`CLAUDE_PROJECT_DIR` 是 Claude Code 启动 stdio MCP server 时注入给**server process** 的环境变量；如果在 `.mcp.json` 的 `command` / `args` / 普通 `${VAR}` 展开阶段引用它，需要提供默认值：

```text
${CLAUDE_PROJECT_DIR:-.}
```

不要继续写：

```text
${CLAUDE_PROJECT_DIR}
```

作为 project `.mcp.json` 的启动路径展开假设。

### Host Fact B — Claude Code 中 MCP tool 的 Host 名称

MCP server 内部 tool name：

```text
research_view
reader_read_source
completion_submit
```

在 Claude Code Agent `tools:` allowlist 中不是这些裸名称。

Host-visible MCP 工具名使用：

```text
mcp__<server>__<tool>
```

本项目 server 名是：

```text
literature_research
```

因此 Agent 里必须使用，例如：

```text
mcp__literature_research__research_view
mcp__literature_research__reader_read_source
mcp__literature_research__completion_submit
```

可以使用 server-level pattern `mcp__literature_research` / `mcp__literature_research__*`，但本项目为了 least authority，**specialist 和 Main 均优先使用 exact tool allowlist，不要用全 server wildcard**。

### Host Fact C — `Agent(type)` 限制

`Agent(deep-reader, ...)` 的 type allowlist 只有当该 Agent 配置作为主线程通过：

```text
claude --agent main-researcher
```

运行时才是明确的主线程 subagent-type restriction。

因此本项目 production entrypoint 应明确是：

```text
claude --agent main-researcher
```

`/literature-research` 可保留为兼容 / 开发入口，但不得再描述成与 `--agent main-researcher` 等价的最小权限生产边界。

### Host Fact D — Agent `skills:`

Claude Code Agent frontmatter 的 `skills:` 会在 Agent 启动时把对应 Skill 的完整内容预加载进上下文。

本阶段：

- `main-researcher` 应 preload `literature-research` Skill；
- specialist **不要** preload 整个 `literature-research` Skill，因为这会扩大信息暴露并破坏 Fresh Reader / role isolation；
- specialist 也不要为了读取 guide 而获得 generic `Read`；
- specialist 的 agent body 本身应成为该 canonical guide 的**最小运行时语义投影**，只包含本角色必须执行的约束；reference guide 继续作为 maintainer 的 canonical semantic document。

本阶段不新建一套 role-specific Skills，避免把任务扩大成第二次 packaging 重构。

---

# 3. 开工前必须检查

先运行并阅读：

```text
git status
git log --oneline -12
git diff mcp...HEAD --stat
```

重点阅读：

```text
.mcp.json

.claude/agents/main-researcher.md
.claude/agents/deep-reader.md
.claude/agents/completion-checker.md
.claude/agents/report-constructor.md
.claude/agents/report-author.md
.claude/agents/report-reader-blind.md
.claude/agents/report-reader-brief-check.md
.claude/agents/integrity-reviewer.md
.claude/agents/wiki-builder.md

.claude/skills/literature-research/SKILL.md
.claude/skills/literature-research/README.md
.claude/skills/literature-research/references/RESEARCH_PROTOCOL.md
.claude/skills/literature-research/references/RUNTIME_API.md
.claude/skills/literature-research/references/COMPLETION_GUIDE.md
.claude/skills/literature-research/references/REPORT_CONSTRUCTION_GUIDE.md
.claude/skills/literature-research/references/REPORT_WRITING_GUIDE.md
.claude/skills/literature-research/references/REPORT_REVIEW_GUIDE.md
.claude/skills/literature-research/references/RESEARCH_INTEGRITY_GUIDE.md
.claude/skills/literature-research/references/WIKI_BUILD_GUIDE.md

.claude/skills/literature-research/runtime/src/my_search_harness/runtime/mcp_adapter.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/capabilities.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/delivery_capabilities.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/reporting.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/reading_work.py

.claude/skills/literature-research/scripts/mcp_server.py
.claude/skills/literature-research/scripts/doctor.py

tests/test_host_contract.py
tests/test_bad_case_regressions.py
tests/test_concurrent_semantic_writes.py
```

`NEXT_PHASE_PROMPT_MCP_HOST_INTEGRATION.md` 是上一阶段历史执行提示，不要重新执行其中已完成工作；以当前代码为准。

---

# 4. 冻结边界：本阶段不要改什么

除非发现能用现有或新增 deterministic test 证明的真实 bug，否则不要重构：

```text
domain/model.py
domain/validation.py
runtime/commands.py
runtime/persistence.py
runtime/operational_usage.py
runtime/reading_work.py 的核心 storage 语义
runtime/certified_delivery.py 的 delivery state machine / digest authority
```

尤其不要：

1. 新增 Research lifecycle state；
2. 把 Research outer loop Python FSM 化；
3. 新增 persisted AgentState / ReadingQueue / Batch Domain；
4. 让 Deep Reader 直接写 Research State；
5. 让 Completion Checker 拥有 search / retain / research mutation；
6. 让 Delivery specialist 创建新的 Research semantics；
7. 改变 `state_revision` 只有 semantic mutation 才推进的原则；
8. 删除 CLI；
9. 把 MCP 与 CLI 做成两套业务逻辑；
10. 为本阶段引入 Plugin packaging；
11. 做 model/cost 优化；
12. 做完整 E2E。

---

# 5. P0：修复 `.mcp.json`

当前配置直接使用：

```text
${CLAUDE_PROJECT_DIR}
```

请改为可在 project `.mcp.json` 解析阶段安全工作的形式：

```text
${CLAUDE_PROJECT_DIR:-.}
```

## 推荐最终形态

保留一个 project-scoped local stdio server：

```text
literature_research
```

不得包含 DeepXiv token 或用户绝对路径。

### 同时解决 cross-platform bootstrap

当前 `.mcp.json` 直接：

```text
command: python
```

但本项目安装文档本身支持 Windows 用户只存在 `py` 的情况，所以不能假设所有已支持环境都存在 `python` 命令别名。

本阶段优先增加一个**极薄、无业务逻辑的 cross-platform launcher**。

推荐方案：

```text
scripts/mcp_launcher.js
```

原因：Node 已经是当前 math-renderability 安装依赖，Doctor 本身把 Node/MathJax 视为完整 ready installation 的组成部分。

launcher 只允许做：

```text
resolve project/skill path
→ prefer skill .venv Python:
   Windows: .venv/Scripts/python.exe
   POSIX:   .venv/bin/python
→ fallback only when venv missing:
   Windows: py -3, then python
   POSIX:   python3, then python
→ spawn scripts/mcp_server.py with inherited stdio/env
→ forward exit code/signals as reasonably supported
```

launcher 禁止包含：

- MCP tool schema；
- Research logic；
- credentials；
- workspace mutation；
- state logic。

然后 `.mcp.json` 使用：

```text
command: node
args:
  ${CLAUDE_PROJECT_DIR:-.}/.../scripts/mcp_launcher.js
```

如果你在当前仓库中发现已有等价且更简单的跨平台 bootstrap，可以复用；但必须用 deterministic test 证明 Windows/POSIX venv path resolution，不要只依赖本机 PATH 偶然有 `python`。

`mcp_server.py` 可继续保留自身 venv re-exec 作为 defense-in-depth，但不要形成循环启动。

---

# 6. P0：所有 Agent MCP tool allowlist 改成 Host fully-qualified names

不要修改 MCP adapter 内部的裸 tool names。

MCP server 继续注册：

```text
research_view
reader_read_source
...
```

只修改 Claude Code Host Agent frontmatter。

定义唯一 Host qualification 规则：

```text
host_tool(name) = "mcp__literature_research__" + name
```

## 6.1 Main Researcher

当前 Main 的所有 MCP tools 都要 fully qualify。

Main 允许的 Runtime capability 仍是：

```text
research_create_run
research_view
research_inspect
research_audit_history
orchestrator_run_status
research_search_papers
research_retain_papers
research_inspect_source
research_read_source
research_create_reading_assignment
research_get_reading_result
research_list_reading_work
research_apply_mutation
research_reconcile_paper_identity
research_request_completion

delivery_orchestrator_status
delivery_orchestrator_reopen_research
delivery_orchestrator_render_certified
delivery_orchestrator_publish_certified
delivery_orchestrator_validate
delivery_orchestrator_close
```

对应 Agent frontmatter 必须使用：

```text
mcp__literature_research__research_create_run
...
```

Main 保留：

```text
Read
Agent(deep-reader, completion-checker, report-constructor, report-author,
      report-reader-blind, report-reader-brief-check, integrity-reviewer, wiki-builder)
```

Main 不允许：

```text
Bash
Write
Edit
WebSearch
WebFetch
specialist submit tools
```

### Main 增加 Skill preload

增加：

```yaml
skills:
  - literature-research
```

Production Main 应靠 preload 的 Skill 获得完整 orchestration policy，不再依赖“Main 先自己猜到应该 Read 哪个文档”。

Main 可以保留 `Read` 供必要的 reference drilldown；Main 是全局 semantic authority，不是 Fresh Reader。

## 6.2 Specialist exact allowlists

所有 specialist 的 MCP tools 都改 fully-qualified，并保持 exact allowlist。

### deep-reader

```text
mcp__literature_research__reader_get_assignment
mcp__literature_research__reader_inspect_source
mcp__literature_research__reader_read_source
mcp__literature_research__reader_submit_result
```

### completion-checker

```text
mcp__literature_research__completion_view
mcp__literature_research__completion_inspect
mcp__literature_research__completion_read_source
mcp__literature_research__completion_submit
```

### report-constructor

```text
mcp__literature_research__constructor_get_input
mcp__literature_research__constructor_inspect
mcp__literature_research__constructor_read_source
mcp__literature_research__constructor_submit_brief
mcp__literature_research__constructor_request_research_reopen
```

### report-author

```text
mcp__literature_research__authoring_get_input
mcp__literature_research__authoring_inspect
mcp__literature_research__authoring_read_source
mcp__literature_research__authoring_submit_manuscript
mcp__literature_research__authoring_submit_brief_insufficient
```

### report-reader-blind

```text
mcp__literature_research__blind_reader_get_input
mcp__literature_research__blind_reader_submit
```

### report-reader-brief-check

```text
mcp__literature_research__brief_check_get_input
mcp__literature_research__brief_check_submit
```

### integrity-reviewer

```text
mcp__literature_research__integrity_get_input
mcp__literature_research__integrity_inspect
mcp__literature_research__integrity_read_source
mcp__literature_research__integrity_submit
```

### wiki-builder

```text
mcp__literature_research__wiki_query
mcp__literature_research__wiki_projection
mcp__literature_research__wiki_inspect
mcp__literature_research__publish_wiki
```

Specialist 全部继续：

```text
model: inherit
```

Specialist 全部不得拥有：

```text
Read
Skill
Agent
Bash
Write
Edit
WebSearch
WebFetch
其他角色 MCP tool
```

不要用：

```text
mcp__literature_research__*
```

给 specialist。

---

# 7. 收紧 Wiki authority：Main 不再兼任 Wiki Builder

当前 Main 与 `wiki-builder` 同时拥有：

```text
wiki_query
wiki_projection
wiki_inspect
publish_wiki
```

这让 Wiki Builder 失去真正的 role boundary。

本阶段请收口成：

```text
Main Researcher
    ↓ dispatch
wiki-builder
    ↓ owns wiki semantic projection/publish tools
```

因此从 Main allowlist 移除：

```text
wiki_query
wiki_projection
wiki_inspect
publish_wiki
```

Main 在 Delivery validate 后 spawn fresh `wiki-builder`；Wiki Builder 完成后通过其 Agent result 告知 Main；Main 再执行 `delivery_orchestrator_close`。

不要为此新增 Wiki lifecycle state，也不要把 Wiki publish 迁进 DeliveryOrchestrator。

---

# 8. 修正 Agent Prompt 与真实 Runtime contract 的 drift

本阶段非常重要：不要只改 tool names。

每个 Agent body 必须与实际 Runtime input/output 及 canonical guide 一致。

## 总规则

1. 不要在 Agent prompt 中重新发明不存在的 schema；
2. 不要手写过时 function signature；
3. 工具参数以 MCP tool schema 为准；prompt 只描述语义顺序；
4. specialist 无 generic `Read`，因此不要再写“请自行读取 `references/...`”；
5. 可以在 body 中写：

```text
Maintainer semantic source: references/XXX_GUIDE.md.
This production agent prompt contains the execution-critical projection of that guide;
do not attempt to read repository files.
```

6. reference guide 继续是维护者 canonical semantic source；Agent prompt 是最小 runtime projection；
7. 不复制整个 guide，只复制执行必须的不变量。

---

# 9. Main Researcher prompt 修正要求

Main 的职责保持：

```text
唯一 global semantic authority
Contract
adaptive discovery
retention/materiality
reading-wave selection
global synthesis
completion request
Delivery routing
subagent dispatch
```

明确：

- 本地 discovery 只有 DeepXiv MCP；
- 不存在 WebSearch/WebFetch production requirement；
- latest/recent coverage 通过 date windows、terminology expansion、pagination、route/challenge search 完成；
- provider coverage 不足时形成 contract-material Gap，而不是假装存在 Web recall；
- max 4 concurrent deep-readers；
- `LITERATURE_RESEARCH_PROVIDER_CONCURRENCY` 不是 LLM agent concurrency；
- resume：`orchestrator_run_status` → lifecycle-specific view → `research_list_reading_work`；
- Main 只读取 `research_get_reading_result` 后做 cross-paper synthesis；
- revision conflict = re-view/re-synthesize，不盲 retry；
- Completion 与每个 Delivery reviewer 必须 fresh invocation；
- Wiki 由 `wiki-builder`，Main 不直接调用 Wiki MCP tools。

不要让 Main prompt 自己复制整份 SKILL.md；Main 已通过 `skills: literature-research` preload。

---

# 10. Deep Reader prompt 修正要求

Deep Reader 继续保持最小且自包含：

```text
assignment_ref
→ get assignment
→ inspect assigned source
→ targeted reads
→ submit one DeepReadResult
```

必须明确：

- 它不知道/不需要手抄 paper_ref；
- 不能读其他 paper；
- 不能 search；
- 不能看 Research State；
- 不能 global taxonomy/synthesis；
- 不能决定 Finding/OpenProblem/Gap；
- 不能 mutate Research；
- source unavailable 时可以不提交结果，让 assignment 保持 reusable；
- identical result retry idempotent；different result conflicts；
- GroundedStatement 只来自实际 reader source reads。

不要要求它读任何 reference file。

---

# 11. Completion Checker prompt 修正要求

保持独立 verification-only。

不要在 prompt 中写错误 signature，例如：

```text
completion_inspect(run_id, paper_ref)
```

真实 MCP schema 会要求 revision / refs；让工具 schema 自己指导参数。

语义上只要求：

```text
completion_view
→ targeted completion_inspect
→ targeted completion_read_source
→ completion_submit
```

Completion 判断：

- Contract coverage；
- major route coverage；
- evidence sufficiency；
- contradictions；
- retained corpus closure；
- open blocking gaps；
- backward Delivery sufficiency。

缺少 Web channel 不是 blocker。

不得：

```text
search
retain
research mutation
new research synthesis
```

---

# 12. Report Constructor：必须回到 Lean Report Brief v0.7

这是当前 Agent prompt 中的高风险 drift。

当前真正的 `ReportBrief` 只有五个字段：

```text
audience
promise
frame
arc
focus
```

Constructor prompt 中删除/禁止把 Brief 描述为：

```text
section plan
per-section claims
evidence binding plan
outline
heading tree
material plan
paper list
formula/table plan
```

Constructor 的 semantic authority 是：

```text
audience → reader starting assumptions / need
promise  → intended cognitive gain
frame    → explanatory coordinate
arc      → cognitive dependency/progression
focus    → attention allocation
```

必须明确：

```text
arc != section outline
focus != material inventory
```

具体 headings、hierarchy、section order、paragraphs、representative papers、citation placement、tables、formulas、local detail 属于 Authoring。

Constructor 可以 `inspect/read_source` 只为理解已经 accepted 的语义细节；如果必须形成新的 cross-paper research judgment 才能构造 Brief，应 `constructor_request_research_reopen`。

不要要求 Constructor 读取 guide file；body 本身应包含以上关键边界。

---

# 13. Report Author：修正“Brief 是结构计划”的错误

Author prompt 必须明确：

```text
Brief = cognitive design authority
Brief != prose wording authority
Brief != section tree
```

Authoring 自己拥有：

```text
headings
hierarchy
section order
paragraph organization
representative examples/papers
evidence placement
citations
tables
formulas
local explanation depth
finished target-language prose
```

但不能超越 accepted research semantics。

删除当前 prompt 中类似：

```text
inspect the brief's section plan
respect the brief's structure
```

这类旧模型措辞。

Author 可 targeted inspect/read source 来实现 accepted semantics，不得形成新的 Research consensus/generalization/Approach/OpenProblem。

如果 Brief 认知设计不足，使用 `authoring_submit_brief_insufficient`，不要填充虚构内容。

---

# 14. Blind Reader：保持 Phase 1 真正 cold read

Blind Reader 实际输入应理解为：

```text
deliverable description
audience
rendered Reader Surface
version binding / input digest
```

它看不到：

```text
Brief
Research State
PaperAnalysis
Constructor reasoning
Author reasoning
primary source tools
```

它只产出：

```text
received_understanding
blocking issues:
  observation
  reader_effect
  optional location
```

Phase 1 不做 MANUSCRIPT/BRIEF attribution。

保持无 `Read`、无 source tools。

---

# 15. Brief-Check Reader：修复最严重的信息流 prompt 错误

当前 Agent body 错误声称它会收到：

```text
finished manuscript + Brief
```

这是错误的。

真实 `BriefCheckInput` 是：

```text
frozen_blind_read
blind_read_digest
brief
brief_digest
contract
manuscript_digest
input_digest
```

**没有 Manuscript。没有 Reader Surface。**

请把 Agent prompt 改为：

```text
Phase 2 does not reread the manuscript.
The frozen Blind Read is the only bridge from Phase 1.
```

职责只有 attribution：

```text
Blind Reader observed material failure
        ↓
Brief already declared the missing cognition correctly?
        ├─ yes → MANUSCRIPT
        └─ no, Contract requires it → BRIEF
```

如果 frozen Blind Read 没有 material blocker 且 Brief/Contract alignment 没有问题：

```text
repair_target = None
```

即 PASS。

Phase 2 不重新发现 manuscript issue，不重新读 manuscript，不改写 frozen Blind Read。

---

# 16. Integrity Reviewer prompt 修正要求

保持：

```text
finished current Delivery
+ accepted research context
+ targeted primary-source verification
```

它可以判断：

```text
PASS
REVISE_DELIVERY(MANUSCRIPT|BRIEF)
REOPEN_RESEARCH
```

不要把 Integrity prompt 简化成“只核报告已经引用的 source，不能检查 accepted semantic mismatch”。它还必须判断：

- claim strength vs accepted research semantics；
- comparison/benchmark boundary；
- causal language；
- recency claim；
- high-risk generalization；
- manuscript 是否超出 accepted State；
- 必要时 targeted primary-source verification。

不得 broad discovery/search，也不得 Research mutation。

不要写“best/first/outperforms 必须逐字 verbatim 出现在论文”这种比 canonical guide 更强的机械规则；按 evidence-strength 与 claim-strength 关系判断。

---

# 17. Wiki Builder prompt 修复 lifecycle 错误

当前 prompt 写成：

```text
Only closed runs may be projected;
never pull from DELIVERY.
```

这是错误的。

当前正式流程是：

```text
certified Report publish
→ delivery validate
→ Wiki build/publish while run is still DELIVERY
→ delivery close
```

Wiki eligible source 应按现有 Runtime / Wiki Guide：

```text
DELIVERY or CLOSED
backed by valid CompletionPassBasis
```

不得使用：

```text
RESEARCH
COMPLETION_CHECK
partial authorization without valid completion basis
```

Wiki 是 rebuildable non-authoritative projection，不是 Research artifact/state。

Wiki Builder 不得 editorialize beyond accepted semantics。

---

# 18. Host Contract Tests：把“裸 MCP inventory”与“Host inventory”彻底分层

当前 `tests/test_host_contract.py` 直接：

```python
server.list_tools()
```

得到裸 tool names，然后与 Agent frontmatter 比较。

这只能验证 MCP server contract，不能验证 Claude Code Host contract。

请显式定义两个 inventory：

```python
bare_mcp_inventory = {tool.name for tool in await server.list_tools()}

host_mcp_inventory = {
    f"mcp__literature_research__{name}"
    for name in bare_mcp_inventory
}
```

## 必须新增/修改的测试

### MCP adapter layer

验证：

```text
research_view
reader_read_source
...
```

存在于 bare inventory。

### Host layer

验证 Agent frontmatter 中的 MCP tool 全部属于：

```text
host_mcp_inventory
```

并且不存在裸 MCP tool name。

### Main contract

验证：

- `skills` 包含且只需要 preload `literature-research`；
- MCP tools fully-qualified；
- `Agent(...)` 正好 8 个 specialist；
- Main 无 specialist submit tools；
- Main 无 Wiki semantic/publish MCP tools；
- Main 无 Bash/Write/Edit/Web；
- Main 允许 Read；
- max-4 deep reader policy 存在。

### Specialist contract

验证：

- exact fully-qualified allowlist；
- 无 `Read`；
- 无 `Skill`；
- 无 `Agent`；
- 无 Bash/Write/Edit/Web；
- 无 cross-role MCP tool；
- `model: inherit`。

### Semantic host contract

用少量高价值 deterministic assertions 锁住本轮发现的 drift，不做脆弱的整篇文本 snapshot。

至少验证：

1. Constructor prompt 包含 `audience/promise/frame/arc/focus`；
2. Constructor prompt 明确 `arc` 不是 section outline；
3. Constructor prompt 不把 Brief 定义成 section plan；
4. Author prompt 明确 concrete headings/section order 属于 Authoring；
5. Brief-check prompt 明确 **NO Manuscript / NO Reader Surface**；
6. Brief-check prompt 不再声称“receive finished manuscript”；
7. Wiki Builder 明确允许 DELIVERY + CLOSED eligible sources；
8. Main 不直接拥有 Wiki tools；
9. docs 不把 WebSearch/WebFetch 作为 production hard requirement；
10. Production entrypoint 文档明确 `claude --agent main-researcher`。

不要把测试写成依赖整段 prose 完全相同；测试真正的 semantic contract marker。

---

# 19. Doctor：验证真正 Host contract

当前 Doctor 同样用 bare `server.list_tools()` 去比较 Agent tools，需要同步修正。

Doctor `--project-dir` host check 应：

1. parse `.mcp.json`；
2. 验证 server = `literature_research`；
3. 验证 project-path expansion 使用 `${CLAUDE_PROJECT_DIR:-.}` 或等价不依赖用户绝对路径的实现；
4. 验证 launcher/entrypoint 文件存在；
5. 获取 real bare MCP inventory；
6. derive fully-qualified host inventory；
7. parse agent `tools` + `skills`；
8. 检查 unknown host tools；
9. 检查 bare-name leak；
10. 检查 Main/specialist over-privilege；
11. 检查 9 agent files；
12. 检查 Main preload `literature-research`；
13. 不联网；
14. 不修改 workspace trust；
15. 不 auto-approve MCP。

Standalone Skill doctor 在不传 `--project-dir` 时继续保持原有基础语义，不因为没有 project agents 而失败。

---

# 20. 文档收口

更新：

```text
README.md
.claude/skills/literature-research/README.md
.claude/skills/literature-research/SKILL.md
.claude/skills/literature-research/references/RUNTIME_API.md
```

只改与本轮 Host contract 有关的部分。

必须明确：

```text
Production:
claude --agent main-researcher
```

兼容入口：

```text
/literature-research
```

可以继续存在，但它不是与 production Agent tool restriction 等价的安全边界。

文档中的 MCP tool 示例可以继续使用 domain/bare 名称描述概念流程，但如果明确描述 `.claude/agents/*.md tools:` 或 Host allowlist，必须写 fully-qualified Host name，避免两层名称混淆。

补一小段术语说明：

```text
MCP server tool name:
research_view

Claude Code host tool name:
mcp__literature_research__research_view
```

---

# 21. Cross-platform launcher tests

如果按建议增加 Node launcher，至少 deterministic 测试：

```text
Windows path preference:
.venv/Scripts/python.exe

POSIX path preference:
.venv/bin/python

fallback order deterministic

arguments forwarded unchanged

no credentials embedded

no research/workspace mutation logic
```

不要真的依赖 CI 当前运行 Windows 才测试路径选择；把 resolver 做成可单测的纯函数或可注入 platform/path probes。

保留现有并发 state test；本轮无需扩大 Domain regression。

---

# 22. 本阶段测试范围

本阶段要求全部测试**离线、确定性、无真实论文网络调用**。

至少运行：

```text
python -m unittest tests.test_host_contract
python -m unittest tests.test_bad_case_regressions
python -m unittest tests.test_concurrent_semantic_writes
```

如果项目现有测试 discovery 可用，再运行：

```text
python -m unittest discover -s tests
```

如果测试框架实际使用 pytest，可用等价命令；不要为了命令形式改测试框架。

运行 project host doctor：

```text
python .claude/skills/literature-research/scripts/doctor.py \
  --workspace workspace \
  --project-dir .
```

DeepXiv token / MathJax 等已有 install dependency 如果导致 standalone doctor 不健康，要区分：

```text
Runtime install readiness
vs
Host contract correctness
```

不要为了让测试绿而削弱原有 fail-closed install checks。

---

# 23. 允许的轻量 Host smoke；明确不做完整 E2E

如果本机存在 `claude` 命令，可以做**非模型、非研究** smoke：

```text
claude mcp list
claude mcp get literature_research
```

目的仅是观察：

```text
Pending approval
Connected
Failed to connect
```

不得通过修改 tracked settings 自动批准 server。

如果 workspace 尚未 trusted，`Pending approval` 是合法结果，不视为失败。

本阶段**不要**运行：

```text
claude --agent main-researcher -p "做一份真实文献调研..."
```

不要：

- 创建真实长 research run；
- 调 DeepXiv 做实际搜索；
- spawn 真实 4 个 reader 做论文阅读；
- 完成 Completion；
- 生成真实 Report；
- 走 Fresh Reader / Integrity；
- publish Wiki。

完整 E2E 留下一阶段单独做 clean-room acceptance。

---

# 24. 不要顺手做的事情

这阶段特别容易 scope creep。不要：

- Plugin 化；
- 重写 Runtime kernel；
- 引入 Agent SDK；
- 增加另一套 orchestrator service；
- 多 MCP server 拆分；
- 新增 Research scheduler Domain；
- 新增 reviewer score；
- 新增 report section IR；
- 把 ReportBrief 改回 outline；
- 给 specialist generic filesystem access；
- 给 Main specialist submit authority；
- 给 Main Wiki publish authority；
- 给 Fresh Reader source access；
- 让 Brief Check Reader重新读 Manuscript；
- 让 Completion Checker搜索新论文；
- 因没有 WebSearch 而阻塞 Completion；
- 用 Hook 重写 Runtime invariant；
- 做完整 E2E。

---

# 25. 完成标准

本阶段只有同时满足以下条件才算完成。

## Host config

```text
[ ] .mcp.json 不再裸引用 ${CLAUDE_PROJECT_DIR}
[ ] project path 使用 ${CLAUDE_PROJECT_DIR:-.} 或等价安全方式
[ ] stdio bootstrap 跨 Windows/POSIX 有 deterministic 策略
[ ] 不包含 token / 用户绝对路径
```

## Tool binding

```text
[ ] MCP adapter 仍使用 bare tool names
[ ] Agent tools 全部使用 mcp__literature_research__<tool>
[ ] Host tests 区分 bare MCP inventory 与 host inventory
[ ] Doctor 区分 bare MCP inventory 与 host inventory
[ ] 不存在把 server.list_tools() 裸名直接当 Agent Host tool name 的测试
```

## Main

```text
[ ] main-researcher skills preload literature-research
[ ] production 文档入口为 claude --agent main-researcher
[ ] Agent(...) 正好允许 8 个 specialist
[ ] Main 无 specialist submit tools
[ ] Main 无 Wiki semantic/publish tools
[ ] Main 无 Bash/Write/Edit/Web
[ ] max 4 deep-reader policy 保留
```

## Specialists

```text
[ ] exact fully-qualified role MCP allowlist
[ ] 无 Read
[ ] 无 Skill
[ ] 无 Agent
[ ] 无 Bash/Write/Edit/Web
[ ] 无 cross-role tool
```

## Semantic prompt consistency

```text
[ ] Constructor 的 Brief = audience/promise/frame/arc/focus
[ ] Constructor 不再描述 section plan/evidence-binding IR
[ ] Authoring 拥有 concrete document structure
[ ] Blind Reader 只看 Reader Surface
[ ] Brief Check 只看 frozen Blind Read + Brief + Contract，不看 Manuscript
[ ] Integrity 与 accepted Research semantics 对齐，不只是 citation string check
[ ] Wiki Builder 允许 DELIVERY/CLOSED eligible sources
[ ] Main 不再兼任 Wiki Builder
```

## Tests

```text
[ ] host contract tests green
[ ] bad-case regressions green
[ ] concurrent semantic writes green
[ ] project host doctor 的 Host contract 部分 green
[ ] 所有新增测试 offline deterministic
[ ] 没有真实 DeepXiv call
[ ] 没有完整 E2E
```

---

# 26. 最终交付格式

完成代码后，给出一个简洁但可审计的最终总结，必须包含：

```text
1. 当前 commit SHA
2. 修改文件列表
3. P0 Host fixes
4. Agent semantic fixes
5. Host test/Doctor 如何从 bare MCP layer 改成 Host layer
6. 实际运行的测试命令与结果
7. 未运行哪些 E2E（明确说明完整 E2E 被刻意延期）
8. 仍存在的已知风险
9. 下一阶段建议：clean-room Claude Code E2E acceptance
```

如果某个要求因为当前本地 Claude Code 行为无法确定：

- 不联网查；
- 不猜测并提交大范围 workaround；
- 优先从本机 `claude --help`、`claude mcp list/get`、现有配置解析错误、deterministic tests 得出最小结论；
- 如果仍不可确认，保持实现保守，并在最终总结写清楚“Host smoke 尚待 E2E 阶段验证”。

本阶段的成功标准不是“跑完一篇论文综述”，而是：

> **Claude Code Host 看到的工具、Agent 真正拿到的权限、Agent 被告知的职责，以及 Python Runtime 实际允许的 capability，四者不再互相矛盾。**
