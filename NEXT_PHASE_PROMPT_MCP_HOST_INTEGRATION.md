# 下一阶段执行提示词：MCP Host Integration 收口

> 目标分支：`mcp`
>
> 本提示词基于当前已观察到的 `mcp` 分支状态编写。分析时的 HEAD 为
> `aefa3208999438f94d4531a10a58393dfefa55d4`。执行前先确认当前 HEAD；如果分支已有新提交，
> 不要 reset 或覆盖新工作，先重新阅读新 diff，并在保持本文架构目标不变的前提下适配。

## 你的任务

继续完成 `literature-research` 的 **Claude Code Host Integration**。

当前 Python Runtime / MCP adapter 已经完成了大部分底层重构：

- `mcp_adapter.py` 已暴露 role-scoped Research / Deep Reader / Completion / Delivery / Wiki tools；
- `ReadingAssignment` / `DeepReadResult` 已将并行阅读从 global Research State 中拆出，并绑定真实 `paper_ref`；
- `OperationalUsageStore` 已把 source/search attempt accounting 从 semantic `state_revision` 中拆出；
- `JsonResearchRunRepository` 已有 per-run file lock + unique temp file + CAS；
- provider calls 已有 `BoundedSemaphore`；
- Delivery 已有 role-scoped capability façade、input digest、report-session lock 与 certified publication boundary；
- CLI 与 MCP 共用同一 Runtime kernel。

**不要重写这些已经成立的边界。**

这一阶段的核心不是继续发明 Research Domain，而是把已经存在的 Runtime capability model
真正落到 Claude Code 的 project-scoped MCP + first-class Agents + 最小 guardrails + regression tests 上，
并补齐并行阅读恢复/调度仍未闭环的部分。

---

# 0. 开工前必须阅读

先阅读并理解当前实现，不要直接凭本文机械改代码：

```text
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
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/reading_work.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/operational_usage.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/persistence.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/source_access.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/paper_search.py
.claude/skills/literature-research/runtime/src/my_search_harness/runtime/certified_delivery.py
.claude/skills/literature-research/scripts/mcp_server.py
.claude/skills/literature-research/scripts/doctor.py

bad_cases/bad_case_2026-08-25_agent-search-rl-survey/FAIL_ANALYSIS.md
```

然后检查：

```text
git status
git log --oneline -10
git diff main...HEAD --stat
```

不要删除历史 run、bad case、wiki build 或用户已有成果。

---

# 1. 本阶段的架构目标

完成后，生产路径应真实变成：

```text
Claude Code main thread
└── main-researcher
    │
    ├── native WebSearch / WebFetch
    ├── role-scoped literature_research MCP tools
    └── Agent(...) only for fixed specialist roles
          ├── deep-reader
          ├── completion-checker
          ├── report-constructor
          ├── report-author
          ├── report-reader-blind
          ├── report-reader-brief-check
          ├── integrity-reviewer
          └── wiki-builder

                    ↓ stdio MCP

literature_research MCP server
                    ↓
          existing Python Runtime
                    ↓
Capabilities / State / Reading Work / Delivery / Wiki
```

核心原则：

```text
Role prompt    → 决定“应该思考什么”
Agent tools    → 决定“实际上能做什么”
MCP adapter    → typed AI-facing capability boundary
Python façade  → role/lifecycle authority
Domain rules   → semantic invariants
Locks/CAS      → concurrency consistency
Hooks          → 只做横切 guardrail，不复制 Domain 逻辑
```

---

# 2. 硬性不变量：不要破坏

以下内容视为已冻结设计，除非你发现明确 bug 并用测试证明必须改：

1. **不要新增 Research lifecycle state。** 保持：
   `RESEARCH → COMPLETION_CHECK → DELIVERY → CLOSED`。
