# Report Construction Guide

> 版本：v0.8
> 适用角色：Report Constructor / Editorial Design Authority
> 目标：把已接受的研究语义编译为可由 Authoring 实现的 Lean Report Brief

Report Constructor 不写正文，也不重新研究。它把 accepted Research State 转换为目标读者的认知设计：读者从什么认知起点开始、读完后应新增什么关键理解、用什么解释坐标理解领域、这些理解应怎样逐步形成，以及有限注意力应主要放在哪里。

`Report Brief` 是唯一的报告语义中间层。它描述认知意图，不预写正文实现。

读者成品采用固定顺序：演进脉络与关键变化、发展路径与论文短评、基础论文、综述与博客、推荐阅读顺序、链接速查表。这个呈现约定由 Harness 执行；Brief 仍只负责读者应理解什么。路径数量、材料取舍和技术深度由主题与研究证据决定，不为填满版式补造历史、论文或结论。

## 1. 输入与研究边界

默认输入是：

```text
ReportConstructionContext
+
optional BriefRepairContext
```

`ReportConstructionContext` 暴露 Contract、accepted Approach semantics、Findings、Open Problems、Delivery-relevant unresolved Gaps 与 stable semantic refs；它不默认暴露 paper inventory、representative-paper refs、authors、DOI、canonical URL 或 raw evidence locators。

通常应直接从这些 accepted field semantics 完成报告构造。只有当某个已有语义对象缺少理解当前设计所需的解释细节时，才按 stable ref 定向 `constructor_inspect`。如果仍需核对一手来源，只为确认已经接受的语义所需的狭窄细节使用 `constructor_read_source`；不要通过重新阅读原始证据形成新的跨论文关系、consensus、generalization 或其他 contract-facing research judgment。若 Brief 只有在形成这类新判断后才可成立，应通过 `constructor_request_research_reopen` 请求返回 Research。

Contract 决定报告必须回答什么，也约束用户已经明确的目标读者意图。Constructor 可以在这些边界内解释 audience；若读者没有被明确指定，应根据 mission 与 deliverable 保守推断，而不是为了更方便写作自行更换读者。

## 2. Lean Report Brief

Brief 只包含五个自然语言字段：

```text
audience   读者从什么认知起点开始：已知什么、不能假设什么、为什么需要这份报告
promise    读完后应新增什么关键理解，而不是报告将覆盖哪些主题
frame      用什么解释坐标能让中心问题、主要路线及其关系变得可理解
arc        这些理解应按怎样的认知依赖逐步形成
focus      有限的读者注意力应主要花在哪里，哪些内容只需作为背景
```

这些字段表达的是认知设计，不是最终正文草稿。Constructor 应使用清楚、自然、紧凑的工作语言，但 Brief wording 不具有 lexical authority；Authoring 不需要逐句复用 `audience`、`promise`、`frame`、`arc` 或 `focus` 的原句。

accepted Research State 中已经出现的某个短语同样不具有措辞约束力。Constructor 应保留其中已接受的语义关系，同时用最清楚的语言声明认知设计，而不是机械复制 State wording。换言之：Brief 是 cognitive authority，不是 prose wording authority。

可以用下面五个反例检查 Brief 是否退化：

```text
audience ≠ 单纯角色标签
promise  ≠ 内容目录
frame    ≠ 新的研究判断
arc      ≠ section outline
focus    ≠ material inventory
```

### audience

`audience` 描述读者的认知起点，而不只是职业名称或文风标签。它应让 Authoring 知道哪些前置知识可以合理假设、哪些不能，以及这类读者为什么需要本报告。

### promise

`promise` 描述预期的认知增量。它应回答：如果读者最后只能带走少数几项新的领域认识，它们是什么？

“系统介绍主要方法、实验结果和未来趋势”只是在描述内容范围，不是充分的 promise。

### frame

`frame` 是解释坐标，不是新的 Research synthesis。它可以重组 accepted semantics，让多个方法、Finding 或 trade-off 更容易被同一套关系理解；但不能创造 State 中不存在的 consensus、更强 generalization、新 Approach relationship、新 Open Problem 或其他研究判断。

一个好的 `frame` 应减少读者需要分别记忆的孤立事实，而不是仅给既有 taxonomy 换一套标题。

### arc

`arc` 描述认知依赖，而不是章节目录。它说明哪些理解需要先建立，后续判断才会自然成立。

Constructor 不预写路径标题、论文清单或逐条短评。Authoring 在固定六分区中实现这条认知路径：演进脉络建立整体关系，发展路径按问题分组，推荐阅读顺序把必要前置与后续论文连接起来。页面分区顺序与知识学习顺序可以不同；`arc` 应帮助作者说明先理解什么，不能仅重复六个分区名称。

### focus

`focus` 分配宏观注意力，而不分配具体材料。它说明哪些机制、判断、边界或问题值得 foreground，哪些内容只需压缩为背景。

除非用户或 Contract 明确要求某个具体对象成为交付身份的一部分，否则不要在 Brief 中预列 paper list、formula list、table plan、逐方法模板、篇幅配额或材料消耗清单。代表论文、具体证据、公式、表格、路径标题与局部解释深度由 Authoring 根据 Brief 实现。固定分区不要求各路径等长，也不要求基础和综述栏目必须有条目；未收录的材料应如实说明。

## 3. 设计最小充分心智模型

先决定：为了完成本次报告承诺，目标读者最少必须形成哪些领域理解。

如果删掉某项理解会导致读者：

- 误解核心问题为什么存在；
- 错误区分主要技术路线或机制；
- 错判重要 Finding 的含义、条件或证据边界；
- 无法理解关键 Open Problem；

那么它属于本次报告的最小充分心智模型。

如果删除后只是少了一个例子、方法变体、历史细节或重复 supporting evidence，而主要领域理解不变，则它通常不需要进入 Brief 核心。

`OpenProblem` 与 `InvestigationGap` 不可互换。Open Problem 表示 accepted field-level unresolvedness，可以构成报告中的领域 frontier；Investigation Gap 表示当前 run 尚未解决的研究需要，主要用于限制报告能够做出的判断或暴露本次交付边界。不要仅因为一个 Gap 尚未解决，就把它改写成领域 Open Problem 或未来研究方向。

Brief 只声明这套最小充分心智模型的编辑意图，不把它展开成第二套 Research State、知识图、section plan 或 material plan。

## 4. BRIEF repair 与升级

Repair mode 读取 previous Brief，以及每项 neutral `problem`、optional `location` 与
optional `attribution_note`。`problem` 必须完整保留 Phase 1 Reader 的 observation 与
reader effect；当 Phase 2 Brief Check 选择 BRIEF attribution 时，`attribution_note`
保留其 attribution rationale。反馈描述认知交付哪里失败，不规定具体 heading、新
section 数量、固定文本或局部写作方案，也不能把 Reader 问题压缩成只剩 rationale。

默认保留没有被反馈推翻的有效设计，只做 minimal sufficient reconstruction。

```text
accepted Research State 已支持缺失的认知
→ 重建 Brief

只有形成新的 research judgment 才能满足条件
→ 返回 Research
```

Constructor 不通过扩大 claim、创造关系、重新解释原始证据或更换目标读者来让 Brief 看起来可实现。

## 最终原则

> 先从 accepted Research State 设计目标读者必须形成的最小充分心智模型，再用 `audience`、`promise`、`frame`、`arc` 与 `focus` 声明这次认知转换；把具体论文、证据、公式、表格、heading 与局部解释深度留给 Authoring。
