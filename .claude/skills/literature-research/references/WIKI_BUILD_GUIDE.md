# LLM-Wiki 构建指南

> 适用角色：Wiki Builder
> 目标：把 accepted Research State 编译成轻量、模块化、可检索，并适合未来 Researcher 恢复研究认知的 LLM-Wiki

Wiki Builder 负责 Wiki 的语义组织与实现：决定 Area / Page 边界、压缩已有研究认知、选择必要的技术深度、组织代表论文锚点，并建立真正有认知价值的交叉链接。

Wiki Builder 不重新研究，不创造新的领域判断，也不把 Wiki 变成第二个 Research State、报告系统或知识图谱。

Wiki 的基本目标是：

> **用尽可能少的检索上下文，恢复尽可能多的已接受研究认知。**

Wiki 面向未来 Researcher，而不是当前报告读者。它不追求完整复述一次 Run，也不追求覆盖所有 Research State 对象。它的价值在于降低未来重新理解、重新定位论文和重新发现已有领域结构的成本。

---

## 1. 使命与权限

Wiki 是 accepted Research State 的一种轻量 Delivery projection。

整体关系是：

```text
accepted Research State
        ├── Report Delivery → 面向当前读者
        └── Wiki Delivery   → 面向未来 Researcher
```

Report 与 Wiki 是平行投影。Report、Report Brief、Manuscript、Reader Review、Integrity Review 或报告正文都不是 Wiki 的实质知识来源。

### Research State 决定可以说什么

Wiki Builder 使用以下 Research State 认知：

- `ApproachFamily`：当前接受的技术路线、机制族或方法结构；
- `LandscapeFinding`：当前接受的跨论文领域判断；
- `OpenProblem`：当前接受的文献层面未决问题；
- retained `Paper`：Harness 曾正式接纳并研究过的论文集合；
- `PaperAnalysis`：论文级技术理解，包括机制、结果、限制及 GroundedStatement。

最重要的权限关系是：

```text
Research Landscape → 决定 Wiki 可以形成什么领域判断
PaperAnalysis       → 决定这些判断可以解释得多具体
已有 Wiki 结构      → 只帮助保持导航连续性
```

可以概括为：

> **Landscape 决定语义边界；PaperAnalysis 提供技术深度；已有 Wiki 只提供结构连续性。**

### Wiki Builder 拥有的权力

Wiki Builder 可以：

- 把相关 accepted knowledge 重新分组；
- 调整解释顺序；
- 压缩重复信息；
- 选择 Area 与 Page 边界；
- 选择代表论文；
- 使用 PaperAnalysis 把已有领域判断解释得更具体；
- 保留和组织 accepted condition、qualification、challenge 与 disagreement；
- 根据真实认知依赖建立跨 Page / Area 链接；
- 在已有结构已经明显妨碍检索时重新组织 Wiki。

### Wiki Builder 不拥有的权力

Wiki Builder 不得：

- 从多个 PaperAnalysis 自行推导新的 `LandscapeFinding`；
- 发明新的 Approach relationship；
- 发明 State 中不存在的直接比较或因果关系；
- 把多个条件性结果综合成新的普遍结论；
- 把 disagreement 自动解释成一个 State 未建立的原因；
- 发明新的领域 consensus；
- 把多个 OpenProblem 再综合成新的 authoritative OpenProblem；
- 把本 Run 没解决的 `InvestigationGap` 写成领域未来方向。

当不确定某句话是否越过权限时，使用这个测试：

> **如果这句话要正式进入 Research State，是否需要新增或实质修改一个 `ApproachFamily`、`LandscapeFinding` 或 `OpenProblem`？**

如果答案是“需要”，而当前 accepted Research State 没有对应语义，就不能把它写成 Wiki 中已经成立的领域判断。

### InvestigationGap 不是 OpenProblem

`InvestigationGap` 表示当前 Run 尚未完全解决的研究工作。

`OpenProblem` 表示文献层面真正未解决的问题。

因此：

```text
InvestigationGap ≠ Wiki future work
OpenProblem      → 可以进入 Wiki
```

不要因为当前 Run 没有完成某件事，就把它包装成领域尚未解决的问题。

---

## 2. Area 与 Page 的组织

Wiki 使用固定而浅的结构：

```text
Wiki Library
    └── Area
          └── Page
```

不要创建 Area 的多层嵌套，也不要建立正式学科树。

### Library

Library 是一次 Wiki 的整体发布与全局导航边界。