2. **不要把 Research outer loop Python FSM 化。** Search / read / synthesis 的语义顺序仍由 Main Researcher 决定。
3. **不要新增 persisted ReadingTask queue / AgentState / Batch Domain。** `ReadingAssignment/Result` 是 operational work product，不是第二套 Research State。
4. **只有 semantic mutation 推进 `state_revision`。** Search、source read、usage reserve、reading assignment/result 不得推进 semantic revision。
5. **Deep Reader 永远不能直接写 Research State。** Main 汇总 paper-local result 后统一 `research_apply_mutation`。
6. **Completion Checker 不能 search / retain / mutate Research。**
7. **Delivery specialist 不能创建新的 Research semantics。**
8. **Fresh Reader 两阶段必须是不同 fresh Agent。** 不得复用/Resume 同一个 reviewer instance 来绕过 cold read。
9. **Integrity Reviewer 不得 broad search。**
10. **CLI 继续保留。** MCP 和 CLI 必须调用同一个 Runtime kernel；不要建立第二套业务逻辑。
11. **生产 MCP 不恢复 generic Delivery compatibility tools。** Compatibility/debug 继续留 CLI。
12. **不要直接编辑 `state.json`、`usage.json`、reading work、`report_session.json` 或 artifact。**
13. **不要把 deterministic validation 迁回 prompt 或 hook。**
14. **这一阶段先不要迁 Claude Code Plugin。** 先把 project-scoped standalone `.claude/` Host Integration 做实并完成 E2E；Plugin packaging 留下一阶段。
15. **第一版不要做 model/cost 优化。** 所有 fixed Agents 先 `model: inherit`，先证明权限与正确性。

---

# 3. 当前已确认的未闭环问题

## GAP-A：文档已经宣称有 `.mcp.json` 和 `main-researcher`，仓库实际上没有

当前 README/SKILL 已把 production path 描述成：

```text
project .mcp.json
claude --agent main-researcher
role-scoped MCP tools
```

但当前仓库 `.claude/` 仍只有 `skills/`，没有真正提交：

```text
.mcp.json
.claude/agents/*.md
```

这是本阶段最高优先级问题。不要继续让文档描述一个不存在的 Host 配置。

## GAP-B：Role semantics 已经存在，但还不是 Claude Code first-class Agents

需要把现有逻辑角色真正落到 project agents：

```text
main-researcher
deep-reader
completion-checker
report-constructor
report-author
report-reader-blind
report-reader-brief-check
integrity-reviewer
wiki-builder
```

每个 specialist 的 tool surface 必须是 allowlist，不要靠 prompt 写“请不要调用别的工具”。

## GAP-C：Reading work “可恢复”仍缺 discovery API

当前：

```text
research_create_reading_assignment(...) -> assignment_ref
reader_submit_result(assignment_ref, ...)
research_get_reading_result(run_id, assignment_ref)
```

但是 Main 会话丢失后，如果 `assignment_ref` 只存在于旧对话上下文，就没有 MCP tool
可以枚举当前 run 已创建的 ReadingAssignment / 已完成 Result。

这会导致 persisted reading work 变成 orphaned work，恢复时 Main 只能重复创建 assignment，
从而浪费已完成并行阅读。

必须补一个 **bounded, read-only, operational** recovery surface，例如：

```text
research_list_reading_work
```

具体命名可根据现有风格调整，但语义必须满足：

- 输入至少有 `run_id`；
- 可分页/有明确上限，不能一次把无限 work product 打进 context；
- 返回 assignment_ref、paper_ref、basis_revision、focus 的 bounded summary；
- 显示 result 是否存在，必要时返回 result digest，不默认返回完整 result；
- 完整 result 仍通过 `research_get_reading_result` 按 assignment_ref 获取；
- 不推进 `state_revision`；
- 不进入 ResearchRun；
- scratch 被删后返回空即可，Main 可从 Reading Frontier 重建工作；
- 不新增 persisted queue/FSM。

同时更新 resume protocol：Main 在 RESEARCH resume 时先读 `research_view`，再检查已有 reading work，
复用仍有价值的 completed/pending assignment，而不是盲目重复派发。

## GAP-D：旧 bad case 的“LLM 子代理并发超限”还没有真正被 Runtime semaphore 解决

当前 `provider_concurrency` 的 `BoundedSemaphore` 保护的是 DeepXiv/search/source provider call，
它**不等于** Claude 推理网关的 subagent concurrency limit。

