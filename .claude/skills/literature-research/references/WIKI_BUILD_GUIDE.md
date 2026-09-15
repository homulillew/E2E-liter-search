# Wiki 构建与验证指南

适用角色：Wiki Builder、Wiki Validator。Main 按 [DELIVERY_WORKFLOW.md](DELIVERY_WORKFLOW.md)
派发两个角色。目标是让后续研究者用较少的检索上下文，恢复已经接受的研究结论、
技术机制、证据边界和待研究的领域问题。

## 1. 知识来源与角色分工

Wiki 从持有 `CompletionPassBasis` 的 DELIVERY 或 CLOSED Run 构建，排除未完成研究、
正在检查完成性的 Run 和部分授权的结果。它可整体重建，供后续研究查找线索；
新的研究仍需在当前 Run 核对原始论文。

| 对象或角色 | 负责什么 |
|---|---|
| Accepted Research State | 提供已接受的技术路线、跨论文结论、开放问题与论文分析 |
| Wiki Builder | 组织 Area/Page，选择技术细节与论文，准备草稿，按认证结果发布 |
| Wiki Validator | 独立检查草稿是否忠实于各页面引用的已接受研究对象 |
| Main | 派发 Builder 和 Validator，通过 `attempt_id` 协调准备、验证、修复和发布 |
| Runtime | 校验路径、引用、类别、摘要绑定和状态，持久化并原子发布 |
| Wiki Error Book | 保存构建错误类别及发生记录，向后续构建提供尚未关闭的错误约束 |

Report、Brief、Manuscript 和审查意见都不是 Wiki 的知识来源。已有 Wiki 只提供
`existing_layout` 中的标题、slug、路径和 Area scope，帮助维持导航连续性；旧正文
不作为当前结论的依据。Error Book 的 OPEN 条目只提示需要避免的构建错误，既不提供
领域知识，也不进入 `ResearchRun` JSON 或 `WikiProjection`。

### 保持已接受结论的边界

`ApproachFamily`、`LandscapeFinding` 和 `OpenProblem` 决定页面可以形成哪些领域判断；
`PaperAnalysis` 及其 `GroundedStatement` 提供解释机制、结果和条件的技术细节。
Builder 可以重新分组、排序、压缩、选取代表论文和建立链接，同时保留条件、限定、
反例和分歧。

判断是否超出权限时，问：这句话如果进入 Research State，是否需要新增或实质修改
一个 Approach、Finding 或 OpenProblem？若需要，且 State 尚无对应结论，先保留
现有边界。Builder 不从多篇 PaperAnalysis 推导新共识、新比较、新因果关系或新的
路线关系，也不把条件性结果扩大成普遍结论。

`InvestigationGap` 保存本次 Run 尚需调查的问题；`OpenProblem` 表示文献中有证据
支持的未解决问题。前者不能直接改写成 Wiki 的未来研究方向。

## 2. Area 和 Page 的组织

结构保持为 `Library → Area → Page`，不增加多层 Area、学科树、PageType 或知识图谱。

- **Library** 是整体发布与导航范围，可以包含不同领域，顶层不做跨领域综合。
- **Area** 分隔相对独立的知识区域，减少无关上下文。共用作者、论文、少量术语或
  通用机制不足以合并领域；仅局部交叉时保持分开并链接。不确定时优先分开。
- **Area scope** 用简短自然语言说明覆盖内容，包含稳定的领域术语，便于判断是否
  值得进入。它不需要成为形式化的分类定义或 Research Contract。
- **Page** 围绕后续研究可能单独查询的问题组织：一种机制、一个方法族、一项已
  接受的比较、经验现象、分歧或开放问题。页面单独取回时应能说明主题、核心机制
  或问题以及当前重要结论。

多个问题会被独立查询且读取需求明显不同时拆页；两个页面缺乏独立意义且几乎总需
一起阅读时合并。页面大小由检索和理解需要决定，不固定字数、章节数或论文数。
不要按 State 容器机械创建 Approaches/Findings/OpenProblems 页面，也不要直接
把报告的 Background/Methods/Results 章节拆成 Wiki。

标题和开头是检索入口。直接使用具体、稳定的机制或问题名称，例如
`Process Reward Models`；开头按需说明缩写、别名和领域术语。用标题、scope 和正文
支持检索，不额外增加 keywords/aliases schema。

## 3. 内容选择与技术深度