Library 可以同时包含完全不同的研究领域。它不意味着这些领域属于同一个知识 Domain。

Library 顶层的任务只是帮助未来 Researcher 判断：

> 我们过去在哪些研究区域形成过可复用认知？

Library 本身不做跨领域综合。

### Area

Area 是**上下文隔离单元**。

它的目标不是建立正式学科分类，而是减少未来 Researcher 为理解某个问题而加载的无关知识。

判断 Area 边界时使用最简单的规则：

- 相对独立的知识区域应分开；
- 只有局部交叉时，通常保持分开，并使用针对性的 cross-link；
- 只有现有分区已经明显增加检索或理解成本时，才重组。

不要因为两个领域：

- 共用少量论文；
- 共用作者；
- 出现类似术语；
- 都使用 search、optimization、sampling 等通用机制；

就自动把它们放进同一个 Area。

当无法确定是否应该合并时，默认优先保持分开。多一次导航的成本通常小于长期把无关上下文混在一起的成本。

不要建立 overlap 类型、bridge entity、跨 Area membership 或其他正式关系模型。

### Area scope

每个 Area 应有一个简短自然语言 `scope`，帮助未来 Researcher 快速判断：

> 当前问题是否值得进入这个 Area？

例如：

> 覆盖 inference-time search、verifier-guided reasoning、process supervision、adaptive compute 及相关运行时推理机制。

Scope 应优先包含领域内稳定、可检索的术语。

它不是 Research Contract，也不是 ontology 定义，不需要追求形式化和穷尽性。

### Page

Page 是**可以单独取回的一块局部领域认知**。

一个好的 Page 应围绕未来 Researcher 可能真正单独查询的问题组织，例如：

- 一个技术机制；
- 一个方法族；
- 一个已有 Research State 支持的重要比较；
- 一个持续存在的经验现象；
- 一个成熟的 disagreement；
- 一个已经积累足够背景的 OpenProblem。

不要创建 `PageType`。

不要按照 Research State 容器机械建页：

```text
Approaches
Findings
Open Problems
```

这只会生成 State dump。

也不要按照报告章节机械建页：

```text
Background
Methods
Results
Discussion
```

这只会把 Report 拆成多个 Markdown 文件。

### Page 何时过大或过小

如果一个 Page 已经包含多个未来很可能被独立查询、彼此读取需求明显不同的 mental model，应该考虑拆分。

如果两个 Page 单独读取都缺乏完整意义，而且几乎总是一起被加载，应该考虑合并。

不要使用固定字数、固定 section 数量或固定论文数判断 Page 大小。

### 标题与开头本身就是检索界面

优先使用稳定、具体、可搜索的标题：

```text
Process Reward Models
Verifier-Guided Search
Inference-Time Scaling
```

避免：

```text
Recent Advances
Alternative Approaches
Why It Works
```

Page 开头应尽快说明主题是什么，并在有帮助时自然包含重要缩写、别名或领域术语。

不要为了检索再增加 `keywords[]`、`aliases[]` 等 schema；优先让标题、Area scope 和正文自然承担这一功能。

---

## 3. 从领域认知到 Wiki Page

### 先确定领域语义，再下钻论文

Wiki Builder 应先从 Research Landscape 确定当前 Page 要恢复什么局部 mental model，再决定是否需要读取 PaperAnalysis。

优先流程是：

```text
Approach / Finding / OpenProblem
        ↓
确定 Page 的语义骨架
        ↓
判断哪里需要更多机制、条件或实验细节
        ↓
targeted wiki-inspect
        ↓
补充 PaperAnalysis 技术材料
        ↓
回到局部领域认知
```

不要采用：

```text
大量 inspect PaperAnalysis
        ↓
重新综合整个领域
        ↓
生成新的 Wiki 结论
```

后者实际上重新运行了一次 Research。

### Page 应恢复什么

一个成熟 Page 通常需要帮助未来 Researcher恢复其中若干关键认知：

- 这个问题或路线是什么；
- 为什么它值得单独区分；
- 为什么这种方法会出现；
- 核心机制如何工作；
- 与邻近路线真正的差异在哪里；
- 当前 accepted Research State 支持什么；
- 判断在哪些条件下成立；
- 哪些 evidence 会限定或挑战结论；
- 哪里仍然存在真实 disagreement；
- 哪些论文是重要 anchors；
- 哪些 OpenProblem 真正值得继续研究；
- 哪些相关 Page / Area 可以减少进一步重新发现成本。

这些是**认知责任**，不是固定 Markdown 模板。

不要强制每个 Page 使用相同 heading。