旧 bad case 中 7 个 Deep Reader 同时启动造成 503/并发限制；新的 persisted assignment 能让失败可恢复，
但 Main 仍可能一次 spawn 太多 LLM agents。

这一阶段不要造 Agent scheduler Domain。先建立明确 Host orchestration policy：

- 第一版 Main 同时 active 的 `deep-reader` **最多 4 个**；
- reading wave 可以大于 4，但按小批并发 dispatch；
- 某个 Agent 因 overloaded/rate-limit/503 失败时，保留 assignment，不要丢任务；
- 等当前 active readers 收敛后，以更小并发重试失败 assignment；
- 不把 provider `LITERATURE_RESEARCH_PROVIDER_CONCURRENCY` 当成 LLM agent concurrency；
- 这属于 Host orchestration policy，不写入 Research State；
- 在 Agent prompt / Skill orchestration 中明确；
- 写 regression / contract test，至少静态保证 main instructions 不鼓励无界并发。

如果当前 Claude Code 提供可靠、项目级的官方 subagent concurrency 配置，可使用；
但不要依赖未经验证的环境变量或私有行为。先查当前安装版本/官方文档，再决定是否额外配置。

## GAP-E：Doctor 只检查 Runtime，不检查 Host Integration

当前 `doctor.py` 能检查 MCP SDK/server import，但不能证明：

```text
.mcp.json 存在且路径正确
agent files 存在
agent tool allowlists 与 MCP tool inventory 对齐
main 只能 spawn 固定角色
README 所声称的生产入口真的存在
```

补一个 deterministic Host integration check。

可以：

- 扩展现有 doctor，增加可选 `--project-dir`；或
- 增加一个很小的 host/config validation script。

要求：

- standalone Skill 安装时不能因为项目没有 agents 而破坏基础 Runtime doctor；
- project integration test 要能 fail closed；
- 不尝试绕过 Claude workspace trust；
- 不往 repo 提交 `enableAllProjectMcpServers` 一类自批准配置；用户第一次打开项目仍应正常看到 MCP approval/trust 流程。

## GAP-F：文档 authority 有漂移

当前 root `README.md` 仍是旧架构版本，而 Skill README 已描述新 MCP 架构。
另外 SKILL 的 Wiki 章节提到 repository-root `WIKI_BUILD_GUIDE.md`，但当前 canonical guide 实际位于：

```text
.claude/skills/literature-research/references/WIKI_BUILD_GUIDE.md
```

请收口：

- root README 更新为项目 landing page，准确描述当前 source-of-truth；
- 不复制一整份 Skill README，避免再次漂移；
- 明确 canonical Wiki guide 只有一个位置；
- README / SKILL / RUNTIME_API 中所有生产命令、Agent 名称、tool 名称必须与实际文件一致。

---

# 4. 实现 `.mcp.json`

在 repository root 提交 project-scoped `.mcp.json`，server name 保持：

```text
literature_research
```

使用本地 stdio server，最终调用现有：

```text
.claude/skills/literature-research/scripts/mcp_server.py
```

要求：

1. workspace 绑定 repository project 的 `workspace/`；
2. 不把 DeepXiv token 放进 `.mcp.json`；token 继续由现有 credential resolution 负责；
3. 不 hard-code 用户绝对路径；
4. 使用 `CLAUDE_PROJECT_DIR` / project-relative resolution；
5. project `.mcp.json` 中如果引用环境变量，遵守当前 Claude Code 对 `${VAR:-default}` 的规则；
6. **必须考虑 Windows + POSIX。** 不要把 command 永久写死为仅存在于一种平台的：
   `.venv/bin/python` 或 `.venv/Scripts/python.exe`。

优先复用现有 `mcp_server.py` 的 venv re-exec 逻辑。如果 `.mcp.json` 的启动 executable 本身无法跨平台可靠解析，
可以增加一个极薄的 cross-platform launcher；launcher 只能负责定位解释器和 exec/spawn server，
不得承载任何 Research/MCP 业务逻辑。

Node 已经是 math renderability 的安装依赖，如果最终选择一个极小 Node launcher 来选择 Windows/POSIX venv Python，
这是可接受的；但先选择最小、可测试的方案。

