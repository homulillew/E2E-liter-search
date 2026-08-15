# ADR12 v0.4 Delta Spec
## Report Information Architecture Fidelity / 报告信息架构保真

**状态：FROZEN**  
**版本：v0.4 Delta**  
**冻结日期：2026-08-16**  
**作用范围：PaperSearch / `literature-research` Skill 的报告交付阶段**

---

# 0. 冻结结论

本 Delta 冻结以下核心设计：

> **Report Constructor 不仅负责设计读者认知路径，也负责把具有导航价值的认知分组编译成读者可见的文档层级。**

> **Report Brief 必须保真携带这一层级；Writer 负责语言实现，不得重新裁决层级、顺序和归属。**

> **Python Runtime 不判断什么层级“更好”，只验证 Manuscript 是否忠实实现 Constructor 已经决定的层级。**

核心实现选择：

```text
ReportBrief.sections
+
required outline_depth
```

明确不采用：

```text
递归 subsections
独立 heading_plan
Heading / OutlineNode / ParentId 等新 Report Domain
```

---

# 1. 背景与实验依据

最新 clean-room E2E 的 Research 与 Delivery 主链已经表现出良好的研究覆盖、证据纪律和一次性 Reader / Integrity 通过能力。

剩余最明显的产品问题是：

```text
报告语义骨架较强
但文档信息层级偏扁平
```

结构反事实实验保持 Research semantics、论文集合、研究数字和主要证据关系不变，只重新组织：

- H2/H3/H4；
- 宏观体裁；
- 章节归属；
- 摘要、横向比较、结论；
- reader-facing citation 表示；

结果显著改善。

关键发现：

```text
Constructor 已经在 argument_flow 中形成：
问题
→ 子机制 A
→ 子机制 B
→ 子机制 C
→ 综合判断

但 Report Brief 只把这一结构保存成字符串。

Writer 因而必须重新猜：
某一步是 H3？
H4？
粗体段首？
普通段落？
```

因此最早错误层不是 Research、Writer 或 Renderer，而是：

```text
Constructor → Report Brief
```

之间发生了**文档信息架构的有损传递**。

---

# 2. 目标

v0.4 只解决已经被 E2E + A/B 实验明确证明的问题：

1. 保留 Constructor 已经形成的文档层级；
2. 明确 Constructor / Writer 对文档结构的权责；
3. 让 Runtime 验证结构实现忠实性；
4. 让 Reader 检查实际读者可扫描性；
5. 将机器审计 locator 从 reader-facing citation 中移除。

本 Delta 不试图重新设计整个 Report Pipeline。

---

# 3. 非目标

本版本明确不新增或重构：

```text
ResearchRun
Research Domain
Completion Checker
DeliveryBasis
Candidate Closure
Frontier Challenger
Report FSM
ReaderModel
CognitiveGraph
Heading Entity
Outline Entity
Section ID
Parent ID
PresentationType Enum
QualityScore
ReaderPass
IntegrityPass
RepairTarget
pending_action
Integrity Auditor / Certifier 双层架构
reader_surface_digest / evidence_digest
```

这些问题没有被本次实验充分证明需要修改。

---

# 4. 核心架构原则

## 4.1 单一报告语义中间层

仍然保持：

```text
Research State
    ↓
Report Constructor
    ↓
Report Brief
    ↓
Writer
    ↓
Manuscript
```

`Report Brief` 继续是：

> Research State 与 Manuscript 之间唯一的报告语义中间层。

不得新增平行的 `HeadingPlan`、`OutlinePlan` 或第二份结构权威。

## 4.2 结构属于 Delivery semantics

以下内容属于 Constructor 的语义裁决，而不是 Renderer 的排版工作：

- 什么先讲；
- 什么后讲；
- 哪些内容属于同一认知组；
- 哪些对象是平行关系；
- 哪些内容值得成为读者导航节点；
- 哪些内容只是普通论证步骤；
- 哪些比较应被集中到同一章节；
- 报告在哪些位置建立背景、展开主体、综合比较与闭合。

因此：

> **文档层级不是美化；它是交付语义的一部分。**

## 4.3 认知步骤不等于导航节点

`argument_flow` 可以包含很多推理步骤，但不意味着每一步都必须成为标题。

只有满足以下条件的认知单元才应成为导航节点：

> 专业读者在之后扫描、回访、比较或定位报告时，值得通过目录/标题直接找到它。

禁止形成：

```text
一篇论文 = 一个 H4
一个 argument_flow step = 一个 H4
```

---

# 5. Report Brief Schema Delta

当前：

```python
@dataclass(slots=True, frozen=True, kw_only=True)
class ReportBriefSection:
    title: str
    purpose: str
    reader_takeaway: str
    argument_flow: str
    requirement_refs: tuple[str, ...] = ()
    research_refs: tuple[str, ...] = ()
    material: tuple[BriefMaterial, ...] = ()
    evidence_boundary: str | None = None
```