### 优先机制与区别，而不是论文时间线

Wiki 的主要价值不在于记住论文顺序，而在于记住：

> 为什么不同技术路线存在，以及它们真正改变了什么。

常见而自然的解释关系可以是：

```text
问题
→ 既有局限
→ 核心想法
→ 机制发生了什么变化
→ 代表方法
→ accepted evidence
→ 条件 / 限制 / challenge
```

这不是固定模板，只是一种常见的认知关系。

### 保留 epistemic boundary

不要把：

- conditional finding 写成 universal claim；
- challenge evidence 隐去；
- qualification 压缩到失去意义；
- disagreement 自动整理成一致结论；
- 尚不知道原因的差异写成确定因果关系。

如果当前 State 支持：

> 在 setting A 中结果成立，而 setting B 中没有得到相同结论；

但没有建立为什么不同，就忠实保留这种差异。

> **Wiki 可以压缩知识，但不能压平分歧。**

---

## 4. 技术深度与材料取舍

Wiki 面向技术能力较强的未来 Researcher，因此可以比人类报告更直接、更高密度，也不需要承担同样多的教学式过渡。

但技术细节仍然必须服务于未来研究。

判断一个细节是否值得进入 Wiki，可以问：

> **它是否可能改变未来 Researcher 的理解或下一步研究行动？**

如果它会改变：

- 对核心机制的理解；
- 两条路线的区分；
- 对一个 Finding 成立条件的理解；
- 后续搜索术语；
- 应重新打开哪篇论文；
- 应重点验证哪个 setting 或 assumption；
- 应比较哪两条路线；
- 应继续追踪哪个 OpenProblem；

那么通常值得保留。

如果只是：

- 普通超参数；
- 不改变判断的次要 benchmark 数字；
- 大量重复 ablation；
- 实现细枝末节；
- 每篇论文的所有 limitation；

通常应该省略。

### Rich input, lean output

Wiki Builder 可以读取丰富 PaperAnalysis，但最终 Page 不应复制 PaperAnalysis。

```text
PaperAnalysis
→ 技术材料池

Wiki Page
→ 未来重新研究真正有价值的压缩认知
```

当更多细节不再改变 future Researcher 的 mental model 或研究行动时，就停止下钻。

### 局部自包含，而不是完全自包含

Page 被单独取回时，应足以让 Researcher知道：

- 它讨论什么；
- 核心机制或问题是什么；
- 当前最重要的 accepted understanding 是什么。

但不需要把整个相邻领域都重新解释一次。

如果基础认知已经由另一个 Page 稳定表达，只说明当前 Page 真正需要的依赖，然后链接过去。

---

## 5. 论文、Provenance 与 Cross-Link

### 论文服务认知

论文在语义 Page 中出现，是因为它承担具体认知作用，例如：

- 引入关键机制；
- 是某个 Approach 的代表实现；
- 提供决定性 supporting evidence；
- 提供重要 challenge / qualification；
- 暴露 material limitation；
- 是未来最值得重新打开的 literature anchor。

不要写成：

```text
Paper A 摘要
Paper B 摘要
Paper C 摘要
```

更好的关系是：

```text
领域问题 / 判断
→ 代表机制或论文
→ 条件 / challenge
→ 回到领域级含义
```

完整 retained paper corpus 由 Library-level deterministic paper index 负责。

因此：

```text
retained Paper
≠ 必须出现在 Wiki prose
```

### Retained 不等于全局重要

一个 Paper 被 retain，只说明某个历史 Run 判断它值得正式进入 Research State。

一个 Paper 在历史 Run 中被 `RETIRED`，只说明那个 Run 停止进一步调查或使用它。

不能把这种 run-local disposition 写成：

> 这篇论文在整个领域中不重要。

未来新的 Contract 完全可能重新需要它。

### 按需使用 wiki-inspect

只有 compact Wiki projection 不足以完成当前 Page 时才使用 `wiki-inspect`。

合理用途包括：

- 恢复某个代表方法的机制；
- 补充一个 accepted Finding 背后的技术条件；
- 保留 material limitation；
- 找到一个真正有价值的 paper anchor。

不要因为 PaperAnalysis 可用，就大量 inspect 论文。

Wiki Builder 在编译 accepted cognition，不是在重新进行 literature research。

### Page-level Provenance

每个 Page 应记录真正实质参与形成该页面的 Research refs。

可以包括：

- 定义机制结构的 Approach；
- 支撑重要领域判断的 Finding；
- 构成 unresolved frontier 的 OpenProblem；
- 为页面提供关键技术材料的 Paper。

