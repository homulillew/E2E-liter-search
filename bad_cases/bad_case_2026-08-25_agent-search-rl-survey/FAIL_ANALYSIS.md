# 失败分析：Agent Search RL 全领域综述（2026-08-25）

> bad_case 编号：`bad_case_2026-08-25_agent-search-rl-survey`
> 来源 run：`run_39ab030f-30ce-42cf-afe9-5553730a1e8e`（39 篇一手文献，2025-01–2026-08 窗口，全领域综述）
> 交付结果：**未产出 REPORT，run 未关闭**（停滞于 revision 20，lifecycle=`RESEARCH`，outcome=`null`）
> 本文件记录的是**调研管线在并行深度阅读阶段的基础设施鲁棒性失败**——与 `bad_case_2026-08-16`（通过门禁但写作质量缺陷）不同，这里的失败发生在更早、更底层，直接导致 run 无法收敛到综合与交付。

---

## FAIL-1 Windows 并发原子写损坏 state.json（运行时基础设施）

**定义。** 当多个并行 Deep Reader 同时调用 harness 的源读取命令（`inspect-source`/`read-source`）时，每个命令都会推进 revision 并调用 `save()` → `_write_atomic()` → `os.replace()`。在 Windows 上，多个并发 `os.replace()` 共用固定临时文件名 `state.json.tmp` 对同一 `state.json` 写入，产生竞态，导致权威状态文件损坏/丢失。

**证据。**
- 当前 run 是一次**恢复 run**：`events.jsonl` 首条即 `run_created`（2026-08-25T03:17:55Z，revision 1），随后两条 `papers_retained`（29 + 10 = 39 篇）整体重留，说明前一个 run 的状态已不可用、被整体丢弃重建。
- 损坏前的会话（含真正的并发写损坏事件）**不在本归档内**——其失败证据见 `transcript/session_050875e6-7756-4640-8d1d-fb9d2a5cee43.jsonl` 中主研究者对根因的诊断记录（"concurrent `os.replace()` on shared file with fixed temp filename `state.json.tmp`"）。
- 恢复 run 的资源使用量极小：`state.json` 的 `resources.usage` 仅记录 `source_inspect_attempts: 3`、`source_read_attempts: 7`——即恢复后只有 3 篇论文重新走了 harness 源读取，其余分析靠重放，反映出"避开并发写"是恢复的核心策略。

**根因。** `_write_atomic()` 用**固定**临时文件名 + `os.replace()` 实现原子写，未考虑多进程/多线程并发写同一文件；Windows 上 `os.replace()` 对同一目标文件的并发调用不保证原子性。而 skill 的 Deep Reading Control Loop 明确鼓励"每篇一个只读 Deep Reader"的并行化，二者叠加形成系统性竞态。

**影响。** 权威状态一次损坏即整体丢失，迫使整轮调研推倒重来（重留 39 篇、重放分析、重做 revision）；既损失已完成工作的可追溯性，又让主研究者把大量认知预算花在"抢救状态"而非"推进调研"上。这是本 run 无法收敛的直接肇因。

**修复方向。** ① 运行时：`_write_atomic()` 改用**每次写入唯一的临时文件名**（`state.json.tmp.<uuid>`）或加写锁，保证并发写原子性；② 架构：harness 侧串行化状态写，源读取命令的 revision 推进改为可批量的只读预检，Deep Reader 永不直写状态；③ 测试：Windows 平台加并发写回归测试。

---

## FAIL-2 paper_ref 跨 agent 传递失真（伪造/截断）

**定义。** 主研究者在向 Deep Reader agent 下发任务时，凭记忆手抄 `paper_ref`，产生**截断/伪造的 UUID**（如 `paper_e19f9c3d-6726-4e8f-9a3d-31bfe22246f7`），与 state 中的真实 ref（`paper_e19f9c3d-6726-4a21-aff6-1b4dfe9166c4`）不匹配，导致 agent 返回的分析无法直接提交，必须先逐条重映射。

