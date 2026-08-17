# bad_case_2026-08-16_agent-search-rl-credit-assignment

**通过门禁但存在系统性写作质量缺陷**的调研交付样本：2025–2026 Agent Search RL 信用分配综述（28 篇一手文献，四路线）。本包归档该次调研的完整 runtime（权威状态 + 事件日志 + 认证产物 + 全部工作文件），并附带 6 条基于真实证据的失败分析。

## 一句话定位

门禁（Reader PASS × 2、Integrity PASS、6 轮修复）证明该交付**事实正确、可复述、可核验**；但标题树、母语表达、心智模型先行、数学排版、数字呈现、导航可达六方面未达写作质量目标——**六项失败全部落在"门禁标准"与"写作质量"之间的真空区**。这是本 case 的存档价值。

## 包结构

```
bad_case_2026-08-16_agent-search-rl-credit-assignment/
├── README.md              # 本文件：来源、结构、复现
├── FAIL_ANALYSIS.md       # 6 条失败分析（定义/证据/根因/影响/修复方向）
└── runtime/               # 完整 run 快照（只读归档，非权威）
    ├── runs/run_9128a4e6-80b8-4251-a51e-1c771c462422/
    │   ├── state.json             # 权威 Research State（200KB，含 28 论文/8 族/6 finding/4 open problem）
    │   ├── events.jsonl           # 全量事件审计日志（66KB，187 个 revision）
    │   ├── artifacts/
    │   │   ├── report.md          # 认证报告正文（content_sha256 f50ce810…）
    │   │   └── report.meta.json   # 报告元数据/版本
    │   └── delivery/
    │       ├── report_session.json   # 认证操作序列（BRIEF_ACCEPTED→…→published→closed）
    │       └── rendered_report.md    # 渲染后报告（含 `[n]` 引用编号）
    └── scratch/run_9128a4e6-80b8-4251-a51e-1c771c462422/   # 工作区（可弃）
        ├── inputs/                # 28 篇 PaperAnalysis + brief/manuscript 各版本 + 6 轮 review + 8 family + 6 finding + 4 openproblem + retain 输入
        └── captures/              # read-source 方法/实验捕获 + 6 版 reader_preview + completion 视图
```

## 来源 run

| 项 | 值 |
|---|---|
| run_id | `run_9128a4e6-80b8-4251-a51e-1c771c462422` |
| 调研请求 | 「帮我深度调研一下 Agent Search RL 中信用分配最新研究，要求 2025-2026 年的」 |
| 交付物 | 中文技术综述《信用分配的前沿：2025–2026 Agent Search RL 技术路线综述》 |
| 语料 | 28 篇一手文献（arXiv 2025-01 ~ 2026-08），四条路线 / 8 个 approach family / 6 finding / 4 open problem |
| 交付链 | Brief v3 → Manuscript v6 → Blind review 冻结 v6 → Reader PASS（2 个全新实例，0 blockers）→ Integrity PASS → render → publish → validate → close-run（revision 187） |
| 认证报告 | `runtime/runs/<run_id>/artifacts/report.md`，content_sha256 `f50ce81008c66270dc8cf730b299a2b5c44fa260c9f950475fde421bea259213` |

## Skill 版本

- 运行时的 skill 目录：`.claude/skills/literature-research`（本次运行期间含 2 处运行时修复：References 作者回填、`{{cite:xx}}` 映射校验）
- 仓库 commit：`022443c`（分支 `agent-search-rl-credit-survey`，origin `homulillew/E2E-liter-search`）
- 注意：commit 022443c 是**修复后**的版本；run 的权威状态（state.json/events.jsonl）记录的是运行时实际行为，两者不一致处以 run 状态为准。

## 如何复现 / 如何复用

**复现交付链**（在装了 skill 的仓库内，任选新 workspace）：

```bash
# 1) 环境自检
python .claude/skills/literature-research/scripts/harness.py --workspace /tmp/repro-ws doctor
# 2) 用归档的输入重建各阶段（inputs/ 下保留全部 --input 文件与 revision 顺序）
#    brief.json → put-report-brief → … → close-run，完整命令见 events.jsonl
```

完整命令序列以 `runtime/runs/<run_id>/events.jsonl` 为权威：每条 command 事件含 args + revision，可逐条重放。重放是**重建**而非校验——state.json 已是最终权威，不必也不应重放验证。

**复用失败分析**：直接读 `FAIL_ANALYSIS.md`。六条 FAIL 已给出各自的证据（精确到 report.md 原文/行位）、根因（管线/指南/门禁三层归因）、修复方向（构造阶段/写作阶段/校验阶段），可直接转化为：
- 写作指南修订（术语表约束、符号表、数学语法、数字-表格分流、标题树规则）；
- 渲染器修订（KaTeX 数学渲染、References/正文链接与锚点）；
- Reader 门禁新增"盲读质量"维度（标题树同构、母语自然度、先行样例、导航可达）。

## 边界与注意

- `runtime/` 是**只读归档快照**：其中的 state.json/events.jsonl 属于已关闭 run 的历史记录，不可作为新 run 的输入或权威。
- `runtime/scratch/` 依设计是可弃工作区，删除不影响归档意义（分析与 review 的证据已固化在 FAIL_ANALYSIS.md 中）。
- 本包不包含研究之外的过程性内容（如 Web 检索原始输出）；需要每篇论文的证据捕获可查 `runtime/scratch/<run_id>/captures/`。
