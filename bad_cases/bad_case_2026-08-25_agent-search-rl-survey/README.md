# bad_case_2026-08-25_agent-search-rl-survey

**未完成、未交付**的调研运行样本：2025–2026 Agent Search RL 全领域综述（39 篇一手文献，revision 20 时停滞于阅读前沿）。本包归档该次调研的完整 runtime（权威状态 + 事件日志 + 全部工作文件）与**完整对话转写**，并附带 5 条基于真实证据的失败分析——全部落在**调研管线的基础设施鲁棒性**层面，而非写作质量层面。

## 一句话定位

与 `bad_case_2026-08-16_agent-search-rl-credit-assignment`（"通过门禁但写作质量缺陷"）不同，本 case 的失败发生得更早：**调研管线在并行深度阅读阶段遭遇三项基础设施故障——Windows 并发原子写损坏权威状态、paper_ref 跨 agent 传递失真、推理网关并发限流——并因"用 WebFetch 替代 harness source-reading"的临时规避方案而绕过 Primary Evidence Gate；最终 run 停滞在 revision 20：32/39 篇未读、零综合、零交付**。这是本 case 的存档价值。

## 包结构

```
bad_case_2026-08-25_agent-search-rl-survey/
├── README.md              # 本文件：来源、结构、复现
├── FAIL_ANALYSIS.md       # 5 条失败分析（定义/证据/根因/影响/修复方向）
├── runtime/               # 完整 run 快照（只读归档，非权威）
│   ├── runs/run_39ab030f-30ce-42cf-afe9-5553730a1e8e/
│   │   ├── state.json             # 权威 Research State（104KB，revision 20，39 篇论文全部 ACTIVE）
│   │   └── events.jsonl           # 事件审计日志（20 个 revision：1 create + 2 retain + 7 mutation + 3 inspect + 7 read）
│   └── scratch/run_39ab030f-30ce-42cf-afe9-5553730a1e8e/   # 工作区（可弃）
│       ├── inputs/                # 15 篇 PaperAnalysis + retain 输入 + ref-mapping + view 输入
│       └── captures/              # 3 篇 harness 直读捕获 + view 快照
└── transcript/                    # 本次完整对话转写（本 case 独有）
    └── session_050875e6-7756-4640-8d1d-fb9d2a5cee43.jsonl   # 843 行 / 3.0MB
```

## 来源 run

| 项 | 值 |
|---|---|
| run_id | `run_39ab030f-30ce-42cf-afe9-5553730a1e8e` |
| 调研请求 | 「帮我深度调研一下 Agent Search RL 领域最新工作」 |
| 交付物 | 中文技术路线综述（REPORT）——**未产出** |
| 语料 | 39 篇一手文献（arXiv 2025-01 ~ 2026-08），全部 ACTIVE |
| 停滞点 | revision 20：7/39 已分析（已提交），32/39 未读，0 approach family / 0 finding / 0 open problem / 0 gap |
| lifecycle / outcome | `RESEARCH` / `null`（未 close，未 delivery） |

## 失败概览（详见 FAIL_ANALYSIS.md）

| # | 失败 | 层级 |
|---|---|---|
| FAIL-1 | Windows 并发原子写损坏 state.json | 运行时基础设施 |
| FAIL-2 | paper_ref 跨 agent 传递失真（伪造/截断） | 主研究者与 Deep Reader 的交接 |
| FAIL-3 | 推理网关并发/限流导致 cluster 失败 | 资源治理 |
| FAIL-4 | 用 WebFetch 规避 harness source-reading，绕过 Primary Evidence Gate | 证据门禁完整性 |
| FAIL-5 | run 停滞于阅读前沿，未收敛到综合与交付 | 流程收敛 |

## 如何复现 / 如何复用

**复现停滞点**（在装了 skill 的仓库内，任选新 workspace）：

```bash
python .claude/skills/literature-research/scripts/harness.py --workspace /tmp/repro-ws doctor
# 用归档的输入重放：retain-batch-1.json → retain-batch-2-frontier.json（39 篇）
# 再按 events.jsonl 的 7 条 research_mutation 重放已提交分析，即可抵达 revision 20
```

完整命令序列以 `runtime/runs/<run_id>/events.jsonl` 为权威。注意：本 run 是**恢复 run**——损坏前会话（含真正的并发写损坏事件）已丢弃，未归档；其失败证据见本对话转写 `transcript/` 与 FAIL-1 的说明。

**复用失败分析**：直接读 `FAIL_ANALYSIS.md`。五条 FAIL 已给出各自的证据（精确到 state.json / events.jsonl / ref-mapping.json / 转写的行位与字段）、根因（运行时 / 交接 / 资源 / 门禁 / 收敛五层归因）、修复方向，可直接转化为：

- 运行时修订（`_write_atomic` 使用 per-write 唯一临时文件名 + 文件锁，或串行化状态写）；
- 交接协议修订（agent 间只传 arxiv_id，由主研究者统一解析 paper_ref；禁止跨 agent 手抄 UUID）；
- 资源治理修订（并发上限内置进 Deep Reader 调度器，cluster 失败自动降级而非丢失）；
- 门禁修订（source-reading 取证强制走 harness，WebFetch 仅作元数据核验，不得替代 inspect/read-source）。

## 边界与注意

- `runtime/` 是**只读归档快照**：其中的 state.json/events.jsonl 属于**未关闭** run 的进行中状态，不可作为新 run 的输入或权威。
- 本 run **没有** `artifacts/` 与 `delivery/` 目录（未产出报告、未认证、未发布）——这与 `bad_case_2026-08-16` 含 `report.md` + `report_session.json` 的已关闭 run 形成对比。
- `transcript/` 是本次完整对话转写，包含 4 个已完成 Deep Reader cluster 返回、但**从未落盘**的 19 篇 PaperAnalysis（仅存在于对话转写中）。
- 已提交的 7 篇分析中，仅 3 篇（R1-Searcher / ReSearch / Empirical Study）在**当前 run** 内经 harness `inspect-source`/`read-source` 重新取证；其余 4 篇（DeepResearcher / Search-R1 / PRIME / RL Foundations）为损坏前会话的分析重放。
- `runtime/scratch/` 依设计是可弃工作区，删除不影响归档意义（分析与 review 的证据已固化在 FAIL_ANALYSIS.md 中）。