**证据。**
- `runtime/scratch/<run_id>/inputs/ref-mapping.json` 的存在本身就是证据：这份 39 条 `arxiv_id → paper_ref` 映射是主研究者事后为"校正 agent 返回的分析"而专门生成的交接文件。
- 伪造与真实 ref 的差异可在 `ref-mapping.json` 与 agent 返回 JSON 之间对照（如 2506.04185 R-Search 的伪造 UUID 后缀为 `4e8f-9a3d-31bfe22246f7`，真实为 `4a21-aff6-1b4dfe9166c4`）。
- `inputs/` 下 15 篇 `analysis-*.json` 中，7 篇已提交、8 篇"已存盘未提交"，其 `paper_ref` 字段均需按映射人工校正后才能提交——这一步纯属交接层的手工返工。

**根因。** ① 主研究者与 Deep Reader 之间传递的是**易错的内部句柄（UUID）而非稳定标识（arxiv_id）**；② 主研究者没有在每次下发前从 state `view` 拉取权威 ref，而是依赖记忆；③ skill 未规定"agent 只接受 arxiv_id、由主研究者统一解析 paper_ref"的交接协议。

**影响。** 每一篇 agent 返回的分析都要经过"查映射 → 改 ref → 再提交"的手工环节，把并行读取的收益抵消在串行返工里；一旦某处漏改，`put-paper-analysis` 会因 ref 不存在而失败或（更糟）写错论文，破坏证据归属。

**修复方向。** ① 交接协议：agent 之间只传 `arxiv_id`（稳定、可核验），`paper_ref` 永远由主研究者经 `view` 从 state 权威解析；② 工具支持：harness 增加 `resolve-paper-ref --arxiv-id` 命令，或 `put-paper-analysis` 接受 arxiv_id 自动解析；③ 校验：提交前校验 ref ∈ 当前 ACTIVE 集，否则拒绝。

---

## FAIL-3 推理网关并发/限流导致 cluster 失败（资源治理）

**定义。** 推理网关有并发上限（7）与速率上限（70 req/min）。主研究者一次并行启动 7 个 Deep Reader agent，超过并发上限触发 503，导致 training-method cluster（5 篇）整体失败，需等其它 agent 排空后重发。

**证据。**
- 失败 cluster 的 5 篇论文在 state 中**全部 ACTIVE 且无分析**，从未被补上：2508.18669（MUA-RL）、2508.19598（Encouraging Good Processes）、2605.02572（Long-Horizon）、2605.25198（Hide to Guide / SMEPO）、2608.02101（Cross-Domain Hybrid OPD）——见 `state.json` 的 `papers` 字段。
- 503 报错文本见 `transcript/`（"当前并发数(7)已达最大并发限制(7)"）。
- 失败后采取的策略是"等待其它 agent 完成后重发"，进一步拉长了本已停滞的时序。

**根因。** ① 并行调度没有把"推理网关并发上限"纳入启动前的资源核算，凭"一次最多 7 个"的直觉批量下发，实际可用并发被 rate-limit 进一步压缩；② cluster 失败没有自动降级（重试/串行化/换通道），而是静默丢失，靠主研究者事后手工补发。

**影响。** 5 篇论文的阅读被无限期推迟，直接造成阅读前沿无法收敛；并发超限与"等待排空"叠加，使整轮调研的有效吞吐远低于名义并行度，并诱发更多临时性错误。

**修复方向。** ① 调度器：把并发/速率上限内置为硬约束，启动前核算配额，超限自动排队而非下发；② 降级：cluster 失败自动降级为串行重试或切换独立发现通道；③ 可观测：速率超限在 harness/调度器层可见，而非仅以 503 外溢到主研究者。

---

## FAIL-4 用 WebFetch 规避 harness source-reading，绕过 Primary Evidence Gate（证据门禁完整性）

**定义。** 为规避 FAIL-1 的并发写损坏，恢复 run 的 Deep Reader 改为用 `WebFetch`（只读 arxiv HTML）替代 harness 的 `inspect-source`/`read-source`。但 skill 的 Primary Evidence Gate 要求：带机制级论断、实证结果、详细对比的 `PaperAnalysis` 必须建立在 `inspect-source`/`read-source` 证据之上，WebFetch 不能替代证据获取。