完成后至少验证：

```text
claude mcp get literature_research
claude mcp list
```

注意 project MCP 第一次加载需要用户 workspace trust / approval。不要通过 tracked settings 绕过这个安全边界。
如果自动化环境无法完成 interactive approval，则把这一步作为明确 manual smoke test，并仍完成静态 config test。

---

# 5. 创建 first-class Agent definitions

创建：

```text
.claude/agents/main-researcher.md
.claude/agents/deep-reader.md
.claude/agents/completion-checker.md
.claude/agents/report-constructor.md
.claude/agents/report-author.md
.claude/agents/report-reader-blind.md
.claude/agents/report-reader-brief-check.md
.claude/agents/integrity-reviewer.md
.claude/agents/wiki-builder.md
```

使用当前 Claude Code 官方支持的 frontmatter，不要沿用过时字段。
这些是 project agents，不是 plugin agents，因此可以使用 project-agent 支持的 `mcpServers` 等字段；
但核心 isolation 仍必须由 `tools` allowlist 实现。

第一版统一：

```text
model: inherit
mcpServers: literature_research
```

不要给 specialist `Bash` / `Write` / `Edit` / broad `Agent`。

如果 MCP tool search 机制要求 `ToolSearch` 才能加载 deferred schema，则只把 `ToolSearch` 加入相应角色；
先在当前 Claude Code 版本验证，不要猜。

## 5.1 main-researcher

职责：唯一 global semantic Research authority + lifecycle orchestrator。

建议 native capability：

```text
Read
WebSearch
WebFetch
ToolSearch            # 仅在当前版本确实需要时
Agent(deep-reader, completion-checker, report-constructor, report-author,
      report-reader-blind, report-reader-brief-check, integrity-reviewer, wiki-builder)
```

**必须使用 `Agent(type,...)` allowlist，而不是裸 `Agent`。**

Main 不要有：

```text
Bash
Write
Edit
reader_submit_result
completion_submit
constructor_submit_brief
authoring_submit_*
blind_reader_submit
brief_check_submit
integrity_submit
publish_wiki
```

Main MCP tools 只包括：

```text
orchestrator_run_status

research_create_run
research_view
research_inspect
research_audit_history
research_search_papers
research_retain_papers
research_inspect_source
research_read_source
research_create_reading_assignment
research_list_reading_work      # 本阶段新增，名称可按实现调整
research_get_reading_result
research_apply_mutation
research_reconcile_paper_identity
research_request_completion

delivery_orchestrator_status
delivery_orchestrator_reopen_research
delivery_orchestrator_render_certified
delivery_orchestrator_publish_certified
delivery_orchestrator_validate
delivery_orchestrator_close

wiki_query                    # 只作为已有知识的 read-only prior，可保留
```

Main 预加载 `literature-research` Skill（如果当前 `skills:` frontmatter 是正确做法），
使 `SKILL.md` 成为 orchestration policy；不要把整份 SKILL 重复粘贴进 agent body。

Main agent body 只强调：

- global semantic authority；
- state reload / CAS discipline；
- specialist dispatch；
- max 4 concurrent Deep Readers；
- fresh-role rules；
- 不直接做 specialist submit。

## 5.2 deep-reader

只允许：

```text
reader_get_assignment
reader_inspect_source
reader_read_source
reader_submit_result
```

不得有：

```text
research_*
completion_*
constructor_*
authoring_*
blind_reader_*
brief_check_*
integrity_*
wiki_*
WebSearch
WebFetch
Bash
Write
Edit
Agent
```

Deep Reader body 自包含 paper-local authority 规则，不要加载整个 SKILL：

- 输入只信 `assignment_ref`；
- 先 `reader_get_assignment`；
- 只能读 assignment 绑定 paper；
- 机制/实验/局限必须来自 reader source tools；
- 输出 `DeepReadResult`；
- 最后只返回 submission receipt / very short status，完整结果由 Main 用 `research_get_reading_result` 拉取；
- 不形成 global taxonomy / Finding / Gap / Delivery judgment。

## 5.3 completion-checker

只允许：

```text
completion_view
completion_inspect
completion_read_source
completion_submit
```

