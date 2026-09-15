# literature-research

面向 Claude Code 的深度文献调研 Skill。从开放研究问题出发，搜索和阅读论文，
比较技术路线、实验条件与证据边界，生成带可核查引用的技术报告，并构建可复用的
本地 Wiki。研究状态可跨会话恢复。

适合技术路线综述、方法比较、评测体系梳理、近期进展和长期文献研究。
只需定位少量已知论文时，可以直接使用学术搜索。

## 架构与能力

```text
Claude Code: Main Researcher + 固定专业角色
                       │
                  按角色授权的 MCP 工具
                       │
                  Python Runtime
                       │
            Research State / 操作记录
                       │
                  ┌────┴────┐
                  ▼         ▼
               Report     Local Wiki
```

MCP（Model Context Protocol，模型上下文协议）连接 Claude Code 与本地运行时。
Claude Code 负责需要语义判断的搜索策略、论文阅读、综合和审查；Python 负责状态、
引用、持久化、并发控制、版本认证和发布校验。

| 能力 | 当前行为 |
|---|---|
| 研究约定 | `ResearchContract` 保存目标、要求、范围、时间窗口和交付内容 |
| 论文发现 | DeepXiv 提供本地生产检索；通过日期过滤、术语扩展和按需翻页检查覆盖 |
| 原文阅读 | 保留论文后检查来源结构，定向读取方法、实验、结果和附录；详细结论关联原文位置 |
| 并行深读 | Main 创建不可变工作单，最多同时运行 4 个 Deep Reader；局部结果可恢复和重取 |
| 统一综合 | Main 比较论文结果，更新分析、路线、发现和缺口；一次完整更新提交一个状态修订 |
| 完成检查 | 独立 Checker 判断覆盖、证据和交付充分性，返回 PASS / CONTINUE / UNCERTAIN |
| 报告交付 | Brief 设计、正文实现、两阶段独立阅读检查、证据核验、确定性引用和数学渲染校验 |
| 本地 Wiki | 从已通过完成检查的研究重建；独立验证后发布，错误记录用于后续构建修复 |
| 跨会话恢复 | 按当前生命周期恢复 State、阅读工作或交付动作，不依赖旧聊天上下文 |

搜索、阅读、综合交替进行，后续工作由新证据和未解决问题决定。候选论文需要完成分析，
或记录退出本次研究的理由。论文数量、搜索次数和阅读轮数都不作为完成标准。

DeepXiv 是当前生产路径唯一的发现与来源渠道。摘要用于发现候选；机制、定量结果和
重要比较需要原文。提供方无法覆盖的关键材料会记为研究缺口。原生 Web 工具不在
生产权限配置中，其缺失本身不阻止完成检查。

## 安装与启动

环境需要 Python 3.11+、Node.js/npm，以及可运行项目 MCP 和固定 agent 配置的
Claude Code。仓库已包含 `.mcp.json`、`.claude/agents/` 和完整 skill。

在仓库根目录执行：

```bash
python .claude/skills/literature-research/scripts/setup.py
python .claude/skills/literature-research/scripts/harness.py configure-token
python .claude/skills/literature-research/scripts/doctor.py --workspace workspace --project-dir .
claude --agent main-researcher
```

Windows 也可以用 `py` 替代 `python`。Setup 创建 skill 内的 `.venv`，安装 Python
依赖及数学渲染依赖，后续入口自动选择解释器，无需手动激活虚拟环境。

`configure-token` 交互式保存 DeepXiv Token 到 `~/.literature-research/deepxiv-token`。
已有 `DEEPXIV_TOKEN` 环境变量优先。Token 不写入仓库、workspace 或研究输入。

启动后可以输入：

```text
调研任务 T 的主要技术路线，比较方法 A、B、C 的机制、实验条件、收益和限制。
覆盖指定时间窗口内能够核实的近期工作，区分可比结果、冲突和当前未知。
最终生成一份面向技术读者的中文领域调研报告。
```