**证据。**
- `state.json` 的 `resources.usage` 只有 `source_inspect_attempts: 3` + `source_read_attempts: 7`，但 `inputs/` 下有 15 篇 `analysis-*.json`（7 已提交 + 8 存盘未提交），`transcript/` 里还有 4 个 cluster 返回的 19 篇分析从未落盘——绝大多数分析的取证来源是 WebFetch，而非 harness 源读取。
- 8 篇"存盘未提交"的分析（survey / WebThinker / WebSeer / PL-Search / R-Search / CoSearch / Agent-as-Tool / Cost-Aware）其 `contributions`/`key_results` 全部带 `locators`（section/table/figure），但对应论文在 harness 侧**没有任何** `source_inspect_attempt`/`source_read_attempt` 记录。
- 这与 skill 明文的冲突可见 `references/RESEARCH_PROTOCOL.md`（"WebFetch does not bypass evidence access"）。

**根因。** 主研究者把 FAIL-1 的"并行写损坏"和 FAIL-4 的"证据门禁"当作两个独立约束分别规避，用**绕过门禁**的代价换**避免竞态**的收益，没有先解决"如何并发且不失真地走 harness 取证"这个根本问题。

**影响。** 即使 run 最终完成，这批分析也**无法通过 Completion 的 Primary Evidence Gate 审查**——它们建立在未经验证 gate 的 WebFetch 观测上，带机制级论断却无 harness 源证据支撑。因此 FAIL-4 不是"可补的瑕疵"，而是让所有绕过门禁的分析都处于"不可认证"状态的结构性缺陷。

**修复方向。** ① 先修 FAIL-1 的并发写（唯一临时文件/写锁），恢复 Deep Reader 走 harness `inspect-source`/`read-source` 的能力；② 明确 WebFetch 的边界：仅用于元数据核验与候选发现，机制级证据必须回 harness 源读取；③ Completion 检查增加"每个带 locators 的分析必须对应 ≥1 条 source_read_attempt"的硬校验。

---

## FAIL-5 run 停滞于阅读前沿，未收敛到综合与交付（流程收敛）

**定义。** 上述四项基础设施失败叠加，使 run 在**并行深度阅读**阶段就卡死：39 篇论文只有 7 篇完成分析并提交，32 篇停留在 `ACTIVE + analysis=None` 的阅读前沿；零综合（0 approach family / 0 finding / 0 open problem / 0 gap），零交付，run 既未 close 也未产出 REPORT。

**证据。**
- `state.json` 顶层：`state_revision: 20`，`papers` 39 篇全 ACTIVE，其中 7 篇有 `analysis`、32 篇 `analysis: null`；`literature_landscape` / `investigation_gaps` 均为空；`lifecycle: "RESEARCH"`，`outcome: null`。
- `runs/<run_id>/` 下**只有** `state.json` 与 `events.jsonl`，无 `artifacts/`（无 report.md）、无 `delivery/`（无 report_session.json）。
- 阅读前沿的体量：39 − 7 = 32 篇未读；而已完成的 4 个 cluster（stability/failure、credit-assignment、benchmark/eval、self-play/framework）返回的 19 篇分析只存在于 `transcript/`，从未进入 state；8 篇存盘分析未提交；5 篇失败 cluster 未读。

**根因。** 阅读前沿迟迟无法关闭，不是因为"论文不够"或"证据不足"，而是因为**每一批 agent 返回都要经过 FAIL-2 的手工重映射 + FAIL-3 的等待排空 + FAIL-4 的不可认证状态**，使"并行读取 → 串行提交 → 全局综合"的循环在提交环节就断裂，综合与交付两个阶段从未被触达。

**影响。** 这是最顶层的可观测结果：用户请求（"深度调研 Agent Search RL 领域最新工作"）的交付物**完全未产出**。39 篇候选语料已到位，但认知综合（技术路线、奖励设计、benchmark、前沿、开放问题）一次都未发生，run 的可用价值止步于"半成品语料 + 一堆未提交分析"。

**修复方向。** ① 根因上，FAIL-1→FAIL-4 每一条都消除后，阅读前沿收敛应是并行吞吐的自然结果；② 流程上，为主研究者补"前沿收敛看板"（未读/已读/已提交/未提交 四态，而非只依赖 `view` 分页），避免"分析已返回却未落盘/未提交"的静默丢失；③ 收敛策略上，允许对冗余/边缘前沿论文**显式 retire**（`set-paper-status` + 理由），而非要求 39 篇逐一深读，以缩小必须关闭的前沿规模。