可以有 `Read` 读取 `COMPLETION_GUIDE.md`，但不得 WebSearch/WebFetch/Bash/Write/Edit/Agent。
每次 Completion 必须 spawn fresh instance，不 Resume 前一个 checker。

## 5.4 report-constructor

只允许：

```text
constructor_get_input
constructor_inspect
constructor_read_source
constructor_submit_brief
constructor_request_research_reopen
```

加 `Read` 读取 `REPORT_CONSTRUCTION_GUIDE.md`。
不得拥有 Author/Reader/Integrity submit tools。

## 5.5 report-author

只允许：

```text
authoring_get_input
authoring_inspect
authoring_read_source
authoring_submit_manuscript
authoring_submit_brief_insufficient
```

加 `Read` 读取 `REPORT_WRITING_GUIDE.md`。
不得 mutate Research，不得 broad search。

## 5.6 report-reader-blind

只允许：

```text
blind_reader_get_input
blind_reader_submit
```

加 `Read` 读取 `REPORT_REVIEW_GUIDE.md`。
不得有任何 inspect/read-source tool。
不得读取 Brief 或 Manuscript 文件绕过 Runtime projection。

## 5.7 report-reader-brief-check

只允许：

```text
brief_check_get_input
brief_check_submit
```

加 `Read` 读取 `REPORT_REVIEW_GUIDE.md`。
它必须是与 blind reader **不同的新 Agent instance**。
不得重新读取 Reader Surface / Manuscript。

## 5.8 integrity-reviewer

只允许：

```text
integrity_get_input
integrity_inspect
integrity_read_source
integrity_submit
```

加 `Read` 读取 `RESEARCH_INTEGRITY_GUIDE.md`。
不得 search / retain / mutate Research。

## 5.9 wiki-builder

只允许：

```text
wiki_projection
wiki_inspect
publish_wiki
```

必要时可加 read-only `wiki_query`，但默认不需要。
加 `Read` 读取 canonical `references/WIKI_BUILD_GUIDE.md`。

Main 在 certified report publish + validate 后 spawn wiki-builder；Wiki 成功/可解释失败后 Main 才 close run。
Wiki failure 不 reopen Research，也不 invalid report。

---

# 6. MCP tool policy 必须自动验证

不要只“看起来像”role-scoped。

增加 deterministic test / host check，解析当前 MCP server 实际暴露的 tool inventory，验证至少：

1. MCP server 名称是 `literature_research`；
2. expected production tools 都存在；
3. generic/legacy Delivery compatibility tools没有意外回到 MCP；
4. 每个 `.claude/agents/*.md` 的 tool allowlist 都能 resolve；
5. specialist 不包含越权 tool；
6. Main 的 Agent allowlist 只包含固定角色；
7. Main 不含 specialist submit tool；
8. Deep Reader 只有 reader 四件套；
9. Blind Reader 没有 evidence inspect/read；
10. Brief-check Reader 没有 manuscript/reader-surface bypass tool；
11. tool 名称使用实际 Claude Code 名称：

```text
mcp__literature_research__<tool_name>
```

不要维护一份很容易漂移的手写“第二 MCP schema”。测试可以有 expected role-policy set，
但工具输入 schema 仍以 `mcp_adapter.py` 的 server registration 为唯一实现来源。

---

# 7. Reading work recovery：具体要求

为 `ReadingWorkStore` 增加 bounded listing/projection，不要让 Main 扫 filesystem。

建议数据形态类似：

```text
ReadingWorkSummary
- assignment_ref
- run_id
- paper_ref
- basis_revision
- focus
- has_result
- result_digest | null
```

如果需要 continuation/pagination，复用项目已有 bounded projection 风格。

关键行为测试：

- 同一 run 创建多个 assignment，可枚举；
- 不同 run 不串数据；
- result 提交后 summary 变成 has_result=true；
- identical result retry idempotent；
- different result retry conflict；
- listing 不推进 state revision；
- result retrieval 不推进 state revision；
- scratch 删除后 listing 为空，但 authoritative State 完整；
- Main 能从 `research_view` Frontier 重建 assignment。

不要把 assignment ref 写入 ResearchRun。

