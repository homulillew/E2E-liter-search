# literature-research

`literature-research` 是一个面向 Claude Code 的深度学术调研 Skill。

它可以从一个开放研究问题出发，持续搜索、筛选和阅读论文，整理主要技术路线、研究结论、证据边界和开放问题，最终生成带可核查引用的技术调研报告。

研究过程会保存为结构化 Research State，因此可以跨 Claude Code 会话继续。完成后的研究还可以发布为本地 Wiki，供后续任务检索和复用。

## 架构

```text
            Claude Code
       research decisions
               │
               ▼
         Python Harness
    persistence · validation
               │
               ▼
          Research State
               │
        ┌──────┴──────┐
        ▼             ▼
      Report       Local Wiki
```

Claude Code 负责需要语义判断的工作，例如搜索策略、论文筛选、论文阅读、技术路线划分和跨论文综合。

Python Harness 负责生命周期、状态修订、稳定引用、来源记录、持久化和交付校验。

Research State 保存已经形成的研究认知，并驱动后续搜索和阅读。

## 自适应研究

研究过程根据当前状态持续推进：

```text
查看 Research State
        ↓
决定下一步问题
        ↓
搜索 / 阅读论文
        ↓
跨论文综合
        ↓
更新 Research State
        ↓
重新评估
        ↺
```

搜索、阅读和综合会交替进行。

研究初期通常先建立领域地图，识别主要技术路线、代表工作和近期进展。随着新论文进入研究，Claude Code 会根据新的证据调整搜索和阅读方向。

系统不使用固定论文数量、搜索次数或阅读轮数作为完成条件。

## 论文发现与阅读

DeepXiv 提供主要的学术语义检索，也是本地生产路径中唯一的发现渠道。

对于最新论文、快速变化的研究方向，研究会通过明确的时间窗口查询和术语扩展
在 DeepXiv 内部完成召回检查；DeepXiv 无法覆盖的材料性缺口会以 provider-coverage
Gap 显式记录。原生 Web 工具不属于本地生产路径，未来只作为可选扩展，永远不会成为
Completion 的前置条件。

```text
DeepXiv
→ 学术论文发现（含时间窗口与术语扩展召回检查）

Provider Coverage Gap
→ DeepXiv 无法覆盖的材料性缺口显式记录

论文原文
→ 技术结论确认
```

搜索结果和摘要用于发现候选论文。

涉及方法机制、实验结果、Ablation、局限和定量比较时，研究会继续读取论文原文。

对于保留的论文，可以通过：

```text
inspect-source
read-source
```

读取 Method、Experiments、Appendix 等相关内容。

论文分析会记录核心方法、实验结果、局限，以及对应的原文位置。

## Research State

每个 Research Run 会逐步积累：

```text
ResearchRun
├── ResearchContract
├── Papers
│   └── PaperAnalysis
├── ApproachFamilies
├── LandscapeFindings
├── OpenProblems
├── InvestigationGaps
├── CompletionChecks
└── DeliveryBasis
```

其中：

* `ResearchContract` 定义研究目标、范围和需要回答的问题；
* `PaperAnalysis` 保存单篇论文的技术理解；
* `ApproachFamily` 描述具有共同机制的技术路线；
* `LandscapeFinding` 保存跨论文研究结论；
* `OpenProblem` 记录文献中仍未解决的问题；
* `InvestigationGap` 记录当前 Research Run 还需要调查的问题。

聊天记录、搜索结果和临时草稿不会作为长期研究状态。

## 并行阅读与统一综合

多篇论文可以并行阅读。

```text
Paper A ─┐
Paper B ─┼─ Deep Read
Paper C ─┘
            ↓
      Main Researcher
            ↓
       Global Synthesis
            ↓
       Research State
```

每个 Deep Reader 只处理自己的论文。

技术路线、跨论文 Finding 和 OpenProblem 由 Main Researcher 统一综合并写入 Research State。

被正式纳入研究的论文最终需要完成分析，或者记录退出当前研究的原因。

## Completion Check

当 Researcher 判断当前研究已经覆盖 Research Contract 时，可以请求独立 Completion Check。

结果有三种：

```text
PASS
CONTINUE
UNCERTAIN
```

Completion Checker 主要检查：

* Research Contract 是否得到覆盖；
* 主要技术路线是否有足够证据；
* 关键论文是否已经读取必要的原文内容；
* 跨论文结论是否有可靠来源；
* 重要冲突、局限和近期工作是否得到处理；
* 是否还有影响最终交付的研究缺口。

`CONTINUE` 会把具体问题带回 Research 阶段继续处理。

## Report Delivery

Completion PASS 后，系统根据 accepted Research State 生成报告。

```text
Research State
      ↓
Report Planning
      ↓
Authoring
      ↓
Fresh Reader
      ↓
Integrity Review
      ↓
Published Report
```

报告阶段会重新组织研究内容，使其适合目标读者。

Fresh Reader 检查报告是否能够清楚传递领域认知。

Integrity Review 检查重要技术判断、比较和结论是否仍然得到 Research State 和论文原文支持。

## Local Wiki

完成的 Research State 可以发布为本地 Wiki。

```text
Accepted Research State
        ├── Report
        └── Wiki
```

Wiki 保存适合后续研究继续使用的内容，例如：