生产入口使用 `main-researcher`。`/literature-research` 和 `scripts/harness.py` CLI
保留为兼容、开发和诊断入口。安装到其他项目时，需要同时带上 `.mcp.json`、
`.claude/agents/` 下全部角色配置和 skill 目录；只复制 SKILL.md 不足以运行完整流程。
详见 [安装包说明](.claude/skills/literature-research/README.md)。

## 角色与交付

Main 负责研究和编排，派发九个专业角色：Deep Reader、Completion Checker、
Report Constructor、Report Author、Blind Reader、Brief-check Reader、Integrity
Reviewer、Wiki Builder 和 Wiki Validator。专业角色使用独立的工具权限列表。
Main 读取并提供对应指南，任务数据由角色通过 Runtime 引用自行获取。

```text
RESEARCH ↔ COMPLETION_CHECK
                  │ PASS
                  ▼
               DELIVERY
                  │
       Constructor → Author
                  │
       Blind Reader → Brief-check Reader
                  │
             Integrity Reviewer
                  │
        认证报告渲染 → 发布 → 校验
                  │
       Wiki Builder 准备 → Validator 验证 → Builder 发布
                  │
                CLOSED
```

`CONTINUE` 将明确缺口带回研究，`UNCERTAIN` 说明当前无法裁决的原因。
报告修复按正文、Brief 或研究结论的问题分别返回对应角色；修改版本后重新检查。
Wiki Builder 和 Validator 由 Main 协调，Builder 不自行派发或执行独立验证。

Wiki 只从有 `CompletionPassBasis` 的 DELIVERY/CLOSED Run 构建，保留来源、条件与
分歧。旧 Wiki 结构帮助维持导航，正文始终从当前已接受研究重建。Wiki 错误记录独立
保存，失败保留有效报告和旧 Wiki，不修改研究结论。

## 状态与文件

```text
workspace/
├── runs/<run_id>/
│   ├── state.json            # 研究约定、论文、分析、路线、发现、问题、完成依据
│   ├── usage.json            # 外部调用用量
│   ├── events.jsonl          # 操作历史
│   ├── artifacts/            # 已发布报告
│   └── delivery/             # 报告工作内容和认证状态
├── scratch/<run_id>/reading/ # 不可变阅读工作单及局部结果
└── wiki/                    # 发布版本、当前指针、验证记录及错误记录
```

只有研究语义更新推进 `state_revision`；搜索、来源读取和局部阅读结果不会改变它。
写入遇到版本冲突时，Main 重读 State 并重新综合。所有 Runtime 文件由工具管理，
不得手工编辑。删除 scratch 会丢失局部工作，但已接受研究仍能从 runs 恢复。

## 文档入口

- [SKILL.md](.claude/skills/literature-research/SKILL.md)：主流程、权限和按阶段读取指南。
- [研究协议](.claude/skills/literature-research/references/RESEARCH_PROTOCOL.md)：发现、保留、深读、综合和恢复。
- [MCP 接口](.claude/skills/literature-research/references/RUNTIME_API.md)：生产调用约定、版本绑定、引用标记和 Wiki 衔接。
- [交付编排](.claude/skills/literature-research/references/DELIVERY_WORKFLOW.md)：角色顺序、修复、认证及 Wiki 交接。
- [CLI 手册](.claude/skills/literature-research/references/CLI_API.md)：安装、命令、JSON 示例和开发恢复操作。
- [本次精简分析](docs/skill-simplification-review.md)：职责划分、改动依据、功能保留和验证结果。

## 开发验证

测试使用临时 workspace 和模拟提供方，不消耗 DeepXiv Token 或模型调用额度。

Windows：

```powershell
.claude/skills/literature-research/.venv/Scripts/python.exe -m unittest discover -s tests -v
```

Linux/macOS：

```bash
.claude/skills/literature-research/.venv/bin/python -m unittest discover -s tests -v
```

`tests/` 覆盖角色权限、MCP 启动、并发写入、阅读恢复、Wiki 验证和历史失败案例。
`bad_cases/` 保留失败分析，`workspace/archive/` 与 `dist/` 保存历史资料；当前实现以
`.claude/` 中源码与指南为准。
