# literature-research 安装包说明

本目录包含深度文献调研 skill、按需读取的指南和 Python Runtime，支持论文检索、
原文阅读、跨论文综合、独立完成检查、带引用报告及本地 Wiki。研究状态可跨会话恢复。

调研报告通过审查后，自动生成 `report.html` 和 `report.md`。网页可离线打开，
按“演进脉络、发展路径与论文、基础论文、综述与博客、阅读顺序、链接速查”组织。
作者提交路径逻辑和逐篇论文短评，Harness 校验结构后，从同一份指南生成网页与
Markdown。换用后端模型也沿用这套组织方式、排版和交互。中文文风由写作指南和
独立冷读共同约束，全部可见内容在认证前完成润色。升级后重新运行 Setup 安装依赖。

## 安装到项目

完整生产配置需要：

```text
<project>/
├── .mcp.json
├── .claude/
│   ├── agents/                   # Main 与九个专业角色的全部配置
│   └── skills/literature-research/
│       ├── SKILL.md
│       ├── references/
│       ├── scripts/
│       └── runtime/
└── workspace/                    # 与 skill 分开保存研究数据
```

从仓库一并复制项目 MCP 配置、角色配置和本目录。只安装 skill 目录可以发现技能，
完整的按角色授权流程还需要对应 agent 和 MCP 配置。

环境需要 Python 3.11+、Node.js/npm 和 Claude Code。在本 skill 目录运行：

```bash
python scripts/setup.py
python scripts/harness.py configure-token
python scripts/doctor.py --workspace "<project>/workspace" --project-dir "<project>"
```

Windows 可用 `py`。Setup 安装 skill 内 `.venv` 与 MathJax 依赖，后续入口自动选择
虚拟环境。Doctor 检查依赖、凭据、指南、数学渲染和 workspace；`--project-dir` 指定
要检查的项目 MCP 与角色配置。

Token 交互式保存到 `~/.literature-research/deepxiv-token`；`DEEPXIV_TOKEN` 环境变量
优先。不要把凭据写入 `.env`、skill、workspace、研究 JSON、日志或提交。

## 使用与恢复

在项目目录启动：

```text
claude --agent main-researcher
```

提供研究主题、关键比较、范围或时间窗口、读者和交付要求。Main 根据当前 State
决定搜索、深读和综合顺序；论文数、查询数不是完成标准。DeepXiv 是当前生产检索和
来源渠道，无法核实的关键材料以研究缺口说明。

恢复已有任务时给出 `run_id`。Main 通过 `orchestrator_run_status` 路由，再读取
State、恢复阅读工作或继续交付。专业角色只获取自己的 Runtime 输入；Main 提供
对应指南内容。所有 State、阅读工作、报告认证和 Wiki 发布文件由 Runtime 管理。

MCP 工具在 server 内使用 `research_view` 等名字，在 Claude Code 的 `tools:`
权限列表中使用 `mcp__literature_research__research_view` 等完整名称。
`.mcp.json` 通过 Node 启动器启动 Python MCP server。生产角色不直接运行 shell 或
创建命令 JSON；`/literature-research` 和 CLI 保留为兼容、开发与诊断入口。

## 按需查阅

| 需要做什么 | 文档 |
|---|---|
| 执行主流程、选择阶段指南 | [SKILL.md](SKILL.md) |
| 研究与恢复 | [RESEARCH_PROTOCOL.md](references/RESEARCH_PROTOCOL.md) |
| 使用生产 MCP、理解版本与引用标记 | [RUNTIME_API.md](references/RUNTIME_API.md) |
| 编排报告、修复及 Wiki 交接 | [DELIVERY_WORKFLOW.md](references/DELIVERY_WORKFLOW.md) |
| 安装、诊断、兼容 CLI 和报告重新生成 | [CLI_API.md](references/CLI_API.md) |
| Wiki 组织与独立验证 | [WIKI_BUILD_GUIDE.md](references/WIKI_BUILD_GUIDE.md) |

Completion、Constructor、Author、两阶段 Reader 和 Integrity 的独立指南由 SKILL.md
索引，各自负责判断规则。主流程不重复装载所有指南。

## 运行时边界

搜索、来源读取和 Deep Reader 结果不推进语义修订。Main 重新读取 State 后统一综合，
用当前 revision 提交；冲突要求重读和重新判断。报告通过两阶段 Reader 与 Integrity
后才能认证发布，修改输入使旧认证失效。Wiki 由 Builder 准备、Main 派发 Validator
独立检查、Builder 按同一 `attempt_id` 发布。

研究文件保存在配置的 workspace，运行时源码和指南留在安装目录。临时工作不作为
研究权威；丢失 scratch 后可以从 runs 恢复已接受结论。Wiki 是可重建投影，其错误
记录不进入研究 State，构建失败不使有效报告失效。