* 技术路线；
* 领域发现；
* 开放问题；
* 相关论文。

Wiki 使用简单的：

```text
Library
└── Area
    └── Page
```

结构组织知识。

新的 Research Run 可以先查询已有 Wiki，恢复历史研究背景，再根据当前问题继续搜索和验证论文。

Wiki 提供研究线索和历史认知。新的技术结论仍需要在当前 Research Run 中重新检查相关论文。

## 可恢复研究

研究状态保存在 workspace 中。

```text
workspace/
├── runs/
│   └── <run_id>/
│       ├── state.json
│       ├── events.jsonl
│       └── artifacts/
├── scratch/
└── wiki/
```

Claude Code 会话中断后，可以重新读取当前 Research State 并继续研究，不依赖之前的聊天上下文。

## 安装

将 `literature-research` 放入 Claude Code 可以发现的 Skills 目录。

### 1. 创建环境

```bash
python scripts/setup.py
```

Windows 使用 `py` 时：

```bash
py scripts/setup.py
```

### 2. 配置 DeepXiv Token

```bash
python scripts/harness.py configure-token
```

默认保存到：

```text
~/.literature-research/deepxiv-token
```

也可以使用环境变量：

```text
DEEPXIV_TOKEN
```

### 3. 检查环境

```bash
python scripts/harness.py --workspace PATH doctor
```

## 使用

生产入口使用项目 `.mcp.json` 注册的 `literature_research` server 与受限
`main-researcher` agent：

```text
claude --agent main-researcher
```

`main-researcher` 只拥有 Research 工具、窄 Delivery Orchestrator 工具，以及派发固定
角色的权限，但没有 `Bash`、`Write`、`Edit` 或各专业角色的提交工具。它通过
`skills:` 预加载 `literature-research` skill 指令。Completion、Constructor、Author、
两个不同的 Fresh Reader、Integrity Reviewer 和 Wiki Builder 都使用独立的
role-scoped MCP allowlist。

`/literature-research` 仍可作为兼容/开发入口调用，但它不提供与
`claude --agent main-researcher` 等价的安全边界，生产研究应使用 agent 入口。

```text
claude --agent main-researcher
```

也可以给出更完整的研究要求，例如：

```text
调研任务 T 的主要技术路线。

重点比较方法 A、方法 B 和方法 C 的核心机制、
使用条件、主要收益和限制。

分析不同工作的实验条件和 baseline 是否具有可比性，
覆盖能够可靠验证的近期研究，
并说明当前证据支持哪些结论、哪些问题仍待解决。

最终生成一份面向技术读者的中文领域调研报告。
```

Claude Code 会根据 Research Contract 和当前 Research State 自行决定搜索、阅读和综合顺序。

### 术语注记：MCP server tool name 与 Claude Code host tool name

MCP adapter 暴露的工具使用 *bare* 名字（如 `research_view`），这是
**MCP server tool name**。Claude Code Host 在 agent `tools:` allowlist 中
看到的是 *host tool name*，形如 `mcp__literature_research__research_view`
（即 `mcp__<server>__<tool>`）。因此 `.claude/agents/*.md` 的 `tools:` 必须使用
全限定 host 名字，而不是 bare 名字；bare 名字只存在于 MCP adapter 层。

## Harness

所有权威状态操作统一通过：

```bash
python "<SKILL_DIR>/scripts/harness.py"
```

执行。

完整命令和 JSON 输入格式见：

```text
references/RUNTIME_API.md
```

## 目录结构

```text
literature-research/
├── SKILL.md
├── references/
├── scripts/
│   ├── setup.py
│   ├── doctor.py
│   ├── harness.py
│   ├── mcp_server.py
│   └── mcp_launcher.js
└── runtime/
    └── src/
        └── my_search_harness/
```

`SKILL.md` 负责 Claude Code 的总体研究流程。

`references/` 保存研究、Completion、报告和 Wiki 的详细规则。

`scripts/mcp_launcher.js` 是极薄的跨平台 Node 启动器，只负责解析 Python 解释器
并 spawn `mcp_server.py`，不含 MCP schema、研究逻辑或凭据。
`scripts/mcp_server.py` 是生产 stdio MCP Adapter 入口。

`runtime/` 负责状态、持久化和其他确定性行为。

## 设计原则

### Claude Code 负责研究判断

搜索方向、论文价值、技术路线和跨论文结论需要语义理解，由 Claude Code 完成。

### Python 负责系统约束

生命周期、revision、引用完整性和持久化由 Runtime 负责。

### Research State 驱动后续研究

新的研究结果会更新 State，后续行动再根据最新状态重新决定。

### 详细结论回到论文原文

搜索结果和摘要用于发现论文。

方法机制、实验结果和重要比较会进一步检查论文原文。

### 研究完成由内容决定

Completion 关注研究问题是否得到充分覆盖，以及当前证据是否足以支持最终交付。

## 适用场景

`literature-research` 适合：

* 技术路线调研；
* 新兴研究方向分析；
* 方法和机制比较；
* Benchmark 与评测体系梳理；
* SOTA 和近期进展调查；
* 研究争议与负结果分析；
* 长周期文献研究；
* 技术决策前的文献证据整理。

只需要快速查找少量已知论文时，普通学术搜索通常更方便。
