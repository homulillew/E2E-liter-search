# 下一阶段执行提示词：MCP Host Integration 收口（本地离线版）

> 目标分支：`mcp`
>
> 本提示词面向**本地 Claude Code 环境**。该环境不能依赖 `WebSearch`、`WebFetch`，也不应访问在线 Claude Code 文档。
> 执行前先检查当前分支与 HEAD；如果已有新提交，不要 reset、force checkout 或覆盖用户工作，先阅读新 diff 后适配。

## 你的任务

继续完成 `literature-research` 的 **Claude Code Host Integration**。

当前 Python Runtime / MCP adapter 已经完成了主要底层重构，包括：

- role-scoped Research / Deep Reader / Completion / Delivery / Wiki MCP tools；
- `ReadingAssignment` / `DeepReadResult`；
- 独立 operational usage accounting；
- per-run state lock、unique temp file 与 semantic revision CAS；
- provider-side concurrency semaphore；
- role-scoped Delivery capability façade、input digest、report-session locking 与 certified publication boundary；
- CLI 与 MCP 共享同一个 Runtime kernel。

**不要重写这些已经成立的边界。**

本阶段重点是把已经存在的 Runtime capability model 真正接到 Claude Code 的 project-scoped MCP、first-class Agents、最小 guardrails 与 regression tests 上，并补齐并行阅读恢复/调度仍未闭环的部分。

---

# 0. 离线执行硬约束

本任务必须可在本地离线 Host 环境完成。

## 禁止

执行本提示词期间：

- 不要调用或依赖 `WebSearch`；
- 不要调用或依赖 `WebFetch`；
- 不要访问 `code.claude.com`；
- 不要访问 GitHub Docs、Anthropic Docs 或其他远程文档；
- 不要因为某个 Claude Code 配置字段不确定而反复尝试 URL；
- 不要请求类似 `code.claude.com/docs/en/sub-agents.md`、`sub-agetns.md` 等远程路径；
- 不要通过 `curl`、`wget`、Python HTTP client、浏览器或自写脚本绕过以上限制；
- 不要把远程文档可达性作为测试或验收条件。

## Claude Code Host 能力如何确认

如果需要判断本机 Claude Code 支持什么，只允许按以下优先级：

1. 当前仓库中已存在且实际工作的配置；
2. 当前进程真实可见的 tool inventory；
3. 本机 `claude --help`、相关子命令 `--help`、本机版本输出；
4. 通过最小本地配置 + deterministic smoke test 验证；
5. 如果仍无法确认，选择**最保守、最少依赖**的实现，并在最终报告中注明，不要联网查文档。

不得根据记忆猜测一个 Claude Code 私有字段后反复试错网络 URL。

---

# 1. 开工前必须阅读

先阅读并理解当前实现：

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

# 2. 本阶段目标架构

完成后生产路径应真实变成：

```text
Claude Code main thread
└── main-researcher
    │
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

                    ↓ local stdio MCP

literature_research MCP server
                    ↓
          existing Python Runtime
                    ↓
Capabilities / State / Reading Work / Delivery / Wiki
```

本地生产路径**不包含 WebSearch / WebFetch**。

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

# 3. 硬性不变量

1. 不新增 Research lifecycle state。保持：
   `RESEARCH → COMPLETION_CHECK → DELIVERY → CLOSED`。
2. 不把 Research outer loop Python FSM 化。
3. 不新增 persisted ReadingTask queue / AgentState / Batch Domain。
4. 只有 semantic mutation 推进 `state_revision`。
5. Deep Reader 永远不能直接写 Research State。
6. Completion Checker 不能 search / retain / mutate Research。
7. Delivery specialist 不能创建新的 Research semantics。
8. Fresh Reader 两阶段必须是不同 fresh Agent。
9. Integrity Reviewer 不得执行 broad discovery。
10. CLI 继续保留，MCP/CLI 共用同一 Runtime kernel。
11. Production MCP 不恢复 generic Delivery compatibility tools。
12. 不直接编辑 `state.json`、`usage.json`、reading work、`report_session.json` 或 artifact。
13. deterministic validation 不迁回 prompt/hook。
14. 本阶段先不迁 Plugin；先完成 project-scoped `.claude/` + `.mcp.json` E2E。
15. fixed Agents 第一版统一 `model: inherit`，先验证权限和正确性。
16. 本地研究发现以 `research_search_papers` / DeepXiv 为主；不存在 native Web counter-search 硬门槛。

---

# 4. 当前未闭环问题

## GAP-A：README/SKILL 已声明 project MCP + agents，但仓库配置未完全落地