从 compact Landscape 确定页面要恢复的领域理解，再通过 `wiki_inspect` 定向读取
不足的技术细节。通常按以下关系组织解释，不把它作为固定模板：

```text
问题和既有局限 → 核心机制及变化 → 代表方法和证据 → 条件、限制和分歧 → 领域含义
```

选择细节时，判断它是否会改变后续研究者的理解或行动。例如，它是否影响机制区分、
结论条件、下一次搜索术语、需要重读的论文、待核对的设置或值得比较的路线。
普通超参数、重复消融、次要数字和无关实现细节，在不影响判断时可以省略。
丰富的 PaperAnalysis 是可选材料；页面不需要完整复制它。

每个页面按内容需要解释问题为何存在、机制如何工作、邻近路线有何差别、证据支持
什么、哪些条件或反例限制判断、哪些分歧仍未解决，以及哪些论文和相关页面值得继续
查看。不强制相同标题、相同深度或逐篇论文时间线。

压缩时保留关键条件、限定和挑战证据。若 State 只支持“设置 A 有效，设置 B 未得到
相同结果”，就保留这个差别；未接受的原因不能写成确定的因果解释。

## 4. 论文、来源记录和链接

论文承担具体作用时进入正文：解释机制、提供决定性证据或反例、说明限制，或作为
值得重新阅读的代表论文。完整保留论文集合由 Runtime 生成的 `papers.json` 索引覆盖，
每篇 retained Paper 不必都出现在正文。历史 Run 的 RETIRED 只表示该次研究停止使用它，
不代表它在整个领域中没有价值。

每页的 `contributing_refs` 记录实质参与页面内容的 Research 对象，可包括 Approach、
Finding、OpenProblem 和提供关键细节的 Paper。它们用于回查已接受来源，不是 Builder
查看过的全部对象清单，也不替代正文中清楚的论文引用。每次重建重新确定这些 refs，
不自动继承旧页面记录。内部 stable refs 不得泄漏到正文。

跨页链接应说明实际理解依赖，帮助读者找到背景、相关机制或证据条件。页面保持局部
可独立理解，已有页面解释充分的背景通过链接复用；无需再次介绍整个邻近领域。
使用普通 Markdown 链接，不增加关系实体或类型系统。

Area 和 Page slug 使用 `[a-z0-9]+(?:-[a-z0-9]+)*`。内部链接可以指向页面、Area
索引、根索引及片段，包括跨 Area 链接；目标必须位于本次 build 中。Runtime 校验
路径、目标和引用。HTTP(S) 外部链接可以使用，但不得通过路径逃逸读取外部文件。

## 5. 重建与表达

每次从当前 accepted State 重建完整正文、页面来源记录和论文投影。不要把新研究
直接补到旧正文上作为知识更新。已有标题、slug 和边界仍准确且有助检索时保留它们；
独立问题混杂、页面无法单独使用或领域术语变化已明显增加检索成本时，再重组。
不要只为标题更好看而改变导航位置。

Wiki 使用紧凑、直接的技术笔记表达。机制、因果和带限定的判断适合连续正文；多个
对象在相同维度比较时可用表格；并列条件、限制和开放问题可用列表。选择形式由内容
关系决定，不强制表格或统一页面模板。

使用自然的目标语言，保留通用英文术语；改写 State 中不自然的措辞时保留含义、强度、
条件和证据范围。对中文中的缩写，首次出现应说明英文全称和实际作用。停止加入不能
改变读者理解或后续行动的细节。

页面完整性取决于它是否能恢复重要局部理解，允许省略重复的 Findings、Approaches、
论文和分析细节。Builder 在准备草稿前检查页面划分、检索术语、无关上下文和重复背景；
这些编辑判断不新增语义错误类别，也不由 Validator 当成文风门槛。

## 6. 准备、独立验证和发布

Main 向角色提供本指南。两个 Wiki 角色都没有 Agent 或文件读取工具；Builder 准备后
返回给 Main，由 Main 派发 Validator。各角色通过 Runtime 获取正式输入，不靠复制
整份 State 或旧 Wiki 正文传递依据。

1. **Builder 获取上下文。** `wiki_build_context` 一次返回 accepted projection 和
   OPEN Error Book 约束。正常构建无需再依次调用 `wiki_query`、`wiki_projection`。
   前者用于查询现有 Wiki，后者用于只需刷新 projection 的场景；
   `wiki_active_constraints` 用于单独复查约束。