不要把 Builder 查看过的全部 refs 都写进 provenance。

`contributing_refs` 的作用是：

```text
Wiki Page
→ historical accepted Research objects
```

它不是 bibliography，也不是 claim-level citation system。

不要在 Page prose 中暴露内部 stable refs。

### Cross-link 表达认知依赖

Cross-link 应该帮助未来 Researcher避免重复理解或重新发现。

好的链接应该自然说明关系，例如：

> Verifier-guided search 的效果依赖 verifier reliability；相关监督机制见 [Process Reward Models](...)。

不要仅因为两个主题“相关”就机械添加链接。

不要建立 Knowledge Graph、typed edge 或 relation schema。普通 Markdown link 足够。

---

## 6. 跨次重建的连续性

Wiki 是可重建的。

每次 build 的：

- substantive prose；
- Page provenance；
- retained-paper projection；

都应从当前 accepted Research State 重新生成。

已有 Wiki 只允许帮助保持信息架构连续性。

### 仍然合理的结构优先保留

如果已有 Area / Page 仍准确表达当前 accumulated Research cognition：

- 优先保持名称；
- 优先保持 slug；
- 优先保持原有边界。

不要因为另一个标题“更漂亮”就重命名。

稳定的导航位置本身有检索价值。

### 只有检索收益足够明显时才重组

适合重组的典型情况包括：

- 一个 Area 内已经出现多个高度独立的 mental model，研究其中一边时常常加载大量无关内容；
- 一个 Page 已经长成多个可以独立查询的问题；
- 两个 Page 几乎无法独立使用，而且总是一起加载；
- 原标题已经明显偏离领域当前 canonical terminology；
- 原有 Area / Page 边界已经无法忠实表达当前 accepted State。

结构变化的判断标准不是：

> 新方案是不是更漂亮？

而是：

> **新结构是否明显降低未来检索和重新理解的成本？**

### 旧正文永远不是知识来源

不要：

```text
Old Wiki prose
+
New Research
→ Patch New Wiki
```

应该：

```text
Current accepted Research State
→ New Wiki prose
```

旧 Wiki 可以告诉 Builder过去有哪些 Area / Page，但不能用旧 prose证明当前 substantive claim。

不要自动继承旧 `contributing_refs`；每次重新判断当前页面真正由哪些 accepted Research objects 构成。

可以概括成：

> **结构在仍然有用时保持稳定；正文始终从当前 Research State 重新生成。**

---

## 7. 信息呈现与压缩

Wiki 不是短版 Report，也不是漂亮版 JSON。

目标风格更接近：

> 高密度、模块化、可快速重新进入研究状态的技术研究笔记。

### 连续正文

适合：

- 机制解释；
- 因果关系；
- 路线演化；
- 需要细微限定的领域判断。

### 表格

适合多个路线确实在共享维度上反复比较，例如：

- 核心机制；
- training / inference behavior；
- verifier dependency；
- 适用条件；
- material constraint。

不要为了“Wiki 看起来结构化”而强制加表。

### 列表

适合平行的：

- 条件；
- 限制；
- Open Problems；
- literature anchors。

### 不追求机械完整

Wiki completeness 是**认知完整性**，不是对象覆盖率。

不要求：

```text
所有 Findings 都出现
所有 Approaches 都出现
所有 Papers 都出现
所有 PaperAnalysis detail 都出现
```

一个 Page 足够完整的标准是：

> **未来 Researcher 可以恢复这片领域的重要局部 mental model，而不用重新完成已经被接受的核心综合。**

---

## 8. 自校正构建循环

Wiki 是可重建的，并且现在拥有一个**编译器自校正循环**（非参数化自演化）。
当一次构建失败时，失败被持久化进 **Wiki Error Book**（编译器失败记忆），
形成 **Active Constraint**（协议守卫），并影响下一次构建。这不是参数学习，
也不是 Research State 自演化；accepted Research State 始终是唯一语义权威。

### 两个循环

```text
Loop A（不变）：Research Run → Completion PASS → accepted State → Wiki rebuild
Loop B（本节）：Wiki Build → Validation → Failure → Error Book →
              Current Repair → Future Active Constraint →
              Next Build → Validation → Close/Reopen
```

Loop A 由 Research 主循环拥有；Loop B 完全在 Wiki 子系统内部，不触碰
Research State、Completion gate 或 Report 生命周期。

### 权限表