v0.4：

```python
@dataclass(slots=True, frozen=True, kw_only=True)
class ReportBriefSection:
    title: str
    purpose: str
    reader_takeaway: str
    argument_flow: str

    outline_depth: int

    requirement_refs: tuple[str, ...] = ()
    research_refs: tuple[str, ...] = ()
    material: tuple[BriefMaterial, ...] = ()
    evidence_boundary: str | None = None
```

`outline_depth` 为**必填字段**，不得提供默认值。

---

# 6. `outline_depth` 语义

H1 始终是整份报告标题，不属于 `ReportBrief.sections`。

定义：

```text
outline_depth = 0
→ 正文最高级导航节点
→ Markdown ##

outline_depth = 1
→ 其下主要领域对象 / 问题簇
→ Markdown ###

outline_depth = 2
→ 局部机制簇 / 比较簇
→ Markdown ####
```

未来 Runtime 不应把最大深度永久锁死为 2。

Runtime 只要求：

```text
outline_depth >= 0
```

专业技术调研通常控制到 H4，是 `REPORT_CONSTRUCTION_GUIDE` 的质量规范，不是 Python 的永久业务真理。

---

# 7. 隐式有序树不变量

`ReportBrief.sections` 仍然是一个**扁平有序 tuple**。

父子关系由：

```text
顺序 + outline_depth
```

唯一决定。

Runtime MUST 验证：

```text
1. sections 非空；
2. 第一个 section.outline_depth == 0；
3. 所有 outline_depth >= 0；
4. 相邻节点向下进入更深层时，最多增加 1；
5. 可以任意向上回退；
6. 不允许跳级。
```

合法：

```text
0 → 0
0 → 1
1 → 1
1 → 2
2 → 2
2 → 1
2 → 0
```

非法：

```text
0 → 2
1 → 3
```

Runtime 不判断 `Route A` 应该是 depth 0 还是 depth 1；这属于 Constructor 的语义权。

---

# 8. 拒绝的替代方案

## 8.1 不采用递归 `subsections`

原因：

- 会把重语义 Section 递归化；
- 容易演化成文档 AST / Cognitive Graph；
- JSON 生成、validation、repair、diff 和调试复杂度上升；
- 当前问题不需要这种复杂度。

## 8.2 不采用独立 `heading_plan`

原因：

- 会产生第二份结构权威；
- 必须增加映射；
- 可能与 Brief 冲突；
- 若不进入 `brief_digest`，认证关系错误；
- 若进入 `brief_digest`，本质上就是 Brief 的一部分。

因此：

> **结构必须直接属于 Report Brief。**

---

# 9. 新增 `REPORT_CONSTRUCTION_GUIDE.md`

新增正式文件：

```text
references/REPORT_CONSTRUCTION_GUIDE.md
```

角色关系：

```text
REPORT_QUALITY_STANDARD
→ 定义最终产品质量

REPORT_CONSTRUCTION_GUIDE
→ 指导 Constructor 如何从 Research State 构造 Report Brief

REPORT_WRITING_GUIDE
→ 指导 Writer 如何实现 Brief

REPORT_REVIEW_GUIDE
→ 指导 Reader 检查真实阅读效果

RESEARCH_INTEGRITY_GUIDE
→ 指导 Integrity 检查研究忠实性
```

Construction Guide SHOULD 保持轻量，只指导 Constructor：

1. 选择专业宏观体裁；
2. 分离 Research taxonomy 与 Report taxonomy；
3. 判断哪些内容属于同一认知组；
4. 判断哪些认知组值得成为导航节点；
5. 恢复必要解释步骤而不增加 Research semantics。

---

# 10. 专业技术调研的宏观体裁

强默认：

```text
摘要
领域概览
主体综合
横向比较（适用时）
开放问题（适用时）
结论
```

条件性：

```text
最新进展与趋势
研究范围与证据说明
方法说明
```

不得由 Python 固定标题。

当默认槽位不适用时，可继续使用现有 `intentional_omissions` 说明原因。

---

# 11. Research taxonomy 与 Report taxonomy 分离

Research State 中：

```text
Approach Families
Findings
Open Problems
```

是研究语义结构。

它们是报告材料，不自动成为 H2。

冻结原则：

> **覆盖某条技术路线 ≠ 必须把该路线写成一级章节。**

---

# 12. Writer 权责冻结

Writer 继续拥有：

```text
语言实现
段落组织
句式选择
标题自然措辞
表格/列表/正文的具体表达
```

Writer 不拥有：

```text
section 层级裁决
section 顺序裁决
父子归属裁决
宏观体裁重构
Research taxonomy 重解释
```

冻结规则：

