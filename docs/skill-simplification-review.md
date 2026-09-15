# literature-research 仓库分析与精简说明

本仓库把深度调研分为研究判断、运行时约束和专业角色三部分。本次精简集中在指令
重复、阶段资料加载和角色交接，保留现有研究、报告、Wiki 能力及其权限边界。

操作分支：`refactor/simplify-literature-research-skill`。

## 1. 仓库如何工作

| 部分 | 职责 | 主要位置 |
|---|---|---|
| 研究主流程 | 形成研究约定，检索、保留候选、安排深读，统一综合并更新 State | [SKILL.md](../.claude/skills/literature-research/SKILL.md)、[研究协议](../.claude/skills/literature-research/references/RESEARCH_PROTOCOL.md) |
| 角色配置 | 为 Main 和九个专业角色限定工具；隔离读论文、完成检查、报告设计、写作和审查 | [.claude/agents](../.claude/agents) |
| 领域模型 | 定义论文、分析、技术路线、结论、问题、完成依据和合法状态关系 | [domain](../.claude/skills/literature-research/runtime/src/my_search_harness/domain) |
| 研究运行时 | 组合权限接口、来源访问、阅读工作、状态持久化、用量和操作历史 | [local_runtime.py](../.claude/skills/literature-research/runtime/src/my_search_harness/runtime/local_runtime.py) |
| 报告认证 | 隔离各角色输入，以摘要绑定版本，检查修复顺序，发布通过认证的精确稿件 | [certified_delivery.py](../.claude/skills/literature-research/runtime/src/my_search_harness/runtime/certified_delivery.py) |
| Wiki | 投影已接受研究，构建页面，独立验证、保存错误记录并原子发布 | [wiki.py](../.claude/skills/literature-research/runtime/src/my_search_harness/runtime/wiki.py)、[wiki_validation.py](../.claude/skills/literature-research/runtime/src/my_search_harness/runtime/wiki_validation.py) |
| 适配和安装 | 通过 MCP 暴露生产工具，保留开发 CLI，安装依赖并检查环境 | [mcp_adapter.py](../.claude/skills/literature-research/runtime/src/my_search_harness/runtime/mcp_adapter.py)、[scripts](../.claude/skills/literature-research/scripts) |
| 回归资料 | 模拟提供方的离线测试、实际失败记录与历史研究 | [tests](../tests)、[bad_cases](../bad_cases) |

MCP（Model Context Protocol，模型上下文协议）负责连接宿主与 Runtime；工具按角色
授权。Research State 保存当前研究结论和待解决问题，操作记录保存查询、调用和修复
历史。搜索、来源读取和 Deep Reader 的局部结果不会推进语义修订；Main 接受和综合
之后才提交一次 State 更新。

报告与 Wiki 都使用已通过完成检查的研究。报告面向当前读者，Wiki 面向未来研究复用。
两者可以重组表达，新增实质研究判断仍需回到研究阶段。

## 2. 已处理的重复与流程问题

| 发现 | 精简或修正 |
|---|---|
| 主入口重复大段研究协议、报告规则、Wiki 生命周期和开发说明 | 主入口保留权限、阶段导航、主循环和关键条件；详细研究规则归研究协议，报告编排归 DELIVERY_WORKFLOW |
| 生产 MCP 指南混入大量 CLI 命令和兼容接口 | 拆出 CLI_API；生产调用按工具 schema 和 MCP 约定执行，开发命令继续保留 |
| 研究协议重复描述检索循环、候选保留、原文证据与候选关闭 | 合并为发现、阅读、综合、恢复四组规则；移除不可用的未来 Web 扩展操作设想 |
| Wiki 指南重复两份构建流程，并交错编辑质量与语义验证职责 | 一份准备—验证—发布流程；Builder 负责组织和表达，Validator 使用固定语义错误类别 |
| Builder 正常流程先 query，再 build_context，再 projection | 正常构建一次读取 build_context；其余读取接口用于具体查询或刷新需求 |
| Builder 没有 Agent 工具，却被要求自行派发 Validator | 明确由 Main 协调 Builder、Validator、Builder，引用同一个持久化 attempt |
| 专业角色无 Read 权限，指令却只给指南路径 | Main 按阶段提供对应指南文本；Author 另获得引用标记规范，任务数据继续通过角色工具读取 |
| Wiki 准备接口仅返回 attempt_id，调用者无法判断结构预检结果 | 保留 attempt_id，增加持久化 status 和去重后的 structural_error_categories；不返回草稿或原始错误 observation |
| Brief-check 旧指令允许把冻结的问题改判 PASS | 对齐 Runtime：存在冻结 blocker 时必须归因修复，没有 blocker 时不凭空创建修复目标 |
| Author 被要求重新检查 Brief、固定重读原文；Deep Reader 被要求整篇读完 | Brief 从输入接口获取；按解释或核验需要读取具体研究对象、分析与原文，保留证据要求和来源限制 |
| 空的 `$ARGUMENTS` 会触发重复询问，即使 Main 已收到用户请求 | 使用当前请求；只有无法推断的关键边界才需要补充信息 |
| Doctor 漏检 Wiki Validator 和部分指南 | 检查全部阶段文档和 Wiki 角色，检测缺失 Validator、越权及缺失角色工具；检查用的临时目录自动清理 |
| 两份 README 重复介绍同一流程，角色数量与入口说明过时 | 根 README 负责仓库概览和开发验证；安装包 README 保留完整安装条件与使用入口 |