2. **Builder 构建草稿。** 理解各 Run 的路线、结论与分歧，形成临时 Area/Page 组织，
   按需 `wiki_inspect`，提交 `areas` 给 `prepare_wiki_validation`。Runtime 生成
   不可伪造的 `attempt_id`，保存精确草稿，并绑定 `draft_digest` 和
   `projection_digest`。结构预检有问题时为 `STRUCTURAL_BLOCKED`，修复后重新准备；
   通过时为 `PENDING_SEMANTIC`，Builder 把 attempt 引用及状态返回 Main。
3. **Main 派发独立 Validator。** Validator 按 `attempt_id` 调用
   `wiki_semantic_validation_input`，获得每页 markdown 及其自身
   `contributing_refs` 对应的已接受对象。输入按页限定来源，不默认提供整个研究库。
4. **Validator 提交判断。** `submit_wiki_semantic_validation` 接收 typed issues；
   每项明确 `area_slug`、`page_slug`、`page_path`，引用必须属于该页自己的
   `contributing_refs`。空 issues 使 attempt 为 `CLEAN`；非空为
   `SEMANTIC_BLOCKED`，Runtime 记录 Error Book 并阻止发布。Validator 将状态和
   必要的 typed 反馈返回 Main，不直接改稿。
5. **Main 交回 Builder。** CLEAN 后 Builder 以同一个 `attempt_id` 调用
   `publish_wiki`。发布读取已保存草稿，不能另交一份 areas。Runtime 重新校验摘要和
   当前 accepted source universe，渲染根/Area 索引与 `papers.json`，检查链接和
   manifest，最后原子更新 `current.json`。

### Validator 的判断范围

| 固定语义类别 | 检查内容 |
|---|---|
| `UNSUPPORTED_SYNTHESIS` | 结论、直接比较、因果关系、共识、路线关系或开放问题缺少已接受对象支持 |
| `CONDITIONAL_TO_UNIVERSAL` | 条件性结论被写成普遍结论 |
| `QUALIFICATION_LOSS` | 压缩丢失会改变含义的重要条件、限制或反例 |
| `DISAGREEMENT_FLATTENED` | 来源分歧被隐藏或写成一致结论 |
| `CROSS_PAGE_CONTRADICTION` | 页面之间出现不能同时成立的判断 |

按页面来源核对断言；已接受对象支持的有条件结论不应误报。跨页检查仍需将每项 issue
绑定到具体页面和该页来源。Runtime 检查类别和引用合法性，语义判断由独立 Validator
负责。Builder 不持有语义验证工具，Validator 不持有准备或发布工具。

## 7. 错误记录与修复

Runtime 记录的结构错误类别为 `INVALID_PROVENANCE`、`DUPLICATE_SLUG`、
`INTERNAL_REF_LEAK`、`BROKEN_INTERNAL_LINK` 和 `MANIFEST_INCONSISTENCY`。
结构预检和发布校验负责这些类别；Validator 只提交上表的语义类别。

修复 blocked 草稿时，用 `repair_of_attempt_id` 关联前次 attempt，重新准备并由
独立 Validator 再审。只改变当前样本不会立刻关闭整个错误类别。来源集合变化导致
`StaleCertificationError` 时，获取新 projection 重建和重新认证，不能反复提交旧
attempt。发布失败保留已有有效 Wiki 和报告，不修改 Research State 或自动重开研究。
I/O 等基础设施失败需恢复环境，不把它误记成语义错误或 manifest 内容错误。

Error Book 在 `wiki/error_book.json` 保存每个类别的一个逻辑条目；复发增加次数、
追加样本并清零 `pass_count`。`wiki/repair_ledger.jsonl` 追加修复历史。仅 OPEN 条目
进入构建上下文；原始 observation 不作为语义材料注入。干净发布推动已检查类别的
通过计数，达到阈值（默认 2 次）后 CLOSED；再次发生则重开。缺少旧 Error Book 时
初始化为空，文件损坏则停止，不静默丢弃错误历史。

正常修复围绕具体错误推进，不重复提交没有变化的失败草稿。若外部阻碍使修复无法
继续，返回明确的 Wiki 失败及已保存 attempt；Main 按交付流程处理报告关闭。
Wiki 是可重建投影，不是 required Artifact。

Area/Page 规划保持为临时组织决定，不额外创建 Wiki Brief、Wiki Session、Topic
或 Claim。持久化的 validation attempt 只负责草稿认证与修复衔接。错误记录改善后续
构建提示，不更新模型参数，也不成为新的领域知识来源。