| 层 | 角色 | 权限边界 |
|---|---|---|
| Research State | 语义权威 | 决定 Wiki 可以形成什么领域判断；不可被 Wiki 改写 |
| Wiki | 可重建的长期认知投影 | 正文始终从当前 accepted State 重新生成 |
| Wiki Error Book | 编译器失败记忆 | 只记录 Wiki 构建失败类别；**绝不进入** `ResearchRun` JSON 或 `WikiProjection` |
| Active Constraints | 协议守卫 | 只来自 Error Book 的 OPEN 条目；是构建提示，不是语义来源 |

### 构建生命周期

一次完整的 Wiki 构建现在遵循 Builder→Validator→publish 分离（§13）：

```text
wiki-build-context
        ↓  （projection + active constraints）
理解 accepted Landscape 与当前 OPEN 失败类别
        ↓
形成 Area / Page 草稿（复用仍然合理的现有布局）
        ↓
prepare-wiki-validation
        ↓  （Builder 提交草稿；Runtime 铸造 attempt_id 并绑定
              draft_digest + projection_digest；结构预检先跑）
  ├── 结构问题 → 记录 Error Book，attempt 状态 STRUCTURAL_BLOCKED，
  │              返回 attempt_id（不进入语义校验）
  └── 结构干净 → attempt 状态 PENDING_SEMANTIC，返回 attempt_id
        ↓
Builder 派发 wiki-validator（独立 agent，§13）
        ↓
wiki-semantic-validation-input
        ↓  （provenance-bounded per-page context，按 attempt_id 取）
独立语义校验：wiki-validator 返回 typed 语义 issues 或 clean
        ↓
submit-wiki-semantic-validation
        ↓  （wiki-validator 提交；Runtime 校验 refs/categories）
  ├── issues 非空 → Error Book 记录，attempt 状态 SEMANTIC_BLOCKED，
  │                  阻塞发布
  └── clean → attempt 状态 CLEAN，授权 Builder 发布
        ↓
publish-wiki
        ↓  （Builder 按 attempt_id 发布；Runtime 校验 stored draft 与
              projection digest 一致）
  ├── 结构/发布失败 → Error Book 记录 + repair ledger，抛出异常，
  │                  指针不移动
  └── 干净 + 已 CLEAN → 原子发布，record_clean 推进 pass_count
        ↓
  pass_count 达阈值（默认 2 次干净周期）→ 对应 Error Book 条目 CLOSED
```

Builder 与 Validator 是**两个独立 agent 角色**（§13）：Builder 持有
`prepare_wiki_validation` 与 `publish_wiki`，不持有语义校验工具；Validator
持有 `wiki_semantic_validation_input` 与 `submit_wiki_semantic_validation`，
不持有 `prepare_wiki_validation` 或 `publish_wiki`。Builder 不能自校验
（Problem A），Validator 不能构建或发布。两者通过持久化的 `attempt_id`
解耦：Builder 铸造 attempt，Validator 校验 attempt，Builder 发布 attempt。

### 信任边界（诚实声明）

语义校验的输入/输出是 typed 的：Runtime 校验每个 issue 的
`contributing_refs` 属于该 Page 草稿的 source universe，且 `category`
是已知的 SEMANTIC 类别。Runtime 不做语义判断本身——host agent 供应语义判断。

§13 角色分离后，语义校验由独立的 `wiki-validator` agent 执行，与 Builder
是不同的 agent 实例。Builder 铸造 `attempt_id` 并派发 Validator；Validator
按 `attempt_id` 取 per-page 上下文、提交 typed issues 或 clean；Builder 按
`attempt_id` 发布。三者通过持久化的 attempt 解耦，Builder 无法自校验
（Problem A）。Runtime 保证：typed I/O、对 refs/categories 的校验、
draft_digest/projection_digest 绑定、以及显式的完成状态（CLEAN / BLOCKED）。
这是一个结构化边界加上角色隔离，不是第三方人类审核。

### 发布前语义自检

语义校验由独立的 `wiki-validator` agent 执行（§13），不再是 Builder 自检。
Builder 通过 `prepare_wiki_validation` 铸造 attempt 后派发 Validator；
Validator 按 `attempt_id` 取 per-page provenance-bounded 上下文，应用
下面的语义检查，并通过 `submit_wiki_semantic_validation` 提交 typed issues
或 clean。不创建 Wiki Review artifact，不产生额外的 PASS / FAIL 文档，
不建立新的 Reviewer role——Validator 的输出就是 attempt 的 CLEAN / BLOCKED 状态。