> **Writer 可以改标题措辞，但不能重新决定标题层级。**

如果 Writer 认为 Brief 的层级设计不成立：

```text
BriefInsufficient
→ return to Constructor
```

---

# 13. Manuscript 结构忠实性不变量

新增 deterministic validation：

```text
Brief visible-outline signature
==
Manuscript visible-outline signature
```

只比较：

```text
heading count
heading order
heading depth
```

不比较标题文字。

若 Writer 将 Brief 要求的 heading 压成粗体段首，Runtime 必须拒绝。

---

# 14. Markdown Outline Parser

禁止用脆弱的单行正则直接判断结构。

Parser 至少必须：

- 正确忽略 fenced code block 中的 `###`；
- 正确识别 ATX headings；
- 排除报告 H1；
- 将 H2 → depth 0，H3 → 1，依次类推；
- 复用现有“Manuscript 不得自带 References/Bibliography”的规则；
- 与 Brief signature 比较。

Python 只验证结构实现，不解释标题语义。

---

# 15. 认证关系

不新增：

```text
StructurePass
OutlinePass
```

`outline_depth` 直接属于 `ReportBrief`，自然进入：

```text
brief_digest(brief)
```

任何结构变化都会得到新的 `brief_digest`，并沿用现有失效关系：

```text
Brief change
→ Manuscript correspondence stale
→ Reader PASS stale
→ Integrity PASS stale
```

无需新认证理论。

---

# 16. Delivery Session Schema

`report_session.json`：

```text
schema version 2 → 3
```

旧 schema v2 Brief 不得静默补：

```text
outline_depth = 0
```

迁移规则：

```text
ResearchRun/state.json
→ 不受影响

DeliveryBasis
→ 不受影响

旧 report_session schema v2
→ 不作为当前 certified session 继续使用
→ 必须重新构造 Report Brief
```

---

# 17. Runtime API

`put-report-brief` JSON schema 增加：

```json
{
  "sections": [
    {
      "title": "...",
      "purpose": "...",
      "reader_takeaway": "...",
      "argument_flow": "...",
      "outline_depth": 0
    }
  ]
}
```

`outline_depth`：

```text
required
integer
>= 0
```

Runtime API 文档必须同步。

---

# 18. Reader Gate：相邻产品修复 A

不增加新 Runtime phase。

仍保持：

```text
Phase 1 — Blind Read
Phase 2 — Brief Attribution
```

但 `REPORT_REVIEW_GUIDE.md` 中，Phase 1 MUST 先执行：

```text
Visible Outline Scan
```

然后才完整冷读。

Reviewer 必须区分：

> **可理解性 ≠ 可扫描性。**

并比较：

```text
Visible Heading Tree
vs
Reviewer Reverse Outline
```

用于同时发现：

- 欠结构化；
- 过度结构化。

---

# 19. Citation Reader Surface：相邻产品修复 B

正式 CitationReference 继续保留：

```text
paper_ref
locator
```

但 reader-facing 正文统一：

```text
[n]
```

不得再渲染：

```text
[n, section: ...]
[n, appendix: ...]
[n, page: ...]
```

原则：

> **机器审计信息不能泄漏到读者界面。**

Locator 继续保留在：

```text
CitationReference
ResolvedCitation
Integrity review input
Delivery session / capture
audit result
```

---

# 20. Reader Preview

建议提供 deterministic reader projection：

```text
Structured Manuscript
    ↓
Reader Preview
```

将：

```text
{{cite:id}}
```

渲染为：

```text
[n]
```

Reader 不应读取内部 citation token。

该 projection：

- 不增加内容；
- 不重新解释语义；
- 不成为新 authority；
- 不需要独立 certification；
- Reader PASS 仍绑定源 `manuscript_digest`。

---

# 21. Contract Builder 边界

Research Contract SHOULD 表达：

```text
必须回答什么
必须覆盖什么
目标受众
交付物
```

除非用户明确要求版式，否则 SHOULD NOT 把：

```text
覆盖主要技术路线
```

自动翻译成：

```text
报告按技术路线逐章组织
```

冻结原则：

> **Research Contract 决定必须回答什么；Report Brief 决定怎样组织这些答案。**

---

# 22. 测试矩阵

## 22.1 Report Brief validation

必须测试：

```text
PASS:
[0]
[0,0]
[0,1]
[0,1,2,1,0]

FAIL:
[]
first depth != 0
negative depth
0→2
1→3
non-integer depth
missing outline_depth
```

## 22.2 Codec / session

必须测试：

```text
outline_depth round-trip
brief_digest changes when depth changes
schema v3 persistence
schema v2 session rejected / requires rebuild
```

## 22.3 Manuscript outline fidelity

必须测试：