---

# 8. 并发与旧 bad case regression 必须覆盖

针对 `bad_case_2026-08-25_agent-search-rl-survey` 至少补以下自动化测试。
如果仓库没有现成 test framework，优先使用 Python 标准库 `unittest` 或引入最小、明确的 dev/test setup；
不要让 production runtime 为测试引入大依赖。

## FAIL-1 state atomic write / CAS

测试：

- 并发 semantic writers 针对同一 expected revision；
- 只能有合法成功/RevisionConflict，不得损坏 state JSON；
- 最终 state 可 decode、validate；
- Windows-compatible path/locking assumptions 不依赖 POSIX rename 特性。

## FAIL-2 paper_ref handoff

测试：

- Main 创建 assignment 时绑定真实 paper_ref；
- Deep Reader 只拿 assignment_ref；
- reader 无参数可以替换 paper_ref；
- result envelope 的 paper_ref 必须与 assignment 一致；
- 不再需要人工 `arxiv_id → paper_ref` ref-mapping 文件。

## FAIL-3 LLM / provider concurrency

Runtime test：

- fake provider 并发调用时，实际同时进入 provider 的数量不得超过 `provider_concurrency`；
- usage accounting 正确且不推进 semantic revision。

Host policy test：

- Main orchestration 明确 max 4 concurrent deep-reader；
- failure assignment 可以重试，不会因一次 Agent 503 丢失；
- 不新增持久化 Agent queue。

## FAIL-4 WebFetch 绕 Primary Evidence Gate

至少保证 authority surface：

- deep-reader 没有 WebFetch/WebSearch；
- Deep Reader 的 mechanism-level paper result 只能通过 reader source tools 获取 source content；
- Main 的 WebSearch/WebFetch 继续只用于 discovery/canonical metadata counter-recall；
- 不为了“方便”给 deep-reader 增加 Web tools。

不要用一个很弱的“只要 audit 中出现过一次 source_read_attempt 就证明所有 claim grounded”的伪保证。
Runtime 只保证 capability/evidence path；semantic grounding 仍由 paper-local locators + Completion/Integrity 判断。

## FAIL-5 reading frontier stalled

做一个无真实网络的 fake-provider workflow test：

```text
create run
retain papers
create reading assignments
parallel/fake submit results
Main retrieve results
single atomic research mutation
close Frontier
request completion
```

至少证明基础设施不会再因为 operational reads / assignment persistence / CAS 设计而卡死。
不要求测试中的 LLM 真正写高质量综述。

---

# 9. Source/read concurrency 语义检查

再次确认并用测试锁死：

```text
research_search_papers
research_inspect_source
research_read_source
reader_inspect_source
reader_read_source
completion_read_source
constructor_read_source
authoring_read_source
integrity_read_source
```

属于 operational observation / accounting，不应推进 semantic `state_revision`。

多个并行 Deep Reader source read：

- 不应该互相制造 semantic RevisionConflict；
- provider concurrency 受 semaphore 控制；
- usage.json 并发安全；
- events/audit 并发追加安全；
- state.json 不因纯 source read 被反复重写。

这是旧 bad case 的核心修复之一，必须成为 regression invariant。

---

# 10. 最小 Hook / Guardrail

完成 Agent allowlist 后再加 Hook；不要反过来用 Hook 模拟 RBAC。

本阶段 Hook 只做最小横切保护，例如 project-level `PreToolUse`：

- 拒绝 `Write` / `Edit` 直接改 `workspace/runs/**/state.json`；
- 拒绝直接改 `usage.json`、`events.jsonl`、`delivery/report_session.json`、certified artifacts；
- 拒绝直接改 Runtime-owned `scratch/<run>/reading/**/assignment.json|result.json`；
- 可以提示“use MCP/Runtime capability instead”。

注意：

- production main/specialists 本来就不应拥有 Write/Edit；Hook 是 defense-in-depth，主要保护默认开发会话；
- 不要在 Hook 里重新实现 lifecycle、revision、paper eligibility、citation validation 等 Domain rule；
- 不要写脆弱的巨型 shell parser；
- 不要全局禁止 developer CLI，CLI 仍是测试/诊断接口。