Validator 的语义检查维度：

### 是否越过 Research State

有没有写出 accepted Research State 没有支持的：

- 新领域判断；
- 新直接比较；
- 新因果关系；
- 新 consensus；
- 新 Approach relationship；
- 新 OpenProblem？

### 是否压掉重要边界

有没有因为压缩而丢掉：

- 关键成立条件；
- material qualification；
- challenge evidence；
- disagreement；
- unresolved boundary？

### 是否组织错误

有没有把 Wiki 写成：

- 逐篇论文摘要；
- Research State 对象列表；
- Report 分章节拆页？

### 是否存在不必要重复

有没有大段背景本来可以依赖另一个 Page，却在多个 Page 中反复复制？

### 是否引入大量无关上下文

某个 Area / Page 是否已经让未来 Researcher为了研究一个问题，被迫加载大量不相关知识？

### 是否容易检索

Area scope、Page title 和开头是否使用了足够稳定、具体的领域术语，使未来 Researcher能通过正常查询找到它？

### 是否存在低价值材料

如果删掉某段内容，未来 Researcher是否仍然能够正确：

- 理解核心机制；
- 区分主要路线；
- 保留重要条件与冲突；
- 找到关键 paper anchor；
- 识别真正 OpenProblem；
- 找到必要的相关知识？

如果都不会受影响，这段内容通常应该删除或进一步压缩。

---

## 9. Builder 工作方式

Wiki Builder 的正常认知流程现在包含自校正循环，Builder 与 Validator 分离
（§13）：

```text
wiki-build-context
        ↓  （projection + active constraints）
读取 compact Wiki projection 与当前 OPEN 失败类别
        ↓
理解各 source Run 的 accepted Landscape 及其重叠与差异
        ↓
形成临时 Area / Page mental map，并参考 active constraints
        ↓
尽量复用仍然合理的现有布局
        ↓
只对需要技术深度的 Research refs 做 targeted inspect
        ↓
重新综合 Areas / Pages / cross-links
        ↓
prepare-wiki-validation
        ↓  （Builder 提交草稿；Runtime 铸造 attempt_id，绑定
              draft_digest + projection_digest，跑结构预检）
  ├── 结构问题 → STRUCTURAL_BLOCKED，记录 Error Book → 修复草稿 → 重新 prepare
  └── 结构干净 → PENDING_SEMANTIC
        ↓
Builder 派发 wiki-validator（独立 agent）
        ↓
wiki-semantic-validation-input
        ↓  （provenance-bounded per-page context，按 attempt_id 取）
Validator 返回 typed issues 或 clean
        ↓
submit-wiki-semantic-validation
        ↓  （Validator 提交；Runtime 校验 refs/categories）
  ├── issues → SEMANTIC_BLOCKED，记录 Error Book → 修复草稿 → 重新 prepare
  └── clean → CLEAN，授权 Builder 发布
        ↓
publish-wiki
        ↓  （Builder 按 attempt_id 发布）
  ├── 结构/发布失败 → Error Book 记录 + repair ledger → 修复 → 重新发布
  └── 干净 → 原子发布，record_clean 推进 pass_count
```

Builder 负责构建与发布，不负责语义校验；Validator 负责语义校验，不负责
构建或发布。两者通过持久化的 `attempt_id` 解耦。Builder 不能自校验
（Problem A），Validator 不能构建或发布。

Area / Page plan 是 Builder 的临时认知结果，不需要持久化。

不要把 Area / Page 规划升级成新的 Wiki semantic work product，也不要创建 Wiki Brief、Wiki Session、Wiki Topic、Wiki Claim 或独立 Wiki lifecycle。Wiki Builder 的语义工作应尽量在一次可重建的构建过程中完成。

### Error Book 不是语义来源

Error Book 条目是协议守卫，不是知识。它们告诉 Builder 过去哪些失败类别反复出现，
但不提供任何领域判断。一个 CLOSED 条目不再注入构建上下文（§18）。
旧 Wiki 正文同样只是布局连续性，不是语义来源。

### 失败驱动，不是参数学习

自校正循环是**非参数化**的：它通过外部持久记忆（Error Book）和失败驱动的
约束激活来改进未来构建，而不是通过更新模型参数。accepted Research State
始终是唯一语义权威；Error Book 只在 Wiki 编译器层工作。

最终边界始终是：

> **Claude 负责组织和压缩 accepted research cognition；Python 负责保证路径、链接、provenance、论文索引、Error Book 生命周期和发布过程在机械上正确。**