提交并验证真实存在的：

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
```

所有 README / SKILL 中提到的生产入口必须与真实文件一致。

## GAP-B：逻辑 Role 必须变成 capability-isolated first-class Agent

不要只靠 prompt 写“不要调用某工具”。

每个 specialist 必须只拿到自己的 MCP allowlist。

建议权限边界：

### main-researcher

允许：

```text
research_*
orchestrator_run_status
必要的 delivery_orchestrator_* 路由工具
Agent，只能派发固定 specialist roles
Read（仅当本机 agent 配置需要读取本地 role/reference 文档时）
```

禁止：

```text
WebSearch
WebFetch
Bash
Write
Edit
specialist-only submit tools
```

如果本机 Claude Code 的 agent allowlist 语法无法表达“Agent 只能派发某几个 type”，不要联网查文档。
用本机可验证的最窄能力配置；其余限制由 main prompt + deterministic tests/guardrails 补充，并在报告中说明。

### deep-reader

只允许：

```text
reader_get_assignment
reader_inspect_source
reader_read_source
reader_submit_result
```

不允许通用 filesystem、shell、Web、Research mutation、Completion、Delivery、Wiki tools。

### completion-checker

只允许：

```text
completion_view
completion_inspect
completion_read_source
completion_submit
```

### report-constructor

只允许 `constructor_*`。

### report-author

只允许 `authoring_*`。

### report-reader-blind

只允许 `blind_reader_get_input` + `blind_reader_submit`。

### report-reader-brief-check

只允许 `brief_check_get_input` + `brief_check_submit`。

### integrity-reviewer

只允许 `integrity_*`。

### wiki-builder

只允许 `wiki_*`。

不要给 specialist `Bash/Write/Edit/WebSearch/WebFetch`。

## GAP-C：Reading Work 仍缺会话恢复 discovery API

当前 Main 只有已知 `assignment_ref` 时才能读取结果。会话丢失后可能产生 orphaned reading work。

补一个 bounded read-only operational API，例如：

```text
research_list_reading_work
```

要求：

- 输入至少含 `run_id`；
- bounded/paginated；
- 返回 `assignment_ref / paper_ref / basis_revision / focus / result_exists / result_digest(optional)`；
- 默认不返回完整 result；
- 完整结果继续通过 `research_get_reading_result`；
- 不推进 `state_revision`；
- 不写入 ResearchRun；
- scratch 缺失时返回空，Main 可从 Reading Frontier 重建；
- 不新增 queue/FSM。

Resume 时：

```text
orchestrator_run_status
→ research_view
→ research_list_reading_work
→ 复用仍有效的 pending/completed assignment
→ 必要时重新派发
```

## GAP-D：LLM 子代理并发与 provider concurrency 不是一回事

现有 `BoundedSemaphore` 只保护 provider call，不能限制 Claude subagent 数量。

本阶段不造 Agent scheduler Domain。

Host orchestration policy：

- 同时 active `deep-reader` 最多 4 个；
- reading wave 可大于 4，但分小批 dispatch；
- overloaded/rate-limit/503 时保留 assignment；
- active readers 收敛后，以更小并发重试；
- 不把 `LITERATURE_RESEARCH_PROVIDER_CONCURRENCY` 当 LLM agent concurrency；
- 不把该调度状态写进 Research State。

如果本机 Claude Code 有可验证的本地 concurrency 配置，可以使用；若无法通过本机 help/config/smoke test确认，就只执行上述 orchestration policy，不联网查官方文档。

## GAP-E：Doctor 还不能证明 Host Integration 真的存在

增加 deterministic Host check，验证：

```text
.mcp.json 存在
stdio launcher 路径存在
agent files 存在
agent tool allowlist 与 MCP tool inventory 对齐
main 不拥有 specialist submit tools
specialist 不拥有越权工具
```

可以扩展 doctor 增加 `--project-dir`，或新增小型 host validation script。

要求：

- standalone Skill 的 Runtime doctor 仍能独立使用；
- project integration check fail closed；
- 不依赖互联网；
- 不自动批准 workspace trust/MCP trust。

## GAP-F：文档漂移

收口 root README、Skill README、SKILL、RESEARCH_PROTOCOL、RUNTIME_API：

- 本地 production path 只有 DeepXiv/MCP discovery；
- 删除“必须执行 native Web frontier counter-search”之类硬要求；
- 删除把 WebSearch/WebFetch 当必备 Agent capability 的描述；
- 不再声明本地环境不存在的工具；
- 如果保留“未来可选 external discovery channel”概念，必须写成 optional extension，而不是 Completion gate；
- canonical Wiki guide 只保留一个明确位置；
- 实际 agent/tool 名称与文档完全一致。

---

# 5. `.mcp.json`

在 repository root 提交 project-scoped `.mcp.json`：

```text
server name = literature_research
transport = local stdio
entrypoint = .claude/skills/literature-research/scripts/mcp_server.py
workspace = <project>/workspace
```

要求：

- 不写 DeepXiv token；
- 不写用户绝对路径；
- 尽量使用 project-relative resolution / `CLAUDE_PROJECT_DIR`；
- Windows + POSIX 都要考虑；
- 优先复用 `mcp_server.py` 已有 venv re-exec；
- 如需 launcher，只做 interpreter/path resolution，不承载业务逻辑；
- MCP server 必须是本地 stdio，不引入远程服务依赖。

不要为了确认 `.mcp.json` 格式去访问在线文档。使用本机 Claude Code 的 config parsing/smoke test 验证。

---

# 6. Research discovery：本地版规则

原先基于 native Web counter-recall 的策略在此环境中不可用。

因此当前生产策略改为：

```text
DeepXiv broad discovery
→ terminology / mechanism expansion
→ route-specific search
→ explicit recent date-window search
→ pagination / novelty reassessment
→ retained Primary Source inspect/read
→ synthesis
→ gap-driven follow-up
```

对于 latest/current/recent/SOTA 请求：

- 必须通过 `research_search_papers` 使用明确 `date_from/date_to`；
- 从最近结果中提取真实方法名、算法名、benchmark、作者/术语，再进行扩展搜索；
- 需要时分页并评估新增 paper identity / route novelty / date novelty；
- 不得因为没有 WebSearch 就伪造“独立 Web recall 已完成”；
- Completion 不得把不存在的 Web channel 作为硬性 PASS 条件；
- 如果 DeepXiv provider coverage 明显不足，持久化一个**研究覆盖限制/Gap**，明确说明可用 discovery provider 的边界，而不是无限重试网络工具。

WebSearch/WebFetch 未来可以作为 optional host extension，但不是本阶段实现、测试或 Completion 所依赖的能力。

---

# 7. 针对旧 bad case 的 regression

针对：

```text
bad_cases/bad_case_2026-08-25_agent-search-rl-survey
```

至少覆盖：

### FAIL-1 Windows state write race

验证：

- per-run file lock；
- unique same-directory temp file；
- concurrent save 不损坏 JSON；
- stale semantic writer 得到 revision conflict。

### FAIL-2 paper_ref handoff distortion

验证：

- Main 创建 assignment 时 Runtime 绑定真实 paper_ref；
- Deep Reader 只拿 `assignment_ref`；
- Reader 不能提交到另一篇 paper；
- Main 不需要手抄 UUID。

### FAIL-3 agent concurrency overload

验证 policy：

- main instructions 明确最多 4 active deep-reader；
- failed assignment 可复用，不自动丢弃；
- retry 不要求创建新 Research State entity。

### FAIL-4 绕过 Primary Evidence Gate

在本地环境没有 WebFetch 后，权限面应更简单：

- Deep Reader 只能通过 `reader_inspect_source/reader_read_source` 取一手内容；
- specialist 无通用 Web/文件读取逃逸路径；
- Main 不能把搜索 metadata 当 mechanism-level evidence；
- paper-local locators + Completion/Integrity 继续承担 semantic grounding 判断。

### FAIL-5 reading frontier 不收敛

验证：

- assignment/result 可恢复；
- Main 能列出已有 reading work；
- completed result 能重新获取并进入 serial global synthesis；
- 未分析 ACTIVE paper 仍阻止 Completion。

---

# 8. MCP / Agent contract tests

增加 deterministic tests，至少验证：

1. MCP tool inventory 中 production tools 与预期一致；
2. 每个 agent allowlist 中的 MCP tool 都真实存在；
3. specialist agent 没有越权 tool；
4. Main 没有 specialist submit tool；
5. `.mcp.json` entrypoint 存在；
6. source-result size limit 仍生效；
7. role façade 与 lifecycle gate 仍 fail closed；
8. CLI/MCP 都调用同一个 Runtime；
9. tests 不访问互联网；
10. docs 不再把 WebSearch/WebFetch 作为当前本地 production requirement。

尽量让这些检查可以在 CI/offline local 环境运行。

---

# 9. Hooks / guardrails

Hook 只负责横切 guardrail，不承载 Domain semantics。

如果本机 Claude Code 的 hook 格式已经可以通过当前安装或已有项目配置确认，则可以添加最小 guardrail，例如：

- 阻止直接写 Runtime-owned files；
- 阻止 production Agent 通过 shell 绕过 MCP；
- 做轻量 observability。

如果 hook schema 无法在本地可靠确认：

- 不要联网查文档；
- 不要猜配置；
- 先依靠 Agent tool allowlist + Python Runtime authority；
- 把 hook 标记为后续可选增强，不阻塞本阶段完成。

正确优先级：

```text
Agent allowlist
∩ Runtime Capability
∩ Lifecycle
∩ Domain Validation
∩ CAS/locks
```

Hook 不是主要 security boundary。

---

# 10. 不要做的事情

本阶段不要：

- Plugin packaging；
- 新 Research FSM；
- 新 Scheduler Domain；
- persisted AgentState；
- persisted reading queue；
- 用 Hook 复制 lifecycle/revision validation；
- 删除 CLI；
- 给 Deep Reader 通用 Bash/Read/Web 权限；
- 创建远程 MCP server；
- 为了“跨平台”引入重量级框架；
- 把所有 Python public function 暴露成 MCP；
- 把 search/source operational action 重新变成 semantic revision；
- 用 paper count/search count 作为 Completion 条件；
- 访问 `code.claude.com` 或其他在线 docs；
- 因为 WebSearch/WebFetch 不存在而卡住任务。

---

# 11. 验收标准

完成前逐项证明：

```text
[ ] root .mcp.json 真实存在且本机可解析/启动
[ ] literature_research stdio MCP 能本地启动
[ ] main-researcher agent 真实存在
[ ] 8 个 specialist agents 真实存在
[ ] 各 Agent tool allowlist 与 MCP inventory 对齐
[ ] specialist 无 WebSearch/WebFetch/Bash/Write/Edit
[ ] deep-reader 只能处理 assignment-bound paper
[ ] Main 可以 bounded list/recover reading work
[ ] semantic state_revision 不因 search/read/assignment/result 推进
[ ] provider concurrency 与 LLM-agent concurrency policy 明确分离
[ ] max 4 active deep-reader policy 写入 Main/Skill orchestration
[ ] Completion 仍 fresh、隔离、不可 search/mutate
[ ] Fresh Reader 两阶段使用不同 fresh role
[ ] Delivery input digest / report-session locking 未被削弱
[ ] Windows concurrent persistence regression 通过
[ ] old bad-case recovery regressions 通过
[ ] CLI compatibility 通过
[ ] Host Doctor/validation 通过
[ ] root README / Skill README / SKILL / Protocol / Runtime API 无明显漂移
[ ] 当前本地生产流程不依赖 WebSearch/WebFetch
[ ] tests 与执行过程不访问在线 Claude Code 文档
```

如果某个 Claude Code Host 配置能力因本机版本无法可靠验证：

1. 不联网查；
2. 使用最窄、可运行的保守配置；
3. 不降低 Python Runtime authority；
4. 在最终报告中明确“已验证”和“未验证”的边界。

---

# 12. 实施顺序

建议按以下顺序：

```text
A. 重新审计当前 mcp branch
B. 补 ReadingWork list/recovery API + tests
C. 建 root .mcp.json + cross-platform local stdio startup
D. 建 first-class agents + exact tool allowlists
E. 加 MCP inventory / agent contract tests
F. 加 Host Doctor/validation
G. 收口本地 discovery semantics（移除 WebSearch/WebFetch 硬依赖）
H. 最小 guardrails（仅在本机 schema 可验证时）
I. bad-case regression
J. docs 收口
K. 最终 offline smoke / E2E
```

不要先大改 SKILL 再补 Runtime。先让 capability 与 Host config 成为真实可执行事实，再让文档描述事实。

---

# 13. 最终输出要求

完成代码后，不要只说“已完成”。最终给出：

```text
1. 架构变化摘要
2. 新增/修改文件清单
3. Agent → tool allowlist 矩阵
4. MCP production tool inventory
5. Reading recovery 设计
6. 并发设计：semantic CAS / operational locks / provider semaphore / agent policy
7. 本地 discovery 策略与 WebSearch/WebFetch 移除说明
8. 旧 bad case 每个 FAIL 如何被覆盖
9. 执行过的测试/命令与结果
10. 本机 Claude Code Host 实际验证结果
11. 仍未完成或无法在本机验证的事项
12. git diff --stat
```

如果测试失败，继续修到能够解释清楚；不要把明显可修的失败留给用户。

本阶段结束时，系统应该从：

> Runtime 已经 MCP/role-aware，但 Claude Code host integration 仍部分停留在文档层

推进为：

> **一个完全本地、project-scoped、MCP-first、role-isolated、可恢复的 Claude Code Literature Research Harness；其 Research/Delivery authority 由 Python Runtime 强制，Claude Code Agents 只持有精确 capability，并且整个生产路径不依赖 WebSearch、WebFetch 或在线 Claude Code 文档。**