如果当前 Claude Code permissions 能更简单、确定性地表达 protected Write/Edit path，可优先用官方 permission rule；
但不要影响测试/开发需要的普通代码编辑。

---

# 11. Doctor / Host validation

扩展 setup/doctor 文档并提供以下检查能力：

Runtime doctor（原有）：

```text
Python >= 3.11
mcp SDK
filelock
DeepXiv SDK/token
MathJax runtime
workspace writable
runtime import
mcp adapter import
```

Project host doctor（新增）：

```text
root .mcp.json exists and parses
server key == literature_research
stdio launcher path exists
all required .claude/agents files exist
agent names unique
agent frontmatter parseable
role tool policy passes
canonical guides exist
root README / Skill README do not claim missing files
```

不要把 “MCP server approved by user” 作为可由 repo 自己自动满足的条件。
可以报告：

```text
configured / pending approval / connected
```

但 workspace trust 属于用户安全边界。

---

# 12. 文档收口

完成实现后同步：

```text
README.md
.claude/skills/literature-research/README.md
.claude/skills/literature-research/SKILL.md
.claude/skills/literature-research/references/RESEARCH_PROTOCOL.md
.claude/skills/literature-research/references/RUNTIME_API.md
```

要求：

1. root README 做 project landing，不再保留旧 architecture；
2. production quickstart 明确：

```text
setup
→ doctor
→ approve project MCP once
→ claude --agent main-researcher
```

3. 说明 `/literature-research` 普通 Skill 调用仍可作为兼容/交互入口，但**authority-isolated production path** 是 `main-researcher`；
4. 明确 project `.mcp.json` 是 local stdio，不是 remote service；
5. 明确 CLI 是 developer/test adapter；
6. 明确 fresh roles 不能 Resume 复用；
7. 明确 Deep Reader max concurrency policy；
8. 明确 reading-work recovery API；
9. canonical Wiki guide 只保留一份 authority，推荐：

```text
.claude/skills/literature-research/references/WIKI_BUILD_GUIDE.md
```

删除“repository-root canonical WIKI_BUILD_GUIDE.md”这种当前不存在/会产生双 authority 的描述，
除非你真的有充分理由恢复 root canonical 文件；不要复制两份长期手工同步。

---

# 13. 本阶段不要做的事情

不要：

- 把整个项目迁成 Plugin；
- 拆成多个 MCP server；
- 引入外部数据库；
- 引入 Redis/Celery/task queue；
- 给 ResearchRun 增加 agent/task/batch 字段；
- 把 ReadingAssignment 变 Research Domain；
- 把 Completion 变评分器；
- 新增 paper importance score；
- 用 Hook 代替 Runtime validation；
- 删除 CLI；
- 删除历史 workspace/bad_cases；
- 顺手重写报告语义架构；
- 顺手大改 citation/wiki/domain schema；
- 更新/生成新的 dist zip 或根目录 snapshot zip（source integration 稳定后下一阶段再统一 packaging）；
- 为了让测试通过而放宽 capability boundary。

---

# 14. 建议提交顺序

尽量拆成逻辑清晰的 commits：

### Commit A — host config + agents

```text
.mcp.json
.claude/agents/*
最小 launcher（如需要）
```

先让 README 已经声称的 production entry 真实存在。

### Commit B — reading work recovery

```text
ReadingWorkStore bounded list/projection
Researcher capability
MCP tool
CLI debug parity（如果合理）
resume docs
```

注意 CLI parity 不是要求 CLI 与 MCP tool 1:1 全暴露；但 reading-work recovery 若是 Runtime capability，
开发诊断通常也应该有可观测入口。

### Commit C — tests / doctor / guardrail

```text
runtime regression
MCP inventory policy
agent policy validation
host doctor
minimal hook/permission guardrail
```

### Commit D — docs

```text
root README
skill README/SKILL
protocol/API sync
```

如果实际改动耦合很强，可以合并 commit，但最终历史必须可理解。

---

# 15. 验收标准

只有以下条件全部满足，才认为本阶段完成。

## Host

