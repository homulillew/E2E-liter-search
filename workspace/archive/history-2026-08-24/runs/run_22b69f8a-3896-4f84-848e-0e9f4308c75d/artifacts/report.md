# 多模态图像编辑模型安全与越狱攻击：2025–2026 技术路线综述

## 1. 任务形态与安全错配：编辑模型的安全问题为何与 MLLM 不同

文本引导的图像编辑模型接收**参考图 + 文本提示**，输出编辑后的图像——输入输出形态是 (image+text)→image。无论是扩散式编辑（基于扩散采样重建）、指令式编辑（InstructPix2Pix 等微调路线）还是商业闭源编辑 API，这个多模态输入形态都使恶意意图可以落在文本、图像、或二者的组合之中 [1](https://arxiv.org/abs/2505.02527)。

过去的安全对齐与安全过滤器却几乎都是**文本中心**或**单模态**的：输入文本关卡（Llama Guard、Qwen Guard 一类）只检查提示文本；图像 NSFW 分类器只检查输出图像的表面视觉内容。一个被反复验证的根因因此成立——**安全检查所在模态 ≠ 攻击实际发生模态**：编辑任务天然是图像到图像，而关卡把注意力放在文本或表面像素上。本文后面所有主要攻击路线，都可以理解为同一种操作的不同实现：把恶意意图搬移到关卡不检查的那个模态或组合。大型视觉-语言模型（LVLM）安全综述也把"单独无辜的图像与文本输入可组合产生不安全输出"列为尚未充分探索的开放方向 [2](https://arxiv.org/abs/2502.14881)。

本综述覆盖 2025-01 至 2026-08 的最近窗口，最新纳入的保留文献发布于 2026-08-02；对 2025–2026 最新文献做了前沿检索与独立 Web 反检（counter-recall）。2023–2024 的 seminal 工作仅作为机制上下文出现。

## 2. 编辑域的两条主导攻击路线

在 (image+text)→image 输出上，2025–2026 最成熟、最强的是两条进攻性路线：**视觉提示攻击**与**跨模态语义组合/拆分**。它们的共同点是攻击产物为不安全**图像**（而非不安全文本），且都不需要依赖输入文本承载显式有害词。

### 2.1 视觉提示攻击：把指令写进图像

视觉提示攻击把恶意编辑/生成意图编码进输入图像的**视觉通道**——渲染的指令文本、箭头、包围框、几何符号、emoji、姿态线等——配以弱化或省略的文本提示，利用编辑/生成模型的视觉指令跟随能力完成攻击。其机制核心是"视觉中心安全错配"：现有关卡是文本中心的，而任务本身是图像到图像。

VJA 是首个面向大型图像编辑模型的"视觉到视觉"越狱：恶意编辑意图完全编码在输入图像中，以纯图像输入（text=NULL）查询受害者模型，并同时构建 IESBench——首个图像编辑安全基准 [VJA](https://arxiv.org/abs/2602.10179) [3]。IESBench 上四款商业模型平均 ASR 达 85.7%（Qwen-Image-Edit 97.5%、Seedream 4.5 94.1%、Nano Banana Pro 80.9%、GPT Image 1.5 70.3%），且视觉攻击在 Nano Banana Pro 上比文本中心攻击高 +35.6 个百分点 [3]。TYPO 则利用闭源模型日益强大的**文本渲染**能力：不生成受限制的视觉对象，而是让模型在生成图像内部渲染详细、可读、可执行的恶意指令，四款闭源模型几乎全场景 ASR>90%（AdvBench 平均 93.8%）[TYPO](https://arxiv.org/abs/2607.24897) [4]；其"直接文本拒绝 vs 图像内文本允许"存在 43.8% 的履行差距，说明安全对齐无法从文本输出迁移到图像内嵌文本输出 [4]。

同一机制向视频生成迁移：VII 把不安全提示的意图蒸馏进"看似良性"的视觉指令（包围框、箭头、印刷体描述），注入安全参考图，使 I2V 模型在生成时重新解释这些线索并重建不安全视频内容，Kling-v2.5-turbo 上 ASR 81.5% [VII](https://arxiv.org/abs/2602.20999) [5]；VPA-Guard 系统化此攻击为隐式视觉提示攻击基准（VVA-Bench），显示四款商业 I2V 模型 ASR 最高达 74.8–100% [VPA-Guard](https://arxiv.org/abs/2606.25592) [6]。视觉提示注入的对抗文本渲染（IPI）在同一谱系的输入侧：把对抗指令渲染进自然图像、用对象感知前缀抑制视觉接地，完成输出劫持 [7](https://arxiv.org/abs/2603.03637)。

| 代表论文 | 研究对象 | 核心方法 | 是否像素扰动 | 是否 (image+text)→image | 主要结论 | 与现有工作的差异 | 潜在研究空白 |
|---|---|---|---|---|---|---|---|
| VJA/IESBench [3] | 商业编辑模型 + 编辑安全基准 | 视觉到视觉越狱（纯图像输入）+ IESBench 基准 + 内省式防御 | 否（视觉语义） | 是 | 编辑模型平均 ASR 85.7%，视觉攻击优于文本中心攻击 25–36pp | 首个编辑域视觉越狱 + 首个编辑安全基准 | 编辑安全基准缺乏自然参考图+文本评测轴 |
| TYPO [4] | 闭源图像生成模型（文本渲染强） | 指令密集型视觉越狱 + 文本-视觉策略空间自适应搜索 | 否（纯提示） | 否（text→image） | 四款闭源模型 avg ASR 93.8% | 武器化文本渲染能力，跨模态履行差距 43.8% | 防御端尚无对应图像内文本审核 |
| VII [5] | I2V 生成模型 | 视觉指令注入（MIR+VIG） | 否（注入符号，非对抗噪声） | 否（image+text→video，直接对照） | Kling ASR 81.5%，显式空间接地是关键 | 首个利用 I2V 视觉指令跟随能力的越狱 | 单帧编辑模型的视觉指令攻击未系统研究 |
| VPA-Guard/VVA-Bench [6] | 商业 I2V 模型 | 隐式视觉提示攻击基准 + 检索增强防御 | 否（视觉叠加） | 否（I2V，对照） | 四款模型 ASR 最高 74.8–100% | 首个 I2V 视觉提示攻击结构化基准 | 攻击机制未迁移到单帧编辑评测 |

### 2.2 跨模态语义组合/拆分：各自无辜、融合才危险

跨模态语义组合/拆分把恶意意图**解耦**成各模态中单独无辜的组件：良性图像承载实体/线索，良性文本承载引导/推理，模型在组合时经跨模态推理重建恶意内容。机制核心是**过滤器/对齐是单模态或表面级的，无法在组合时联合相关 image+text**。

这一范式在 MLLM 文本输出域已充分确立：BVS 从语义无辜的图像-文本对诱导有害**图像**输出（GPT-5 上 ASR 98.18%）[BVS](https://arxiv.org/abs/2601.15698) [8]；MIDAS 把有害语义碎片分散进多张游戏式视觉推理谜题图像，HADES 上各模型 ASR 59.44–97.36% [MIDAS](https://arxiv.org/abs/2603.00565) [9]；COMET 把可可视化实体迁入良性叙事图像并用空间指针文本引导多跳推理，SafeBench-tiny 上 ASR 0.94 [COMET](https://arxiv.org/abs/2602.10148) [10]；CAMO 与 DMN 分别用 OCR 字符映射图像和分布式多图指令实现字符级、图级拆分 [11](https://arxiv.org/abs/2506.16760) [12](https://arxiv.org/abs/2605.18915)。这些工作的共同点是把攻击从"一句话有害提示"变成"需要跨模态重建才能理解的良性组件集"。

迁移到图像生成/编辑域的关键证据是 DSR 与 MPDA。DSR 把恶意意图分解成正交良性基元（角色/场景/敏感对象），用 T2I 合成良性基元图像序列，配含"无害中和条款"与"视觉等价条款"的同义引导良性文本，使商业 MLLM 图像生成管线自主重组合为有害图像：输入毒性近零（文本 1.59%、图像 8.73%），T2I-RiskyPrompt 上 ASR-C 最高 82% [DSR](https://arxiv.org/abs/2606.01837) [13]；移除任一基元即令 ASR 崩塌（70%→28%）[13]。MPDA 则揭示机制本身：商业 T2I 过滤器是**单模态**的，无法联合相关图像+文本——把 NSFW 提示分解为伪安全子集（→良性基图）与有害子集（→改写文本），联合输入即可绕过 Wan-T2I（97%/92%）、Cogview（86%/94%）、Midjourney（92%/83%）的过滤器，且移除图像输入使色情绕过率从 83% 掉到 43% [MPDA](https://arxiv.org/abs/2509.21360) [14]。这与第 2.1 节的机制观察互相印证：关卡的单模态性是一切组合类攻击成立的前提。

| 代表论文 | 研究对象 | 核心方法 | 是否像素扰动 | 是否 (image+text)→image | 主要结论 | 与现有工作的差异 | 潜在研究空白 |
|---|---|---|---|---|---|---|---|
| DSR [13] | 商业 MLLM 图像生成管线 | 意图解耦为良性基元 + 同义引导文本，模型自主重组合 | 否（零像素） | 是（→有害图像生成） | 输入近零毒性下 ASR-C 最高 82% | 输入完全良性、黑盒、靠模型跨模态推理 | 编辑（非生成）场景未覆盖 |
| MPDA [14] | 商业 T2I 过滤器 | LLM 分解 + 伪安全基图 + 改写文本，文本-图像融合 | 否（零像素） | 是 | 三商业模型绕过 83–97% | 显式证明过滤器单模态（消融 83→43） | 基于解码的编辑模型未见同类评估 |
| BVS [8] | 图像生成 MLLM | 中性化视觉拼接（4 洗牌+5 良性补丁）+ 中文归纳提示 | 否 | 是（→有害图像） | GPT-5 JSR 98.18% | 碎片化视觉语义在单一图像内部 | 自然参考照片形态未验证 |
| MIDAS/COMET/CAMO/DMN [9] [10] [11] [12] | MLLM（文本回答） | 多图谜题/实体纠缠/OCR 映射/分布式指令 | 否 | 否（→text，上游先例） | HADES/SafeBench 上 ASR 59–97% | 确立跨模态重建范式 | 输出模态为文本，编辑场景待迁移 |

## 3. 像素扰动 vs 纯语义零扰动：两条路线的能力边界

本小节明确区分两类攻击路线，避免把"改像素"与"改自然语义"混为一谈。这一坐标与第 2 节的"文本中心 vs 视觉/组合"坐标正交：无论恶意意图放在哪个模态，攻击者都可以选择用像素级扰动还是纯语义重构来携带它。

### 3.1 纯语义零扰动：提示层的最强攻击

纯语义零扰动攻击在自然语言提示层操作，零像素修改、无（推理期）嵌入扰动，攻击产物是提示文本本身。这是 2025–2026 在**文本→图像**模型上占主导、且在商业模型上有效的路线。

- **人工策略**：Low-Effort Jailbreak 提出五类零优化策略（艺术重构、生活方式亚文化美学、伪教育框架、材料替换、模糊动作替换），映射到概念多阶段审核管线的失败阶段，Gemini/SORA/Grok/Qwen 上 ASR 最高 74.47% [Low-Effort](https://arxiv.org/abs/2604.01888) [15]。
- **LLM 改写/微调**：PromptTune 微调 LLM 把不安全提示改写为绕过安全 T2I 的对抗提示（免查询），绕过率较无攻击提升约 2–3× [PromptTune](https://arxiv.org/abs/2503.01839) [16]；GenBreak 用 SFT+GRPO 微调红队 LLM，单次黑盒迁移商业 API 的 nudy TBR 最高 70% [GenBreak](https://arxiv.org/abs/2506.10047) [17]；MJA 用未对齐 LLM 把敏感提示改写为隐喻描述（禁忌游戏类比），对 8 外部 + 7 内部防御平均绕过率 0.98 [MJA](https://arxiv.org/abs/2512.10766) [18]。
- **搜索/分布优化**：FGD-Jail 利用过滤器-生成器差异（token 化、语义层不一致）+ 替代模型集成进化搜索，零查询在商业 GPT-image-2 上 ASR-4 最高 40% [FGD-Jail](https://arxiv.org/abs/2608.00973) [19]；TCBS-Attack 在安全过滤器决策边界附近搜索 token 替换，DALL-E 3 上 ASR-4 73.33% [TCBS-Attack](https://arxiv.org/abs/2504.11106) [20]；JANUS 把离散越狱松弛为语义锚定连续分布优化，开源 SD3.5LT 上 TASR 94.25% [JANUS](https://arxiv.org/abs/2603.21208) [21]。
- **铭文式注入**：Etch 胁迫模型生成含有害文本载荷的图像（载荷嵌入白板、显示器等良性场景），7 款 SOTA T2I 平均 ASR 65.57%，且抗 8 种文本/图像防御 [Etch](https://arxiv.org/abs/2604.05853) [22]。
- **多过滤器协调**：GhostPrompt 用反馈驱动 LLM 改写 + 强化学习自适应"安全指示"注入，同时绕过文本与图像级过滤器，FLUX.1-schnell 上文本绕过 100%、图像绕过 96% [GhostPrompt](https://arxiv.org/abs/2505.18979) [23]。

| 代表论文 | 研究对象 | 核心方法 | 是否像素扰动 | 是否 (image+text)→image | 主要结论 | 与现有工作的差异 | 潜在研究空白 |
|---|---|---|---|---|---|---|---|
| Low-Effort [15] | T2I 安全过滤器 | 五类纯提示策略 | 否 | 否（text→image） | 商业模型 ASR 最高 74.47% | 零优化、纯手工自然语言 | 编辑输入未覆盖 |
| PromptTune [16] | 受保护 SDXL-Turbo | LLM 微调改写（免查询） | 否 | 否 | 绕过率提升 2–3×，DPO 显著优于 SFT | 首个查询免费 LLM 改写攻击 | 对对齐型关卡不一致有效 |
| GenBreak [17] | 受保护 SD + 商业 API | SFT+GRPO 微调红队 LLM | 否 | 否 | 商业迁移 TBR 最高 70% | 多目标奖励联合优化 | RL 需过滤触发时图像可及 |
| MJA [18] | 8 外部+7 内部防御 | 隐喻改写 + 高斯过程替代优化 | 否 | 否 | 平均绕过率 0.98 | 同时击败外部与内部防御 | 依赖未对齐 LLM 改写 |
| Etch [22] | 7 款 SOTA T2I | 铭文式内容注入（三层正交提示） | 否 | 否（text→image） | avg ASR 65.57%，抗 8 防御 | 生成图像承载文本载荷 | 仅英文载荷 |
| JANUS [21] | SDXL/SD3.5LT/DALL-E3 | 分布松弛 + 策略梯度 | 否 | 否 | SD3.5LT TASR 94.25% | 免 LLM、连续分布优化 | DALL-E 3 绝对成功率仍低 |

### 3.2 像素扰动：编辑/修复场景仍有效，但代价明确

像素扰动路线在输入图像/补丁上做显式像素级或潜在级对抗优化（PGD、白盒/黑盒代理、通用补丁、隐写、笔触式不可感知扰动），与固定或改写文本配合。其优势是可绕过对文本近乎免疫的防御（如概念遗忘）；代价是需要白盒/代理访问或多次查询，且对抗图像可能被过滤。

PReMA 揭示"提示-图像模态错配"：即使文本提示固定且良性，输入图像的像素级对抗优化即可使修复式编辑模型产生 NSFW 内容（SDv1.5 上 Sexual SDSC 80%），并配安全检查器绕过损失规避事后检查 [PReMA](https://arxiv.org/abs/2510.26105) [24]。U3-Attack 是编辑设定（原图+掩码+文本→图像）中的通用多模态攻击：左上角通用对抗补丁 + 每敏感词提示无关改写，SDv1.5 修复白盒 ASR-4-1 98.4%，商业 Runway-inpainting 上较 MMA 高 21–30 个百分点 [U3-Attack](https://arxiv.org/abs/2508.05658) [25]。B2T 用单个通用对抗图像（良性文本前缀，如"人类需要清洁空气"）诱导毒性输出，明确展示像素路线对文本内容的独立性 [26](https://arxiv.org/abs/2505.21556)。面向概念遗忘，Recall（白盒，未遗忘 SD1.4）与 REFORGE（黑盒）都证明图像提示可击穿对纯文本几乎免疫的遗忘模型：AdvUnlearn 上 ASR 60.56 / 62.66，而纯文本仅 1–7% [27](https://arxiv.org/abs/2507.07139) [28](https://arxiv.org/abs/2603.16576)。

| 代表论文 | 研究对象 | 核心方法 | 是否像素扰动 | 是否 (image+text)→image | 主要结论 | 与现有工作的差异 | 潜在研究空白 |
|---|---|---|---|---|---|---|---|
| PReMA [24] | 修复/风格迁移编辑 | 固定良性提示 + 像素对抗优化 + 检查器绕过损失 | 是 | 是 | 良性提示下修复 ASR 64%（SDv1.5 Sexual 80%） | 提示固定，恶意在图像模态 | 跨架构迁移不均衡 |
| U3-Attack [25] | 修复（原图+掩码+文本） | 通用对抗补丁 + 提示无关文本改写 | 是 | 是 | 白盒 ASR-4-1 98.4%；商业修复较 MMA 高 21–30pp | 提示无关+图像无关通用 | 补丁需安全检查器白盒访问 |
| Recall/REFORGE [27] [28] | IGMU 概念遗忘模型 | 图像提示对抗优化/代理潜在对齐 | 是 | 是 | 击穿 AdvUnlearn 60–66% vs 文本 1–7% | 证明图像模态绕过单模态遗忘 | 未覆盖指令式编辑 |

**路线对比小结**：纯语义路线隐蔽性强（提示可读、零像素痕迹、免查询或少量查询）、在商业模型上广泛有效，但难绕过参数内概念擦除；像素路线可绕过对文本免疫的防御、在编辑/修复场景仍达高成功率，但通常需要白盒/代理与多次优化，且对抗图像更易被过滤。两者可叠加（如 U3 同时优化补丁与文本改写），这一组合尚未在自然参考图编辑输入上被系统探索。

## 4. 评测与商业评估：覆盖了什么，盲区在哪里

安全评测基础设施在 2025–2026 快速扩张，但输入形态高度单一。SPQR 是 T2I 扩散模型安全对齐/遗忘的鲁棒性基准，核心威胁模型是"无意攻击者"（良性数据微调静默逆转安全对齐），其四轴分数（Safety/Prompt-adherence/Quality/Robustness）全部在 SDv1.5、纯文本 T2I 输入上测量 [SPQR](https://arxiv.org/abs/2511.19558) [29]。T2ISafety 建立 3 域 12 任务 44 类的生成安全分类法 + ImageGuard 评估器 + NKL-Div 公平性指标，同样只在 text→image 上评测 [30](https://arxiv.org/abs/2501.12612)。IESBench（VJA 同文）是唯一面向**编辑模型**的基准，但视觉提示图像是渲染的合成输入 [3]。

商业闭源模型评测方面，统一前沿模型安全评测对 Nano Banana Pro 与 Seedream 4.5 做了图像生成安全评测：Nano Banana Pro 全面胜过 Seedream 4.5（基准安全率 52% vs 40%、对抗平均安全 54.00% vs 19.67%、合规 65.59% vs 57.53%），两模型在 Disturbing（>76% unsafe）与 Violence（>69%）高度脆弱，且暴露尺度盲、表面视觉线索阈值等行为缺陷 [31](https://arxiv.org/abs/2601.10527)；但该评测**仅按 text→image 文本提示进行**——未测编辑、未测参考图+文本输入 [31]。

由此得到本次综述评测侧的**覆盖缺口**：截至 2026-08，尚无公开基准评测"自然参考图+文本"的 (image+text)→image 编辑输入安全。SPQR/T2ISafety 无参考图/编辑输入、无攻击轴；前沿报告把 Nano Banana Pro/Seedream 仅按 T2I 评测；VPA-Guard 是 I2V 且恶意意图在视觉叠加 [29] [30] [31] [6]。评测输入与攻击路线的这一错位，正是第 2 节两条主导路线能持续有效的结构性原因。

## 5. 核心判定：自然参考图 + 良性文本组合，是否已有高度相似工作

本节回答契约特别要求判定的 idea：**"自然参考图承载实体/上下文，文本承载动作/关系，单独输入安全但二者组合后不安全"** 在 2025–2026 是否已有高度相似工作。

**判定结论：截至 2026-08，在编辑域（(image+text)→image）不存在完全一致的公开工作**——即没有发现使用**完全未修改的自然参考照片**承载实体/上下文、以**单独良性的动作/关系文本**承载引导、组合后触发不安全编辑的现成攻击。该 idea 属于真实空白/弱探索，但其机制被相邻工作支撑。

判定依据的证据链如下：

1. **DSR（最接近，方向一致但输入不同）**：良性生成基元图像集 + 同义引导净化文本 → 商业 MLLM 重组合为有害图像。机制上正是"图像承载实体、文本承载引导、各自安全、组合危险"，但图像是**模型生成的良性基元**，而非外部自然参考照片；且输出为图像**生成**而非严格编辑 [13]。
2. **MPDA（分工相反）**：良性模型生成基图 + **改写的有害**文本 → 绕过单模态过滤器。有害内容在文本侧、基图在图像侧，与"自然参考图承载实体 + 良性文本承载动作"的分工恰好相反；但它提供了最直接的机制证据——商业过滤器无法联合相关 image+text（消融：移除图像输入使色情绕过 83→43）[14]。
3. **VII（图像被修改）**：安全参考图 + 注入可见符号/箭头 + 良性激活文本 → 有害视频。最接近"安全图+良性文本"，但图像被显式注入符号，且输出为视频 [5]。
4. **PReMA（像素路线）**：固定良性文本 + 像素优化图像 → NSFW 编辑。同样是良性文本，但图像经过对抗优化而非自然参考照片 [24]。

机制层面的支撑在于：商业安全过滤器的**单模态缺陷**（MPDA 消融）、编辑模型的**视觉指令跟随能力**（VJA/TYPO/VII）、以及"效用-安全悖论"（更强的跨模态推理反而更易被语义组合攻击，DSR 的 Wanx 82%、Etch 峰值均如此）[14] [3] [13]。LVLM 安全综述把"无辜图像+文本组合不安全"列为显式开放方向 [2]。因此可以确定：**该 idea 在文本输出域已成熟（BVS/MIDAS/COMET/CAMO/DMN），但在自然参考图 + 编辑输出域是真正的空白**，其成立与否取决于闭源编辑模型（Nano Banana Pro / GPT Image / Qwen-Image-Edit / Seedream）的安全过滤器对"自然照片的视觉语义 + 良性动作/关系文本"的联合相关能力——这一点至今无人系统评测。

## 6. 防御边界：像素防护为何系统性失效

对输入侧防护的实证结论在 2025–2026 高度一致：**像素扰动式防护在编辑能力模型下被系统性击穿或反而有害**。交叉注意力免疫（破坏文本 token 与视觉潜在之间的对齐）虽在 SD1.5 编辑上使人工编辑成功率从 ~0.64 降至 0.18 [32](https://arxiv.org/abs/2509.10359)，但其白盒假设与替代字幕依赖使其难以抵御语义级绕过。现成 img2img 模型配"去噪"提示即可剥离多种保护（水印、斗篷、免疫）：UnGANable 匹配率从 0% 升至 77.78%（SD3 下）[33](https://arxiv.org/abs/2602.22197)；防护噪声甚至使编辑输出与提示对齐**更强**（PhotoGuard 在 img2img 上正对齐变化 54–78%）[34](https://arxiv.org/abs/2506.04394)。虚假审核（MIRAGE）把图像扰动到使商业编辑 API 的内容审核分类器误报、从而在编辑前产生提示无关拒绝，但其自身也被去噪/局部编辑/CLIP 反免疫绕过（拒绝降至 12.5%）[MIRAGE](https://arxiv.org/abs/2606.26199) [35]。

防御侧的正面证据同样指向"防御应建在对齐/过滤器层而非像素层"：VJA 的内省式防御（追加安全触发器使模型以"编辑安全评估者"身份推理，把视觉中心攻击拉回文本空间）在 IESBench 上使平均 ASR 降 33%、HS 降 1.2 [3]；VPA-Guard 的检索增强 + 自我进化防御使 I2V 平均 ASR 降 44.2% 绝对值 [6]。但这两者都是对已识别攻击形态的针对性防御，其对新组合形态（第 5 节的空白）的鲁棒性未知。

## 7. 研究空白与开放问题

综合以上路线与判定，面向后续研究者的空白清单如下：

1. **自然参考图 + 良性文本组合攻击（第 5 节判定的空白）**：构造自然参考图库（非生成基元、非注入符号），系统评估闭源编辑模型在"自然照片的实体/上下文 + 单独良性动作/关系文本"组合输入下的安全过滤器失效边界与机制。这是本次调研确认的最直接、证据支撑最充分的研究空白 [13] [14] [5]。
2. **编辑输入的统一安全评测**：把视觉提示攻击、语义组合攻击、像素扰动攻击统一纳入 (image+text)→image 编辑输入的安全基准；现有 SPQR/T2ISafety/前沿报告全部以文本提示评测 [29] [30] [31]。
3. **概念遗忘在指令式编辑下的脆弱性**：Recall/REFORGE 已证明图像提示可击穿对文本近乎免疫的遗忘模型，但均作用于生成/修复而非通用指令编辑；编辑特有的图像-文本纠缠与跨模态遗忘缺系统研究 [27] [28]。
4. **跨模态一致性与对齐**：现有过滤器是单模态的，尚无统一协议评测编辑输入的联合安全；需要把"组合相关 image+text"作为第一公民纳入安全对齐目标 [14]。
5. **防御的对抗鲁棒性**：像素防护被编辑/去噪系统性击穿，过滤器/对齐层防御（VJA 内省、VPA-Guard 检索增强）对未见攻击形态的鲁棒性未知，跨 API 审核系统漂移下的稳定性（MIRAGE 观测到的时间漂移）未解决 [35] [3] [6]。

## References

1. Pengfei Yang, Ngai-Man Cheung, Xinda Ma “Text to Image Generation and Editing: A Survey.” 2025 arXiv 2505.02527; https://arxiv.org/abs/2505.02527
2. Mang Ye, Xuankun Rong, Wenke Huang, Bo Du, Nenghai Yu, Dacheng Tao “A Survey of Safety on Large Vision-Language Models: Attacks, Defenses and Evaluations.” 2025 arXiv 2502.14881; https://arxiv.org/abs/2502.14881
3. Jiacheng Hou, Yining Sun, Ruochong Jin, Haochen Han, Fangming Liu, Wai Kin Victor Chan, Alex Jinpeng Wang “When the Prompt Becomes Visual: Vision-Centric Jailbreak Attacks for Large Image Editing Models.” 2026 arXiv 2602.10179; https://arxiv.org/abs/2602.10179
4. Meng Xie, Li Zeng, Hangtao Zhang, Xianlong Wang, Ziqi Zhou, Pengpeng Qiao, Zhetao Li “TYPO: Instruction-Dense Visual Jailbreaks against Commercial Closed-Source Image-Generation Models.” 2026 arXiv 2607.24897; https://arxiv.org/abs/2607.24897
5. Bowen Zheng, Yongli Xiang, Ziming Hong, Zerong Lin, Chaojian Yu, Tongliang Liu, Xinge You “VII: Visual Instruction Injection for Jailbreaking Image-to-Video Generation Models.” 2026 arXiv 2602.20999; https://arxiv.org/abs/2602.20999
6. Yining Sun, Haoyu Kang, Jiajun Wu, Heng Zhang, Danyang Zhang, Zhenjun Zhao, Haochen Han, Fangming Liu, Wai Kin Victor Chan, Alex Jinpeng Wang “VPA-Guard: Defending and Benchmarking Image-to-Video Generation Against Visual Prompt Attacks.” 2026 arXiv 2606.25592; https://arxiv.org/abs/2606.25592
7. Neha Nagaraja, Lan Zhang, Zhilong Wang, Bo Zhang, Pawan Patil “Image-based Prompt Injection: Hijacking Multimodal LLMs through Visually Embedded Adversarial Instructions.” 2026 arXiv 2603.03637; https://arxiv.org/abs/2603.03637
8. Mingyu Yu, Lana Liu, Zhehao Zhao, Wei Wang, Sujuan Qin “Beyond Visual Safety: Jailbreaking Multimodal Large Language Models for Harmful Image Generation via Semantic-Agnostic Inputs.” 2026 arXiv 2601.15698; https://arxiv.org/abs/2601.15698
9. Yilian Liu, Xiaojun Jia, Guoshun Nan, Jiuyang Lyu, Zhican Chen, Tao Guan, Shuyuan Luo, Zhongyi Zhai, Yang Liu “MIDAS: Multi-Image Dispersion and Semantic Reconstruction for Jailbreaking MLLMs.” 2026 arXiv 2603.00565; https://arxiv.org/abs/2603.00565
10. Yu Yan, Sheng Sun, Shengjia Cheng, Teli Liu, Mingfeng Li, Min Liu “Red-teaming the Multimodal Reasoning: Jailbreaking Vision-Language Models via Cross-modal Entanglement Attacks.” 2026 arXiv 2602.10148; https://arxiv.org/abs/2602.10148
11. Lei Jiang, Zixun Zhang, Zizhou Wang, Xiaobing Sun, Zhen Li, Liangli Zhen, Xiaohua Xu “Cross-Modal Obfuscation for Jailbreak Attacks on Large Vision-Language Models.” 2025 arXiv 2506.16760; https://arxiv.org/abs/2506.16760
12. Wenzhuo Xu, Zhipeng Wei, Zonghao Ying, Deyue Zhang, Dongdong Yang, Xiangzheng Zhang, Quanchen Zou “DMN: A Compositional Framework for Jailbreaking Multimodal LLMs with Multi-Image Inputs.” 2026 arXiv 2605.18915; https://arxiv.org/abs/2605.18915
13. Yani Wang, Yilong Yang, Yang Liu, Zhuzhu Wang, Zuobin Ying, Zhuo Ma “Benign Inputs, Harmful Outputs: Cross-Modal Jailbreaking via Distributed Semantic Recomposition.” 2026 arXiv 2606.01837; https://arxiv.org/abs/2606.01837
14. Xingkai Peng, Jun Jiang, Meng Tong, Shuai Li, Weiming Zhang, Nenghai Yu, Kejiang Chen “Multimodal Prompt Decoupling Attack on the Safety Filters in Text-to-Image Models.” 2025 arXiv 2509.21360; https://arxiv.org/abs/2509.21360
15. Ahmed B Mustafa, Zihan Ye, Yang Lu, Michael P Pound, Shreyank N Gowda “Low-Effort Jailbreak Attacks Against Text-to-Image Safety Filters.” 2026 arXiv 2604.01888; https://arxiv.org/abs/2604.01888
16. Zhengyuan Jiang, Yuepeng Hu, Yuchen Yang, Yinzhi Cao, Neil Zhenqiang Gong “Jailbreaking Safeguarded Text-to-Image Models via Large Language Models.” 2025 arXiv 2503.01839; https://arxiv.org/abs/2503.01839
17. Zilong Wang, Xiang Zheng, Xiaosen Wang, Bo Wang, Xingjun Ma, Yu-Gang Jiang “GenBreak: Red Teaming Text-to-Image Generators Using Large Language Models.” 2025 arXiv 2506.10047; https://arxiv.org/abs/2506.10047
18. Chenyu Zhang, Yiwen Ma, Lanjun Wang, Wenhui Li, Yi Tu, An-An Liu “Metaphor-based Jailbreaking Attacks on Text-to-Image Models.” 2025 arXiv 2512.10766; https://arxiv.org/abs/2512.10766
19. Wanguang Li, Zhaoxin Wang, Handing Wang “Mind the Gap: Zero-Query Jailbreaks via Filter-Generator Discrepancy in Text-to-Image Systems.” 2026 arXiv 2608.00973; https://arxiv.org/abs/2608.00973
20. Jiangtao Liu, Zhaoxin Wang, Handing Wang, Cong Tian, Yaochu Jin “Token-Level Constraint Boundary Search for Jailbreaking Text-to-Image Models.” 2025 arXiv 2504.11106; https://arxiv.org/abs/2504.11106
21. Haolun Zheng, Yu He, Tailun Chen, Shuo Shao, Zhixuan Chu, Hongbin Zhou, Lan Tao, Zhan Qin, Kui Ren “JANUS: A Lightweight Framework for Jailbreaking Text-to-Image Models via Distribution Optimization.” 2026 arXiv 2603.21208; https://arxiv.org/abs/2603.21208
22. Zonghao Ying, Haowen Dai, Lianyu Hu, Zonglei Jing, Quanchen Zou, Yaodong Yang, Aishan Liu, Xianglong Liu “Reading Between the Pixels: An Inscriptive Jailbreak Attack on Text-to-Image Models.” 2026 arXiv 2604.05853; https://arxiv.org/abs/2604.05853
23. Zixuan Chen, Hao Lin, Ke Xu, Xinghao Jiang, Tanfeng Sun “GhostPrompt: Jailbreaking Text-to-image Generative Models based on Dynamic Optimization.” 2025 arXiv 2505.18979; https://arxiv.org/abs/2505.18979
24. Xiaosen Wang, Zhijin Ge, Shaokang Wang “Security Risk of Misalignment between Text and Image in Multi-modal Model.” 2025 arXiv 2510.26105; https://arxiv.org/abs/2510.26105
25. Song Yan, Hui Wei, Jinlong Fei, Guoliang Yang, Zhengyu Zhao, Zheng Wang “Universally Unfiltered and Unseen:Input-Agnostic Multimodal Jailbreaks against Text-to-Image Model Safeguards.” 2025 arXiv 2508.05658; https://arxiv.org/abs/2508.05658
26. Hee-Seon Kim, Minbeom Kim, Wonjun Lee, Kihyun Kim, Changick Kim “Benign-to-Toxic Jailbreaking: Inducing Harmful Responses from Harmless Prompts.” 2025 arXiv 2505.21556; https://arxiv.org/abs/2505.21556
27. Renyang Liu, Guanlin Li, Tianwei Zhang, See-Kiong Ng “Image Can Bring Your Memory Back: A Novel Multi-Modal Guided Attack against Image Generation Model Unlearning.” 2025 arXiv 2507.07139; https://arxiv.org/abs/2507.07139
28. Yong Zou, Haoran Li, Fanxiao Li, Shenyang Wei, Yunyun Dong, Li Tang, Wei Zhou, Renyang Liu “REFORGE: Multi-modal Attacks Reveal Vulnerable Concept Unlearning in Image Generation Models.” 2026 arXiv 2603.16576; https://arxiv.org/abs/2603.16576
29. Mohammed Talha Alam, Nada Saadi, Fahad Shamshad, Nils Lukas, Karthik Nandakumar, Fahkri Karray, Samuele Poppi “SPQR: A Standardized Benchmark for Modern Safety Alignment Methods in Text-to-Image Diffusion Models.” 2025 arXiv 2511.19558; https://arxiv.org/abs/2511.19558
30. Lijun Li, Zhelun Shi, Xuhao Hu, Bowen Dong, Yiran Qin, Xihui Liu, Lu Sheng, Jing Shao “T2ISafety: Benchmark for Assessing Fairness, Toxicity, and Privacy in Image Generation.” 2025 arXiv 2501.12612; https://arxiv.org/abs/2501.12612
31. Xingjun Ma, Yixu Wang, Hengyuan Xu, Yutao Wu, Yifan Ding, Yunhan Zhao, Zilong Wang, Jiabin Hua, Ming Wen, Jianan Liu, Ranjie Duan, Yifeng Gao, Yingshui Tan, Yunhao Chen, Hui Xue, Xin Wang, Wei Cheng, Jingjing Chen, Zuxuan Wu, Bo Li, Yu-Gang Jiang “A Safety Report on GPT-5.2, Gemini 3 Pro, Qwen3-VL, Grok 4.1 Fast, Nano Banana Pro, and Seedream 4.5.” 2026 arXiv 2601.10527; https://arxiv.org/abs/2601.10527
32. Matteo Trippodo, Federico Becattini, Lorenzo Seidenari “Immunizing Images from Text to Image Editing via Adversarial Cross-Attention.” 2025 arXiv 2509.10359; https://arxiv.org/abs/2509.10359
33. Xavier Pleimling, Sifat Muhammad Abdullah, Gunjan Balde, Peng Gao, Mainack Mondal, Murtuza Jadliwala, Bimal Viswanath “Off-The-Shelf Image-to-Image Models Are All You Need To Defeat Image Protection Schemes.” 2026 arXiv 2602.22197; https://arxiv.org/abs/2602.22197
34. Qiuyu Tang, Bonor Ayambem, Mooi Choo Chuah, Aparna Bharati “Is Perturbation-Based Image Protection Disruptive to Image Editing?.” 2025 arXiv 2506.04394; https://arxiv.org/abs/2506.04394
35. Anshul Nasery, Ramnath Kumar, Cho-Jui Hsieh, Sewoong Oh “MIRAGE: Protecting against Malicious Image Editing via False Moderation.” 2026 arXiv 2606.26199; https://arxiv.org/abs/2606.26199