```text
matching H2/H3/H4 sequence → PASS
same headings but wrong depth → FAIL
missing heading → FAIL
extra heading → FAIL
reordered heading structure → FAIL
bold pseudo-heading replacing required heading → FAIL
```

## 22.4 Markdown parser

必须覆盖：

```text
fenced code block 中的 ### 不算 heading
H1 title ignored
H2+ mapped correctly
```

## 22.5 Certification

必须证明：

```text
outline_depth change
→ new brief_digest
→ prior Reader PASS stale
→ prior Integrity PASS stale
```

同时证明：

```text
ResearchRun unchanged
DeliveryBasis unchanged
```

## 22.6 Citation rendering

必须测试：

```text
locator exists
→ reader output still [n]

audit result
→ locator preserved
```

## 22.7 Reader guide regression

至少加入：

```text
Under-structured:
重要机制只用粗体段首

Over-structured:
每篇论文一个 H4
```

---

# 23. E2E 回归

v0.4 实现后至少使用：

```text
A. 当前 Agent Search clean-room E2E
B. 历史 KV Cache product-quality bad case
```

重点验证：

```text
1. Constructor 明确输出层级；
2. Writer 实现层级；
3. Reader 能检查可扫描性；
4. Locator 不再进入正文；
5. Report Brief 改结构会正确使下游认证失效；
6. 不引入新的 Research Domain / Report FSM。
```

---

# 24. 验收条件

只有全部满足才算 v0.4 完成：

```text
[ ] ReportBriefSection 有 required outline_depth
[ ] Brief structural validation 生效
[ ] put-report-brief API 同步
[ ] report session schema v3
[ ] Writer 无权改变结构层级
[ ] Manuscript outline fidelity validator 生效
[ ] Markdown heading parser 不被 code fence 误导
[ ] Construction Guide 正式加入 Skill
[ ] Quality/Writing/Review Guide 职责重新校准
[ ] Reader Phase 1 有 visible-outline scan
[ ] reader-facing citation 只显示 [n]
[ ] locator 保留在 audit surface
[ ] brief_digest 自动绑定结构变化
[ ] 现有 ReaderPass / IntegrityPass 机制不变
[ ] ResearchRun / Completion / DeliveryBasis 不变
[ ] 全量测试通过
[ ] E2E 回归通过
```

---

# 25. 明确禁止的实现偏移

不得借本次修改新增：

```text
HeadingPlan
OutlinePlan
OutlineNode
HeadingNode
DocumentTree
ReportStructure entity
Section stable ID
Parent stable ID
Report lifecycle mode
Structure PASS artifact
新的 RepairTarget
新的 Report FSM
Quality score
固定技术调研章节 Enum
```

也不得：

```text
把所有 argument_flow step 自动转成 heading
把所有 paper 自动转成 H4
在 Python 中硬编码“摘要/领域概览/结论”
```

---

# 26. 最终架构闭环

```text
Research State
        ↓
Report Constructor
        │
        ├─ 选择材料
        ├─ 设计认知路径
        ├─ 分组
        ├─ 决定导航节点
        └─ 决定 outline_depth
        ↓
Report Brief
        │
        ├─ semantic content
        ├─ cognitive flow
        └─ document hierarchy
        ↓
Writer
        │
        ├─ language realization
        └─ title wording
        ↓
Python structural invariant
        │
        └─ outline signature fidelity
        ↓
Reader Preview
        ↓
Reader Gate
        ├─ visible outline scan
        └─ full cold read
        ↓
Integrity Gate
        ↓
Citation Renderer
        ├─ reader surface: [n]
        └─ audit surface: exact locator
        ↓
Final Report
```

---

# 27. 冻结原则

> **结构不是排版，而是交付语义。**

> **认知步骤不等于导航节点。**

> **Research taxonomy 不自动成为 Report taxonomy。**

> **Constructor 决定结构；Writer 实现结构；Python 验证结构忠实性。**

> **报告蓝图负责保真传递认知与文档结构；写作者负责实现，而不是重新推断构造器已经完成的结构裁决。**

> **机器审计信息不能泄漏到读者界面。**

> **固定宏观体裁是专业默认，不是 Runtime 模板。**

> **一个新语义事实，一个新角色规范，一个新机械不变量。**

---

# 28. 冻结状态

```text
ADR12 v0.4 Delta:
FROZEN

CORE:
ReportBriefSection.outline_depth
REPORT_CONSTRUCTION_GUIDE
Writer structure authority restriction
Manuscript outline fidelity invariant

ADJACENT PRODUCT FIXES:
Reader visible-outline scan
Compact reader citation surface

OUT OF SCOPE:
Research / Completion / Integrity architecture expansion
```

下一步：

```text
v0.4 Delta Spec
        ↓
Claude Code implementation prompt
        ↓
independent implementation branch
        ↓
code review
        ↓
E2E regression
```