本次保持所有生产工具名称、角色权限列表及 CLI 命令。`prepare_wiki_validation` 只增加
返回字段，原有调用继续使用 `attempt_id`。未修改 ResearchRun、状态文件格式、报告
认证算法或 Wiki 发布校验，也无需迁移现有 workspace。

## 3. 精简规模

以下按 `HEAD` 与本分支工作区的 UTF-8 文本比较。新拆出的 CLI 和交付文档计入总量，
不把移出主入口的内容视为删除。行数用于说明文件规模，字节数不等同于模型 token 数。

| 文档 | 修改前行数 | 修改后行数 |
|---|---:|---:|
| SKILL.md | 929 | 144 |
| RESEARCH_PROTOCOL.md | 682 | 277 |
| WIKI_BUILD_GUIDE.md | 845 | 190 |
| RUNTIME_API.md | 961 | 239 |
| CLI_API.md | — | 799 |
| DELIVERY_WORKFLOW.md | — | 135 |
| 根 README | 405 | 161 |
| 安装包 README | 531 | 85 |

主入口 UTF-8 字节数减少约 83%；两份 README、SKILL.md 和全部 references 合计减少
约 32%。Completion、Constructor、Writing、Review 和 Integrity 的专业判断指南保留。

## 4. 保留的功能与原因

- **自适应研究与近期覆盖**：搜索、阅读、综合交替；保留日期过滤、术语扩展、分页
  判断、已知目标查找、反例搜索和提供方覆盖缺口。
- **候选分析或退出**：所有 material 候选都要进入 State，即使暂不阅读；完成前需要
  分析或给出可辩护的退出理由。原文证据和陈述位置继续支撑详细技术判断。
- **并行阅读与串行综合**：工作单可恢复、结果提交幂等，最多四个并行 Deep Reader。
  Main 用最新 State 综合，冲突时重新判断。历史并发和中断问题说明这些约束有实际价值。
- **独立完成检查**：既检查研究覆盖，也判断已接受结论能否支持交付；PASS、CONTINUE、
  UNCERTAIN 保持各自含义。论文数和调用数不替代充分性判断。
- **报告设计和审查分离**：Constructor 决定读者需要形成的理解，Author 决定正文，
  盲读与归因使用不同角色，Integrity 检查证据。合并角色会改变现有的信息隔离条件。
- **版本认证与恢复**：修复需改变对应稿件，旧摘要不能认证新输入；引用、数学、发布
  快照、重新打开报告以及跨生命周期恢复继续由 Runtime 管理。
- **Wiki 独立验证与错误记录**：页面来源、条件、分歧、完整重建、错误关闭和复发仍保留；
  失败不覆盖旧有效 Wiki，也不改变研究结论。

## 5. 验证与适用范围

验证使用模拟提供方和临时 workspace。新增测试通过真实 MCP 调用覆盖准备成功、独立
验证、发布、结构失败、有限反馈和关联修复；另用临时项目验证 Doctor 检出缺失或越权
的 Wiki 角色。既有测试继续覆盖宿主权限、启动器、并发写入、阅读恢复和 Wiki 校验。

Skill frontmatter 校验、Doctor（含项目配置与数学渲染检查）、Markdown 本地链接和
`git diff --check` 纳入最终检查。基线曾有一次并发测试失败，单项复跑和后续整套回归
通过；本次未改动并发持久化实现，不把这一偶发现象宣称为已修复。

这些检查验证配置、接口与确定性行为。没有运行真实 DeepXiv 检索或付费宿主模型任务，
因此不能仅凭文档缩短证明模型端到端报告质量或实际调用费用改善。后续可用已有真实
研究案例比较来源覆盖、报告质量、读取次数和上下文消耗，再决定是否继续压缩专业指南。

最终结果：136 项离线回归全部通过；Skill 校验、完整 Doctor、文档本地链接和差异格式
检查通过。生产 MCP 仍为 56 个工具，10 个角色的工具权限列表与修改前一致。