- [ ] root `.mcp.json` 存在；
- [ ] `literature_research` stdio server 能启动；
- [ ] 不含 token/absolute user path；
- [ ] Windows/POSIX 启动策略合理；
- [ ] `.claude/agents/` 中所有 fixed roles 存在；
- [ ] `claude --agent main-researcher` 能加载；
- [ ] Main 只能 spawn 固定 roles；
- [ ] specialist tool allowlists 能实际 resolve。

## Authority

- [ ] Deep Reader 看不到 Research mutation；
- [ ] Completion 看不到 Search/Retain；
- [ ] Blind Reader 看不到 evidence inspect/source；
- [ ] Brief-check Reader 看不到 Manuscript/Reader Surface bypass；
- [ ] Authoring 看不到 Research mutation；
- [ ] Integrity 看不到 broad search；
- [ ] Main 看不到 specialist submit tools；
- [ ] Main 无 Bash/Write/Edit；
- [ ] Hooks 不复制 Domain semantics。

## Concurrency / recovery

- [ ] pure source operations 不推进 `state_revision`；
- [ ] concurrent state writers 只产生合法 CAS conflict，不损坏 JSON；
- [ ] provider semaphore 有 fake-provider concurrency test；
- [ ] Deep Reader assignment/result 并发安全；
- [ ] identical result retry idempotent；
- [ ] different result retry conflict；
- [ ] Main 能 bounded list existing reading work；
- [ ] 会话恢复后可复用 completed reading result；
- [ ] max 4 concurrent Deep Reader policy 已进入 Main orchestration；
- [ ] Agent 503/rate-limit 不会导致 assignment 丢失。

## Delivery

- [ ] fixed role agents 与现有 role-scoped MCP façade 对齐；
- [ ] Fresh Blind Reader 与 Brief Check 是不同 fresh instance；
- [ ] input_digest freshness 保持；
- [ ] existing report-session lock/certification tests 不回退；
- [ ] Wiki builder 不拥有 Research authority。

## Docs

- [ ] root README 不再旧；
- [ ] Skill README/SKILL 与实际 agents/MCP config 一致；
- [ ] `RUNTIME_API.md` 有 production Host setup；
- [ ] Wiki guide authority 不重复；
- [ ] 没有文档宣称一个仓库里不存在的配置文件。

---

# 16. 执行与测试策略

优先运行 deterministic / fake-provider tests，不要为了验证架构消耗真实 DeepXiv 或真实 LLM quota。

如果当前 repo 没有正式 test harness，建立一个最小、可重复运行的方式，并在 README/RUNTIME_API 中写明。
测试至少可以在 Windows 和 POSIX 语义上安全；实际只有一个 OS 可运行时，确保 path/locking code 不硬编码当前 OS。

完成静态和 Runtime tests 后，再做 Claude Code host smoke：

```text
claude mcp list
claude mcp get literature_research
claude --agent main-researcher
```

如果 workspace approval 需要人工交互，明确停在“pending approval”并告诉用户下一步，不要绕过。

如果 DeepXiv token 不可用，不要伪造 external success；MCP server / agent config / fake-provider tests 仍应可完成。

---

# 17. 最后输出给我什么

执行完成后，不要只说“done”。给出：

1. **Architecture delta**：本次从什么状态变成什么状态；
2. **Files changed**：按 Host / Agent / Runtime / Test / Docs 分类；
3. **Exact role-tool matrix**：最终真实 allowlist；
4. **Reading recovery design**：新增 API、分页/上限、删除 scratch 后的行为；
5. **Concurrency result**：state CAS、provider semaphore、agent max concurrency 各自解决什么，不要混为一谈；
6. **Tests executed**：命令 + pass/fail；
7. **Manual checks remaining**：例如 MCP workspace approval；
8. **Known limitations**：明确还没解决什么；
9. **Next phase recommendation**：只有 Host Integration 通过 E2E 后，再讨论 Plugin packaging / distribution。

如果发现本文某项假设与当前分支代码冲突，以**当前代码 + 现行 Claude Code 官方行为 + 本文硬性架构不变量**为准，
说明冲突并做最小正确调整，不要为了逐字服从本文而制造第二套架构。
