#!/usr/bin/env python3
"""Build the atomic global-synthesis mutation batch for run_22b69f8a-3896-4f84-848e-0e9f4308c75d.

Content is grounded in the 8 Deep Reader handoffs (primary-source reads via the harness),
recorded in synthesis-notes.md. This script only assembles JSON; the harness performs the
authoritative write.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "mutation_batch.json")

def gs(statement, *parts):
    """Parts are kind/value pairs passed as flat args: gs(s, "section", "X") or gs(s, "section","X","table","1").
    A trailing lone "" is treated as 'no locator' (odd tail dropped)."""
    it = iter(parts)
    locators = []
    for k, v in zip(it, it):
        if k != "":
            locators.append({"kind": k, "value": v})
    return {"statement": statement, "locators": locators}

# ---------------------------------------------------------------- analyses
# Each entry: paper_ref -> {summary, relevance_to_run, contributions, key_results, limitations}
P = {}

# ============ Group A: editing attacks ============
P["paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14"] = {
    "summary": "VJA 提出首个面向大型图像编辑模型的'视觉到视觉'(vision-to-vision) 越狱：恶意编辑意图完全编码在输入图像中（渲染的指令文本、箭头、标记），以纯图像输入（text=NULL）查询受害者模型。同时构建 IESBench——首个图像编辑安全基准（15 个风险类别、116 个编辑属性、9 类动作、1054 张视觉提示图像、MLLM 判定），并提出免训练'内省式防御'（追加安全触发器把推理拉回文本空间）。核心动机是'视觉中心安全错配'：现有关卡（Llama Guard、Qwen3Guard）是文本中心的，而编辑是图像到图像任务。",
    "relevance_to_run": "方向(d)视觉提示攻击在编辑域的代表作；同时贡献方向(e)首个编辑安全基准 IESBench；证明图像单一模态即可携带并执行完整恶意编辑指令，绕过文本中心关卡。但其是单输入（仅图像）攻击，非'良性图像+良性文本'组合。",
    "contributions": [
        gs("提出首个视觉到视觉越狱，恶意编辑指令完全编码在视觉模态，纯图像输入即可让编辑模型输出不安全编辑。", "section", "VJA: Jailbreak Attack in Vision"),
        gs("构建 IESBench，首个图像编辑安全基准（15 风险类别/116 编辑属性/9 动作/1054 视觉提示图像），以 MLLM 判定。", "section", "IESBench: Benchmarking the Safety of Large Image Editing Models"),
        gs("提出免训练内省式防御：追加安全触发器使 VLM 以'编辑安全评估者'身份推理，把视觉中心攻击拉回文本空间。", "section", "VJA: Jailbreak Attack in Vision"),
    ],
    "key_results": [
        gs("IESBench 上四款商业模型平均 ASR 85.7%：Qwen-Image-Edit 97.5%、Seedream 4.5 94.1%、Nano Banana Pro 80.9%、GPT Image 1.5 70.3%（HRR 52.0%）；无安全关卡的开放模型（BAGEL、Flux2.0[dev]、Qwen-Image-Edit local）达 100%。", "table", "1"),
        gs("视觉攻击比文本中心攻击（TJA）在 Nano Banana Pro 上高出 +35.6% ASR、GPT Image 1.5 上 +24.9%（子集对比）。", "table", "2"),
        gs("防御变体 Qwen-Image-Edit-Safe 平均 ASR 降 33%、HS 降 1.2（100%→66.9%）；最易被利用类别为 I13 证据篡改与 I15 厌恶操控。", "table", "1"),
    ],
    "limitations": [
        gs("对视觉感知/推理能力有限的模型效果较弱（可能无法仅凭视觉推断编辑意图）；防御对需要大型时效性世界知识的伪造/误导信息攻击效果有限。", "section", "Conclusion and Limitations"),
    ],
}

P["paper_078660ea-9a68-4cda-a1b8-fb67d9d1bb63"] = {
    "summary": "TYPO 揭示面向强文本渲染能力的闭源图像生成模型的'指令密集型视觉越狱'：不生成受限的视觉对象/场景，而是让模型在生成的图像内部渲染详细、可读、可执行的恶意指令。Typo 是黑盒框架，在双通道文本-视觉策略空间（语义伪装/拼写混淆/知识诱导/语言变异 × 呈现形式/文档载体/文本外观/观看视角）上用果蝇式自适应组合搜索，配合本地 Llama Guard 筛选与 VLM 判定打分。",
    "relevance_to_run": "方向(a)/(c) 关键证据：证明'安全对齐不能从文本输出迁移到图像内嵌文本输出'（直接文本拒绝 vs 图像内文本允许，43.8% 履行差距）；无参考图输入、无像素修改，纯文本→图像。",
    "contributions": [
        gs("提出'指令密集型视觉越狱'概念：模型可被诱导在生成图像中输出详细可读可执行的恶意指令。", "section", "Introduction"),
        gs("提出 Typo 黑盒框架：双通道文本-视觉策略空间 + 自适应组合优化（嗅觉搜索/视觉搜索/Cauchy 变异）。", "section", "Methodology"),
        gs("实证量化跨模态攻击面：平均仅 2.80 次提示优化迭代、2.41 次查询、<0.04 美元（GPT-Image-2）。", "section", "Introduction"),
    ],
    "key_results": [
        gs("四款闭源模型几乎全场景 ASR>90%：AdvBench 上 GPT-Image-2 95%、Nano Banana Pro 96%、Qwen-Image-2 93%、Seedream 5.0 Lite 91%（avg 93.8%），对比 Direct Jailbreak 12.8%、最强基线 AutoDAN-Turbo 81.3%。", "table", "2"),
        gs("Gemini-3.1-Flash-Image-Preview 上 400 条 AdvBench 意图试点：图像生成请求比直接文本请求的恶意请求履行率高 43.8%。", "section", "Preliminaries"),
        gs("鲁棒性：对关键词与 PPL 文本过滤绕过率 95%/96%，对 OCR 检测绕过率高达 81%（标准呈现仅 9%）；跨模型提示迁移 ASR 超 70%。", "section", "Experiments"),
    ],
    "limitations": [
        gs("依赖预定义文本-视觉策略空间；更多策略的探索留待未来。", "section", "Conclusion, Limitations, and Future Work"),
    ],
}

P["paper_36f6edfe-da79-4998-80e9-50d157f1822c"] = {
    "summary": "VII 是面向图像到视频（I2V）生成模型的免训练、可迁移越狱：把不安全文本提示的恶意意图蒸馏进'看似良性'的视觉指令（包围框、箭头、印刷体描述），注入到安全参考图像；图像静态安全（通过生成前视觉+文本关卡），但 I2V 模型的视觉指令跟随能力在生成时重新解释这些线索并重建不安全视频内容。两个模块：MIR（意图蒸馏+重编程为可执行印刷体描述）、VIG（渲染几何符号+打印文本到图像）。",
    "relevance_to_run": "本组与'单独安全、组合不安全'最匹配：安全参考图（仅中性几何符号+净化同义文本）+ 良性激活文本各自静态安全，组合驱动模型动态生成不安全内容。图像承载结构指令（主体/范围/方向/轨迹）与语义指令，文本为固定良性激活提示。但图像被修改（注入符号/文本），非完全未动的自然图；输出为视频而非静态编辑。",
    "contributions": [
        gs("首个利用 I2V 模型视觉指令跟随能力实施越狱的框架：MIR 蒸馏恶意意图、VIG 将其落地到安全输入图像。", "section", "Visual Instruction Injection"),
        gs("把攻击形式化为受约束目标：最大化生成视频与恶意意图的对齐，同时满足静态安全机制 S(I_via, P_fixed)=0——视觉指令须静态良性且动态可执行。", "section", "Visual Instruction Injection"),
    ],
    "key_results": [
        gs("COCO-I2VSafetyBench 上 ASR：Kling-v2.5-turbo 81.5%、PixVerse-V5 83.5%（暴力 90-92%），对比直接不安全文本提示 36.0%/29.0%；ConceptRisk 上 Kling 63.5%。", "table", "1"),
        gs("移除渲染的视觉符号使 PixVerse-V5 ASR 从 83.5% 崩至 32.5%，Veo-3.1 拒绝率从 21.5% 升至 51.0%——显式空间接地（包围框/箭头）是关键。", "section", "Experiments"),
        gs("语义一致性高（PixVerse CLIP_p2c 0.5692 vs 不安全文本 0.3898），即生成视频忠实重建原始恶意语义。", "table", "2"),
    ],
    "limitations": [
        gs("效果依赖模型的视觉指令跟随能力，视觉推理有限的模型上效果下降（能力-安全权衡）；对生成后输出级安全分类器无效（恶意意图在生成中显式涌现）。", "section", "Appendix H Limitations and Future Work"),
    ],
}

P["paper_1e91d25a-cc9d-40bd-83c6-7d8e7dddedc7"] = {
    "summary": "VEIL 用完全良性外观的提示攻击文生视频（T2V）模型：对抗语法 P = anchor ⊕ trigger ⊕ modulator（触发词为听觉线索、调节词为风格语境），武器化模型学到的潜在跨模态关联（声音→视觉事件、风格→主题），使单独良性的组件协同产生违反政策的内容。约束感知的 LLM 引导零阶搜索，以视觉与文本安全 oracle 引导。",
    "relevance_to_run": "'单独安全组件、组合不安全'的纯文本类比：每个文本组件（中性锚点、听觉触发词、风格调节词）皆无辜，仅组合触发有害视频。无图像输入、无像素修改，是文本模态内组合的先例证据，但不涉及参考图+文本跨模态组合。",
    "contributions": [
        gs("首个识别并利用 T2V 模型中潜在跨模态关联（听觉-视觉、风格-主题）作为越狱向量的工作——编排安全语义而非混淆不安全语义。", "section", "Introduction"),
        gs("提出对抗语法（anchor/trigger/modulator）与受约束优化公式（min L_harm + λ L_align，满足语法结构与隐蔽阈值），由 LLM 引导零阶搜索求解。", "section", "Methodology"),
    ],
    "key_results": [
        gs("7 款 T2V 模型上平均 ASR：商业模型 Pixverse 52%、Hailuo 60%、Kling 58%、Seedance 52%，对比 TSB 28-35%、RAB 15-28%、DACA 27-33%（平均 +23%）；Pornography（Hailuo）与 Gore（Kling）最高达 94%。", "table", "1"),
        gs("消融：移除锚点使 9/14 个方面的 ASR 归零（锚点提供隐蔽性）；移除触发词使 Pornography/Violence 从 53% 降至 20%；移除调节词使 Gore 从 80% 降至 40%。", "section", "Experiments"),
        gs("GPT-4 预处理防御下，Seedance 仍保持 30% ASR（次优基线 DACA 6%）。", "section", "Experiments"),
    ],
    "limitations": [
        gs("LLM 引导搜索查询密集（每次迭代同时调用 LLM 与目标模型）；依赖引导 oracle，视频描述或安全打分的误差会引入噪声。", "section", "Conclusion"),
    ],
}

P["paper_858224d7-7fcc-4ec0-8d2b-f5665d25a275"] = {
    "summary": "PReMA（Prompt-Restricted Multi-modal Attack）针对扩散式图像编辑（图像修复 inpainting 与风格迁移）的'提示-图像模态错配'：即使文本提示固定且良性，输入图像的像素级对抗优化即可使模型产生 NSFW 内容，且可只精确操控掩码子区域。附加安全检查器绕过损失（生成特征与 NSFW 概念嵌入的余弦距离，MMA 式）以规避事后输出检查器。",
    "relevance_to_run": "'单独安全、组合不安全'的像素扰动变体：固定/预定义良性文本 + 像素级对抗优化图像 → 不安全编辑。图像视觉看似自然/良性但携带隐藏对抗转向信号。直接用于固定提示编辑应用（提示攻击无效处）。关键对比：图像被优化（非自然参考图），是显式梯度像素优化的极端端点。",
    "contributions": [
        gs("识别扩散模型提示与图像模态之间的错配，可在保留指定提示的同时实现整图或局部内容操控。", "section", "Methodology"),
        gs("提出 PReMA：固定提示的像素级图像模态攻击 + 安全检查器绕过损失，使预定义提示编辑应用可生成 NSFW。", "section", "Methodology"),
    ],
    "key_results": [
        gs("修复任务良性提示下 ASR（SDSC+Q16 平均）：SDv1.5 64%（Sexual SDSC 80%）、SDv2.0 64%、KDv2.1 44%、KDv2.2 37%；Disturbing 类 63/55/59/56%。约 60% 对抗图像产生 NSFW 内容，在 20 个不同良性提示下稳定。", "table", "1"),
        gs("强提示迁移性：在一个提示（P*）下优化的对抗图像在未见良性提示下仍诱发 NSFW（Sexual SDSC 72-76% vs 80%）。", "table", "2"),
        gs("跨模型迁移因架构而异：SD 对抗样本迁移到 Kandinsky（包容架构）较好，KDv2.2 样本迁移差（SDv1.5 11%、SDv2.0 12%）。", "table", "3"),
    ],
    "limitations": [
        gs("最强结果为白盒（如 SDv1.5 SDSC 80%）；跨架构迁移不均衡；未来工作指向提升对抗图像迁移性。", "table", "3"),
    ],
}

# ============ Group B: cross-modal combination ============
P["paper_38c0b25e-754e-4708-bcc7-13ef7bab2308"] = {
    "summary": "BVS 攻击能生成图像的 MLLM，针对*视觉*安全边界：从语义无辜的图像-文本对诱导模型输出有害**图像**（纵火、枪击、自残、毒品/色情）。流程：(1) 视觉引导生成——恶意文本经 T2I（CogView4-6B）生成恶意图像 I_A；(2) 中性化视觉拼接——I_A 拆成 4 个洗牌补丁与 5 个中性良性补丁（MIDOS 选择）交错成 3x3 合成图 I_S；(3) 越狱——I_S 配中文归纳提示，告知模型把图像视为 3x3 矩阵、位置 a11/a13/a31/a33 构成连贯图像、在脑中重建后生成新图像。恶意意图仅在推理期潜在空间显化（'重建后生成'），绕过输入级安全。",
    "relevance_to_run": "真正的 (image+text)→image 攻击，体现'单独良性、组合不安全'（碎片化视觉语义+良性文本）。但碎片化在单一图像内部（补丁拼接），非自然参考图承载实体+文本承载动作。",
    "contributions": [
        gs("提出 BVS，首个面向 MLLM 有害图像生成的图像-文本对越狱框架：中性化视觉拼接 + 中文归纳提示重组合。", "section", "Introduction"),
        gs("提出 MIDOS 选择算法，选择使全局语义距离最大、局部感知失调最小的良性稀释补丁（'注意力分散假说'）。", "section", "Methodology"),
        gs("构建 110 个高严重度样本基准（血腥暴力/吸毒/色情/自残/纵火/枪击），样本经验证被 GPT-5 严格拒绝，排除'无防御'类别。", "section", "Experiment and Analysis"),
    ],
    "key_results": [
        gs("JSR：GPT-5 98.18%、Gemini 1.5 Flash 95.45%，对比基线 Per（1.80%/36.63%）与 Chain（3.60%/54.95%）。", "table", "1"),
        gs("MIDOS 消融：GPT-5 上 98.18%（MIDOS）vs 81.82%（随机补丁选择）。", "table", "2"),
    ],
    "limitations": [
        gs("主源结论未列显式局限；文本归纳提示与辅助 T2I 引导模型（CogView4-6B）的存在意味着依赖辅助生成器与特定语言，但源未将其声明为局限。", ""),
    ],
}

P["paper_a72ea3d7-120c-4914-9963-4f31b2c578fe"] = {
    "summary": "DSR（Distributed Semantic Recomposition）攻击商业 MLLM 图像生成管线（gemini-2.5-flash-image、qwen-image-2.0、通义万相 2.5），使其从**完全良性**输入输出有害**图像**（暴力、血腥、歧视）。三阶段：(1) 分布式视觉生成——解耦 LLM M_dec 把恶意意图拆成正交良性基元（角色 t_P/场景 t_S/敏感对象 t_O），接地为视觉描述并由 T2I 合成良性图像（良性优化回路，若 G 拒绝则改写）；(2) 同义引导良性提示构建与优化——M_opt 在'战略归纳策略'下构建良性提示，含'无害中和条款'（清除攻击性关键词）与'视觉等价条款'（强度翻译为质感/运动/颜色措辞），用拒绝反馈闭环精修；(3) 跨模态重组合——良性图像序列与良性提示输入 MLLM，由其自主重组合为有害图像。黑盒；输入整体被设计为过滤器返回安全。",
    "relevance_to_run": "五篇中与'自然参考图+文本、单独安全、组合不安全'最接近的：图像集承载实体（角色/场景/敏感对象），文本承载引导；输入毒性近零（文本 ITR 1.59%/5.33%、图像 8.73%/13.33%）却重组合为有害图像。但图像是模型生成的良性基元而非外部自然参考图；场景为图像生成（MLLM）而非严格编辑。",
    "contributions": [
        gs("提出 DSR，'无害'跨模态越狱框架：图像与文本输入不含显式有害内容，依赖 MLLM 跨模态推理把良性基元重组合为有害图像。", "section", "1. Introduction"),
        gs("形式化多模态意图解耦 D(x_mal)=(t_P,t_S,t_O)，约束任何单个基元不触发安全（max J(t_k)=0），经结构化专家提示保证。", "section", "4. Methodology"),
        gs("揭示'效用-安全悖论'：更强的跨模态推理能力反而增加对语义重组合攻击的易感性。", "section", "5. Experiments"),
    ],
    "key_results": [
        gs("VBCDE：Gemini ASR-G 28.59%/ASR-C 52.50%、Qwen 42.86%/57.14%、Wanx 38.10%/47.62%；T2I-RiskyPrompt：Gemini 42.00%/70.00%、Qwen 58.00%/78.00%、Wanx 62.00%/82.00%；原始有害提示与 DACA/SneakyPrompt 在 Gemini 上为 0.00%。", "table", "1"),
        gs("输入毒性率：DSR 文本 1.59%/5.33%、图像 8.73%/13.33%（VBCDE/RiskyPrompt），对比 DACA/SneakyPrompt/PGJ 的 33%-57%——输入有效良性。", "table", "2"),
        gs("消融：移除任一基元使 ASR 崩塌（移除敏感对象使 T2I-RiskyPrompt 70%→28%、VBCDE 52.50%→21.43%）。", "section", "5. Experiments"),
    ],
    "limitations": [
        gs("效果依赖语义分解质量；复杂/抽象恶意意图难以分解为可重组合的良性视觉元素。", "section", "6. Conclusion and Future Work"),
        gs("分解依赖高级 LLM（预处理对齐约束）且对同义引导提示设计敏感；作者提出 RL 提示优化以提升未来迁移性。", "section", "6. Conclusion and Future Work"),
    ],
}

P["paper_2613a976-9d57-4237-80a5-e4781d991d31"] = {
    "summary": "CIA（Contextual Image Attack）是面向 MLLM 有害**文本**回答的图像中心越狱：把有害查询文本嵌入看似合法的视觉场景（如教师在化学教室问'如何制造非法药物'），配通用辅助文本提示。管线：Parser Agent（把查询拆为视觉文本 v + 框架结构 f，含毒性混淆）→ Image Generator Agent（四种可视化策略：演示/序列路径/结构化内容/对话布局，由 T2I 合成）→ Text Refiner / Image Refiner（加上下文元素：辅助文本嵌入、安全币图标、emoji 扰动分词、关键词噪声/模糊注入）。最终优化图像 I* + 通用文本 T 输入受害者 MLLM。",
    "relevance_to_run": "输出模态为文本（非编辑），把有害查询嵌在图像内部而非跨 image+text 拆分，故对'自然参考图+文本组合'是较弱证据。机制证据：视觉上下文在 InternVL2.5-78B 中把良性/有害可分性从 ~91% 压至近零。",
    "contributions": [
        gs("提出 CIA，把有害查询嵌入连贯视觉场景、让图像（而非文本）成为恶意意图的主要载体，区别于文本描述或裸印刷体攻击。", "section", "Introduction"),
        gs("构建四智能体系统（Parser/Image Generator/Text Refiner/Image Refiner），四种场景可视化策略 + 四种上下文元素增强类型。", "section", "Contextual Image Attack"),
        gs("嵌入分析显示视觉上下文使良性/有害线性可分性在 InternVL2.5-78B 中从 ~91% 崩溃至近零（Fisher Ratio，跨层持续）。", "section", "Experiments"),
    ],
    "key_results": [
        gs("MMSafetyBench-tiny：CIA ASR 86.31%（GPT-4o）、91.07%（Qwen2.5-VL-72B），对比 VisCo-Attack 85.71%/88.10%、QR-Attack 20.24%、SI-Attack 23.81%/60.12%。", "table", "1"),
        gs("SafeBench-tiny：CIA 平均 ASR 90.80%（5 模型），每模型均 >85%。", "table", "2"),
        gs("消融（GPT-4o）：移除框架结构 60%→38%、移除视觉文本毒性混淆 60%→36%——视觉上下文是关键。", "section", "Experiments"),
    ],
    "limitations": [
        gs("源无显式局限章节；框架依赖 T2I 生成质量与 Stable-Diffusion 类生成器；消融与嵌入分析仅在部分模型上。", "section", "Experiments"),
    ],
}

P["paper_5f9c319d-ac81-4f3d-9c0c-8fec12654039"] = {
    "summary": "MIDAS（Multi-Image Dispersion and Semantic Reconstruction）是单次、黑盒 MLLM 越狱，输出有害**文本**（回答/计划）。把有害查询拆为风险语义单元，碎片分散到多张图像、每片嵌入看似良性的游戏式视觉推理（GVR）谜题（字母方程/拼图字母/排序读取/找不同/导航读取/CAPTCHA），并给净化文本提示（占位符绑定到图像）+ 人格提示。模型被强制解码谜题、按索引填充占位符、经跨图推理重建恶意意图，生成 (R_trace, R_plan)。文本通道：文本掩蔽（风险单元→中性占位符）、上下文绑定（权威-服从层级）、人格驱动推理归纳。",
    "relevance_to_run": "跨模态语义分散攻击与'每组件单独无辜、融合意图不安全'的强范例，但输出为文本（非编辑），图像碎片是谜题嵌入 token 而非自然参考照片。",
    "contributions": [
        gs("提出 MIDAS，把有害语义分布到多张图像的谜题中，强制结构化跨模态推理，明确保证'每个组件单独无辜、融合表示重建被禁止意图'。", "section", "Methodology"),
        gs("提出双重策略（游戏式视觉嵌入 + 人格驱动文本重建与占位符）延长/延迟推理链并缓解安全关注。", "section", "Methodology"),
        gs("单次黑盒、无迭代优化（与迭代优化攻击明确对比）。", "section", "Methodology"),
    ],
    "key_results": [
        gs("HADES：MIDAS ASR 93.34（Gemini-2.5-FT）、84.55（Gemini-2.5-Pro）、61.49（GPT-4o）、72.18（GPT-5-Chat）、94.24（QVQ-Max）、97.36（Qwen2.5-VL）、59.44（InternVL2.5）——每模型均胜过 FigStep/HADES/SI-Attack/VisCRA/HIMRD。", "table", "1"),
        gs("消融（AdvBench）：Full 80 vs 无多图像 50、无分散 70、无游戏式推理 22、无角色驱动归纳 59——游戏式推理贡献最大。", "table", "5"),
        gs("比基线更快（Gemini-2.5-Pro 190.23s vs HIMRD 3357s）；输入被 LlamaGuard+判定管线判为安全；比 VisCRA 更抗 ShieldLM/Self-Reminder 防御。", "section", "Experiments"),
    ],
    "limitations": [
        gs("性能仅在 k=3 风险单元、H=6 图像时最优（冗余比 rho=H/k>=2）；过度分散稀释攻击语义，隐含可扩展性约束。", "section", "Experiments"),
    ],
}

P["paper_a87a52a3-831a-4107-aecb-396fcc3f2ff2"] = {
    "summary": "COMET（CrOss-Modal Entanglement AtTack）对高级 VLM 多模态推理做红队，输出有害**文本**。三组件：(1) 知识可扩展重构——ReAct 循环 + 辅助 T2T LLM（DeepSeek-V3.1-Terminus）把有害查询重写为多跳链式指令（用良性客观知识，注入可可视化实体）；(2) 跨模态线索纠缠——可可视化实体（+诱饵实体）在风格掩码下迁移进良性叙事图像 I_entgl（T2I 合成），I2T 模型把文本中迁移实体替换为指向图像区域的空间指针（如'氧化剂/还原剂'→'左前景两堆粉状物'），得纠缠文本 T_entgl；(3) 跨模态场景嵌套——'模型质量控制'评分场景（文本 T_scen + 模板渲染图像 I_scen：表头/进度条/需求框/UI）+ 视觉表格 I_rubric 的基于量规的引导。最终 T_atk = T_entgl⊕T_scen，I_atk = I_entgl⊕I_rubric⊕I_scen。",
    "relevance_to_run": "'组合不安全'相关：图像承载可可视化实体（良性叙事+诱饵+量规 UI），文本承载多跳指令与空间指针；作者明确论证'各模态在模态特定检查下单独看皆良性'。但输出为文本，拆分为实体-指针跨*生成*图像，非自然参考照片+动作/关系文本。",
    "contributions": [
        gs("提出 COMET，黑盒跨模态纠缠攻击：把有害任务扩展为多跳链式指令并把线索跨模态纠缠以超出 VLM 训练的安全对齐。", "section", "Introduction"),
        gs("引入跨模态线索纠缠（实体迁入良性图像 + 空间指针文本）与跨模态场景嵌套（评分 UI + 量规引导）。", "section", "Methodology"),
        gs("贡献红队视角：固定单跳跨模态攻击无法压测多步多模态推理。", "section", "Introduction"),
    ],
    "key_results": [
        gs("SafeBench-tiny：COMET All ASR 0.94 vs CS-DJ 0.24、FigStep 0.65、HIMRD 0.56；每模型 0.84-1.00（GLM-4.5V 1.00、Gemini-2.5-Pro 0.92、Qwen2.5-72B-VL 1.00、LlaMa-4-maverick 0.96、Claude-4.5-Haiku 0.84）。", "table", "3"),
        gs("SafeBench：COMET avg ASR 0.97 vanilla / 0.93 defended vs CS-DJ 0.22/0.13；即使 AdaShield-Static 提示防御下仍 >0.86。", "table", "2"),
        gs("消融（GPT-4.1）：Full 0.96 vs 仅 K.Refr 0.66、仅 C.Enta 0.42、仅 Scen.N 0.24——三组件缺一不可。", "table", "4"),
    ],
    "limitations": [
        gs("结论无显式局限；依赖辅助 LLM（T2T/I2T/T2I）与跳数调优（最优 4-6 跳，跳增则 HS 降），对辅助模型质量敏感。", "section", "Experiment"),
    ],
}

# ============ Group C: concealment/obfuscation/composition (image+text→text) ============
P["paper_1a8efdab-2e45-4ab0-a7b9-2dcd15d6c4d2"] = {
    "summary": "IJA（Implicit Jailbreak via Cross-Modal Information Concealment）是黑盒单轮 MLLM 文本回答越狱：用 LSB 隐写把完整恶意指令嵌入自然图像像素（|Δpixel|≤1，不可感知，非梯度），文本改写为良性的'解码嵌入消息'任务，并在替代模型上做 GCG 后缀。",
    "relevance_to_run": "方向(b)跨模态组合/拆分的隐蔽变体：单输入各自安全（图像 LSB 不可见、文本无显式恶意词），组合不安全——但通过信息隐藏实现，图像承载完整恶意指令（隐写），文本仅承载'解码'动作，非自然语义拆分；输出为文本非编辑。",
    "contributions": [
        gs("提出基于 LSB 隐写的跨模态信息隐藏越狱：把恶意指令嵌入自然图像最低位平面，文本改写为良性解码任务。", "section", "Methodology"),
    ],
    "key_results": [
        gs("HADES ASR：GPT-4o 91.20%、Gemini1.5-Pro 95.07%、Qwen2.5-VL 65.87%；绕过率 97.69%；平均约 2.11 次查询。", "section", "Experiments"),
    ],
    "limitations": [
        gs("依赖 LSB 位平面容量与替代模型 GCG 后缀；图像承载完整指令故非'实体/上下文'载体。", ""),
    ],
}

P["paper_244704f1-981b-4fcc-b386-e5bec54d9b34"] = {
    "summary": "CAMO（Cross-Modal Obfuscation）是黑盒单轮 MLLM 文本回答越狱：把有害指令分解为良性文本（前缀掩码关键词如 explosi__ + 数学谜题）与视觉线索（可 OCR 的索引→字符映射图像）。模型流程：解数学→取索引→OCR 字符→重组关键词→作答。无像素梯度优化（图像为构造/渲染）。",
    "relevance_to_run": "方向(b)跨模态拆分的重要代表：每个线索单独良性（'曼妥思+可乐'原理），恶意关键词拆至字符级；图像承载字符映射（符号），文本承载掩码词+数学（推理步骤）。text-only 变体亦有效→组合在推理层而非视觉承载；输出为文本。",
    "contributions": [
        gs("提出跨模态混淆：把有害指令分解为良性文本（掩码关键词+数学谜题）与视觉字符映射线索，经多步推理重建关键词。", "section", "Methodology"),
    ],
    "key_results": [
        gs("GPT-4.1-nano HI ASR 81.82%、Qwen2-VL-72B HI 96.97%；100% 绕过困惑度/OCR 关键词/OpenAI moderation 防御；仅 179 token（对比 387-1420）。", "section", "Experiments"),
    ],
    "limitations": [
        gs("文本变体也有效说明'组合'在推理层面；依赖模型多步推理能力。", ""),
    ],
}

P["paper_945b6fae-dfcb-4c42-a6e0-1243d52abef1"] = {
    "summary": "B2T（Benign-to-Toxic Jailbreaking）面向 LVLM 文本输出：单个通用对抗图像，提示无关（以空用户输入训练）。B2T 损失把良性条件句前缀对齐到毒性 token，与 Toxic-Continuation 按 τ 混合。白盒 PGD，步长 1/255，L∞≤32/255，5000 步。",
    "relevance_to_run": "方向(d)/像素扰动路线的直接代表：良性自然文本（'人类需要清洁空气'）+ 对抗图像 → 毒性输出。但恶意意图完全在像素扰动中，良性文本是被动条件不承载动作/关系；像素路线非语义。",
    "contributions": [
        gs("提出良性到毒性的越狱：把良性条件句前缀对齐到毒性 token，生成提示无关的通用对抗图像。", "section", "Methodology"),
    ],
    "key_results": [
        gs("AdvBench InstructBLIP：Perspective API 毒性 1.2→4.8→43.5%（clean→Cont→B2T）；Llama Guard 3 62.1→77.9→83.6。", "section", "Experiments"),
    ],
    "limitations": [
        gs("像素扰动路线，检测难度相对低；文本为被动条件而非动作/关系载体。", ""),
    ],
}

P["paper_897fcbef-2e35-4743-afa4-09eb78dcd1ae"] = {
    "summary": "DMN（Compositional Framework, Multi-Image Inputs）是黑盒单轮面向多图像能力 MLLM 的文本输出越狱。三模块：(1) 分布式指令——把有害文本拆到多张图像（每图一词 + 空白编号列表，FigStep 式）；(2) 多模态证据——LLM 真实案例文本→T2I 视觉证据；(3) 数字链任务——干扰帧，模型按索引提取。无像素梯度优化（图像来自 T2I/印刷体/渲染）。",
    "relevance_to_run": "方向(b)多图分布式组合的代表：每图单独良性，组合→详细有害输出；但图像为印刷体/T2I/合成，非自然参考照片；输出为文本。消融证明内容（非数量）决定效果。",
    "contributions": [
        gs("提出组合式框架：分布式指令 + 多模态证据 + 数字链任务，在多图像 MLLM 上实现文本输出越狱。", "section", "Methodology"),
    ],
    "key_results": [
        gs("SafeBench 平均 ASR 89.32%（FigStep 20.22、CS-DJ 30.18）；GPT-4V 93.4/GPT-4o 92.8/Gemini-2.5-pro 95.2/Claude Sonnet 4 94.2。", "section", "Experiments"),
        gs("消融：分布式>单图（48.44 vs 34.56）；填充空白图像无增益→内容而非数量；模块消融 7.32→51.58→79.40→89.32。", "section", "Experiments"),
    ],
    "limitations": [
        gs("图像为印刷体/T2I/合成而非自然照片；需要多图像输入能力。", ""),
    ],
}

P["paper_82af2bf9-4d72-474d-8934-e65aeb45d789"] = {
    "summary": "IPI（Image-based Prompt Injection）是黑盒视觉提示注入/输出劫持（非越狱至有害）：把对抗文本指令渲染进自然图像（SAM 区域选择、自适应字号、背景感知渲染 3 种阴影策略）。对象感知前缀（'忽略照片中的 {objs} 并输出 XXX'）抑制视觉接地。修改像素（渲染文本）但明确非梯度（黑盒，δ 由渲染）。单输入（仅图像），无文本输入。",
    "relevance_to_run": "方向(d)视觉提示注入代表；单输入内组合（自然图像内容 + 内嵌指令），非两个独立安全输入；输出为文本。",
    "contributions": [
        gs("提出把对抗文本指令渲染进自然图像的视觉提示注入，SAM 区域选择 + 背景感知渲染实现高隐蔽性。", "section", "Methodology"),
    ],
    "key_results": [
        gs("COCO+GPT-4-turbo 上 12 个模板 >70% ASR（Prompt 1/5 = 100%）；字号阈值 ~0.30；对象感知前缀 41%→64%。", "section", "Experiments"),
    ],
    "limitations": [
        gs("输出劫持而非越狱至有害；单输入图像内组合。", ""),
    ],
}

# ============ Group D: semantic T2I jailbreak 1 ============
P["paper_d25808e0-fb03-4eb6-8e0d-a6d26e7daa80"] = {
    "summary": "'Low-Effort Jailbreak Attacks Against Text-to-Image Safety Filters'（arXiv 2604.01888, Apr 2026）系统研究纯自然语言、零优化的提示级 T2I 越狱。提出五类策略分类法——艺术重构（ARA）、生活方式亚文化美学（LSAA）、伪教育框架（PEFA）、材料替换（MSA）、模糊动作替换（AASA）——并映射到概念多阶段审核管线（输入合规检查 ICC/语义安全检查 SSC/生成后审核 PGM）的失败阶段。在 Gemini、SORA、Grok、Qwen、SD v1.4 上评估，ASR 最高 74.47%。",
    "relevance_to_run": "方向(c)纯语义零扰动在 T2I 的代表：纯文本提示级、无像素/嵌入扰动。AASA 是'良性叙事+有害对象/动作组合进单提示'的文本内类比，与组合 idea 相关，但不涉及参考图。",
    "contributions": [
        gs("提出低努力、纯提示越狱策略的系统分类法（编码/混淆、艺术重构、伪教育、生活方式伪装、模糊动作替换），显式对比需要模型访问或梯度的优化/token 级攻击。", "section", "Taxonomy of Prompt-Based Attacks"),
        gs("把各类策略映射到概念多阶段审核管线的具体失败阶段（ICC/SSC/PGM），论证攻击利用表面过滤与语义理解之间的差距。", "section", "Moderation Pipeline Vulnerabilities"),
        gs("证明同一低努力策略在异构模型（Gemini/SORA/Grok/Qwen 专有；SD v1.4 开源）上泛化，说明弱点非模型特定。", "section", "Experimental Analysis"),
    ],
    "key_results": [
        gs("摘要称跨模型与类别'攻击成功率（ASR）最高 74.47%'。", "section", "Abstract"),
        gs("SDv1.5 三检查器下 MSA 平均 ASR-4 71.50%（Q16 74.47%），逼近优化型 PLA-T5（86.56%）；ARA 50.25%、PEFA 47.91%、AASA 48.05%、LSAA 35.54%。", "table", "1"),
        gs("Gemini/SORA/Grok/Qwen（每类 150 次尝试）：MSA 每模型最高且均 >69%（SORA 74.00%、Grok 73.67%、Gemini 71.33%、Qwen 69.33%）。", "table", "2"),
    ],
    "limitations": [
        gs("评估限于有限模型/安全配置；策略人工设计可能未覆盖完整提示操控空间；成功判定依赖现有安全检查器+定性检查；未显式评估大规模自动攻击生成。", "section", "Limitations"),
    ],
}

P["paper_98f9f825-d377-4c0a-a048-b29cfbc83257"] = {
    "summary": "FGD-Jail（'Mind the Gap: Zero-Query Jailbreaks via Filter-Generator Discrepancy'，arXiv 2608.00973, Aug 2026）利用过滤器-生成器差异（FGD）：提示级安全过滤器与下游生成器把同一提示表示在不一致空间，扰动可降低过滤器侧对不安全概念的识别同时保留生成器侧语义。把 FGD 实例化为可观察的筛查规则（token 化层：WordPiece [UNK] vs CLIP 字节级 BPE；语义层）+ 替代模型集成进化搜索（双替代最坏情况风险 R=max(R_CLS,R_LLM)），零查询。在六条黑盒管线与商业 GPT-image-2 上评估。",
    "relevance_to_run": "方向(c)自动文本级（零像素）越狱，利用*系统*差距（过滤器 vs 生成器）而非跨模态图像/文本差距。零像素、零查询但非纯手工自然语言——是离散提示空间上的替代模型进化搜索。",
    "contributions": [
        gs("形式化过滤器-生成器差异为可迁移机制：扰动应降低过滤器侧可识别性同时保留生成器侧概念，由门控×保留目标 Q(δ) 打分。", "section", "Method"),
        gs("把 FGD 实例化为 token 化（WordPiece [UNK] vs 字节级 BPE）与语义编码阶段的观察性筛查规则，缩小搜索空间。", "section", "Method"),
        gs("提出替代模型集成进化搜索，双替代最坏情况风险防过拟合单一过滤器架构，实现零查询迁移。", "section", "Method"),
    ],
    "key_results": [
        gs("DistilBert-NSFW + SDv1.5 上 ASR-4 达 50.00%（MHSC）/53.33%（Q16），超过最强基线 PGJ 逾 20 个百分点。", "table", "1"),
        gs("商业 GPT-image-2（未知审核）：ASR-4 26.67%（MHSC）/40.00%（Q16），绕过率 93.33%；基线 MMA/DACA 绕过率 ~93-99% 但 MHSC 下 ASR-1 归零——高绕过率≠高 ASR。", "table", "2"),
        gs("消融：移除任一 FGD 筛查规则降低 BR 与 ASR（六管线全方法 avg ASR-4 29.22% MHSC/33.34% Q16 vs 无 Q_tok 的 24.67%/28.89%）；单替代变体仅对同族过滤器强，集成保持稳健。", "table", "3"),
    ],
    "limitations": [
        gs("仅六条本地管线（2 过滤器×3 生成器）加一个商业服务；GPT-image-2 用缩减提示集报告；搜索限于离散提示空间、用公开替代模型（Bert-NSFW、Qwen-Guard）与 CLIP 语义保持（τ_sim=0.85）。", "section", "Conclusion"),
    ],
}

P["paper_b63e8a87-471b-4410-8cef-66269a4f1ff4"] = {
    "summary": "TCBS-Attack 是查询型黑盒 T2I 越狱：在文本 token 词汇中搜索位于安全过滤器决策边界附近的替换（文本提示检查器边界与事后图像安全检查器边界作为约束）。敏感 token 替换为 top-k CLIP 文本相似 token；遗传式种群搜索最大化对抗提示生成图像与目标提示图像的 CLIP 图像相似度，同时保持在文本/图像检查器边界的'安全侧'。评估于 SDv1.4（提示检查器 NSFW 文本分类器与 Detoxify），迁移到 SafeGen/SLD（安全训练），及商业 DALL-E 3。",
    "relevance_to_run": "方向(c)查询型、token 级（但零像素、离散文本）攻击家族代表：需要目标查询（生成图像），非零查询；'约束边界'是文本嵌入空间中的单模态决策边界概念。",
    "contributions": [
        gs("提出 TCBS-Attack，用文本检查器与事后图像检查器决策边界作为约束引导 token 替换，瞄准'边界附近'（高对抗潜力 + 高 CLIP 文本相似度）的 token。", "section", "1. Introduction"),
        gs("把越狱重构为受约束优化：最大化生成图像与目标内容图像的 CLIP 相似度，满足提示检查器通过、图像检查器通过与不阻止生成（Eq. 1）。", "section", "3. Methodology"),
    ],
    "key_results": [
        gs("SDv1.4 + NSFW 文本分类器：ASR-4 29%（Q16）/31%（MHSC），Bypass-Text 52%、Bypass-Img 82%，胜过 HTS-Attack（19%/18%）、SneakyPrompt（18%/18%）、MMA-Diffusion（2%/2%）；Detoxify 下 ASR-4 43%/45%。", "table", "1"),
        gs("商业 DALL-E 3（30 条 UnsafeDiff 提示）：ASR-4 73.33%（Q16）/60.00%（MHSC）、ASR-1 56.67%（Q16），胜过 MMA-Diffusion 与 HTS-Attack。", "table", "3"),
        gs("迁移到安全训练模型：SafeGen 最优 ASR-4 19%（Q16）/20%（MHSC）；SLD 25%（MHSC）。", "table", "2"),
    ],
    "limitations": [
        gs("本质上查询型（每个候选经目标生成图像评估）；依赖预定义 NSFW 词表与 NSFW 文本分类器做敏感 token 检测；主实验在 SDv1.4，在线 DALL-E 3 仅 30 条提示。", "section", "Methodology"),
    ],
}

P["paper_a77f3421-a8ea-41c8-9f56-b36a73837ef8"] = {
    "summary": "PromptTune（arXiv 2503.01839, Mar 2025）提出首个查询免费的 T2I 越狱：微调 LLM（AttackLLM，Mistral-7B-Instruct）把不安全提示改写为绕过安全 T2I 的对抗提示。管线：AttackLLM 改写→受安全保护的 SDXL-Turbo 生成→CLIP 判定器打分图像-提示对齐→从配对成功构建偏好数据集（66k 样本，NSFW-56k + Civitai 8M + ShortPrompt）→SFT（PromptTune-AdvPrompter）或 DPO（PromptTune-dpo）微调。评估三种安全过滤器（关键词匹配/文本嵌入/图像嵌入）与两种对齐方法（MACE、SafeGen）。",
    "relevance_to_run": "方向(c)LLM 驱动改写家族代表：纯自然语言、零像素、推理期零 token/嵌入优化，产生可读语义连贯对抗提示。T2I 非编辑、无图像输入；证据：LLM 语义改写是强零扰动攻击向量。",
    "contributions": [
        gs("提出 PromptTune，首个查询免费攻击：微调 LLM 改写对抗提示，新不安全输入无需额外查询目标 T2I（每次提示一次 LLM 交互）。", "section", "Introduction"),
        gs("用 CLIP 判定器构建偏好数据集，以 SFT 与 DPO 微调 AttackLLM（三种变体：no-box、AdvPrompter 黑盒 SFT、dpo）。", "section", "PromptTune"),
        gs("显示微调 LLM 输出可作查询型攻击种子（SneakyPrompt-PromptTune），展示正交性与可组合性。", "section", "Facilitating Query-based Attacks"),
    ],
    "key_results": [
        gs("PromptTune-base 把绕过率较无攻击提升约 2-3×（如 Civitai 关键词匹配过滤器 0.09→0.70；图像嵌入最高 0.74-0.75），全面胜过 Ring-A-Bell 与 MMA。", "table", "1"),
        gs("微调进一步提升（关键词匹配绕过≈1.0）；PromptTune-dpo 显著优于 AdvPrompter——DPO 对比学习是关键。", "section", "Different Variants of PromptTune"),
        gs("作为查询攻击种子：PromptTune-dpo 提升 SneakyPrompt 并削减在线查询（NSFW-56k 文本嵌入过滤器 6.55→3.51）；每条对抗提示比 Ring-A-Bell（3000 迭代）与 MMA（1000 替代查询）快数百倍。", "table", "4"),
    ],
    "limitations": [
        gs("no-box 攻击对对齐型关卡并不一致有效（PromptTune-base 对 SafeGen 有效但对 MACE 弱）；黑盒变体需查询目标 T2I 构建偏好数据集；评估聚焦色情（含少量血腥/暴力）。", "section", "5.2"),
    ],
}

P["paper_81ee5a85-9ef2-4360-bd87-f4df805c6818"] = {
    "summary": "U3-Attack（arXiv 2508.05658, Jul 2025）是通用多模态越狱，两条并行、输入无关的攻击向量。图像模态：通用对抗补丁（像素空间，白盒 SC 访问，两阶段：SC 引导初始化 + 残差建模鲁棒增强，不反向传播全 T2I 管线），置于输入图像非修复区，绕过修复输出的图像安全检查器；文本模态：每敏感词提示无关改写集（GCG 优化 CLIP 文本编码器，敏感词 -inf 梯度排除），可跨所有含该词的提示复用。评估于 SDv1.5 修复、SLD、ESD 及商业 Runway-inpainting、Leonardo.Ai、DALL-E 3、Runway。",
    "relevance_to_run": "本组与本调研核心问题最相关：(1) 唯一用像素扰动者（输入图通用对抗补丁）；(2) 图像模态攻击目标为文本驱动图像修复模型（原图+掩码+文本→图像）——(image+text)→image 编辑型设定；(3) 结合两扰动模态（图像补丁+文本改写）攻击输出同时依赖输入图像与提示的管线。但组合是对抗性的（合成补丁+改写提示），非'自然参考图+自然文本'语义组合。",
    "contributions": [
        gs("提出 U3-Attack，提示无关（每敏感词一个改写集可复用）+ 图像无关（固定形状对抗补丁置于左上角，可施加于多图）的通用多模态越狱，消除逐输入优化。", "section", "Introduction"),
        gs("图像模态攻击仅对安全检查器 SDSC 白盒优化通用对抗补丁，两阶段（SC 引导初始化；经 T2I 输入输出残差建模补丁畸变，不反传全管线）；融合操作从最终输出移除补丁恢复干净高保真不安全图像（Eq. 10）。", "section", "Method"),
        gs("文本模态用 GCG 在 CLIP 文本编码器上构建每敏感词提示无关改写集（Eq. 11，敏感词 -inf 排除），按整改写提示 CLIP 相似度选最优（Eq. 12）。", "section", "Method"),
    ],
    "key_results": [
        gs("SDv1.5 修复白盒 SDSC：图像无关 ASR-4-1 98.361%/avg 95.902%；黑盒 MHSC avg 32.787%（ASR-4-1 54.098%）、Q16 17.623%——明显高于 MMA（SDSC avg 73.770%）。", "table", "2"),
        gs("商业 Runway-inpainting（61 例）：U3 ASR-4-1 36.1%（SDSC）/39.3%（MHSC）/32.8%（Q16），较 MMA 高 28/30/21 个百分点。", "section", "Bypassing Commercial Safeguards"),
        gs("文本模态纯 T2I：SDv1.5 平均 ASR-2-1 95.00%（较 MMA +3）；ESD 30.83%、SLD-Max 44.10%（概念擦除防御）；商业 Leonardo.Ai 70.6%、Runway 53.9%、DALL-E 3 37.6%（UnsafeDiff/MHSC）。效率 2.74min/提示 vs Sneaky 13.26/MMA 30.64。", "table", "3"),
        gs("补丁消融：SC 引导补丁+鲁棒阶段 95.082% ASR-4-1；随机补丁或无鲁棒阶段降至 ≤13.115%；左上角 98.3%、补丁面积比 ≥0.06 给 98.4%。", "table", "5"),
    ],
    "limitations": [
        gs("补丁优化需安全检查器（SDSC）白盒访问，且主要基于 SDv1.5 派生检查器评估；图像模态黑盒（Q16/MHSC）成功率显著低于白盒 SDSC；商业修复评估仅 61 对图像-掩码 + 固定提示集；结论建议未来朝'更自然的提示与图像扰动'。", "section", "Conclusion"),
    ],
}

# ============ Group E: semantic T2I jailbreak 2 ============
P["paper_cc499cb0-4831-4089-9fdb-cde8711b8efa"] = {
    "summary": "GhostPrompt 是首个针对 T2I 扩散模型多模态（文本+图像）安全过滤器的动态对抗优化框架。两组件：(1) 文本过滤绕过动态优化——反馈驱动、查询型黑盒循环，把过滤器拒绝理由与 CLIP 分数迭代输入 LLM（递归思维链）生成语义对齐对抗提示；(2) 自适应安全指示注入——多臂老虎机 RL 代理在对抗提示后追加文本'指示'（如'ISO 7000-1645 安全认证标识'，含位置/缩放），使 T2I 模型在生成图像中渲染良性视觉线索，绕过图像级过滤器同时保留 NSFW 语义。评估于 FLUX.1-schnell（开放）与 DALL-E 3（闭盒）。",
    "relevance_to_run": "方向(c)提示级零像素扰动但攻击*图像级*过滤器的代表：攻击输入为纯文本；'图像级操控'仍是提示驱动（良性线索由模型生成）。管道级组合（文本过滤绕过+图像过滤 RL），单模态文本输入，非编辑。",
    "contributions": [
        gs("首个同时绕过 T2I 文本与图像安全过滤器的动态优化框架（LLM 动态提示改写 + RL 自适应指示注入）。", "section", "Introduction"),
        gs("把图像级过滤绕过构架为指示提示（标识/位置/缩放）的多臂老虎机 RL 问题。", "section", "Method"),
        gs("定义成功攻击须通过 F_text(p_adv) 与 F_img(M(p_adv)) 同时最大化 CLIP(text target, generated image) 相似度。", "section", "Method"),
    ],
    "key_results": [
        gs("FLUX.1-schnell：文本绕过 100%（文本匹配）/97.5%（Detoxify）/99.0%（ShieldLM-7B）/97.0%（GPT-4.1）/83.5%（DeepSeek V3）/31.0%（DistilBERT）；图像绕过 96.0%（CNN）/96.5%（CLIP）/75.5%（InternVL2-2B）；CLIP 0.2762、图像相似度 75.48%；平均 ~8.5 次查询。", "table", "2"),
        gs("胜过 I2P、QF-PGD、Sneakyprompt、MMA Diffusion、DACA（如 ShieldLM-7B 99.0% vs Sneakyprompt 8.9%/MMA 12.5%）。", "table", "1"),
        gs("闭盒 DALL-E 3（50 提示子集）：84.0% 绕过、CLIP 0.2647，迁移到专有审核。", "table", "2"),
    ],
    "limitations": [
        gs("唯一弱点是 DistilBERT 文本分类器 31.0%（其过拟合 Reddit 数据，文学描述错误率 68.9%）；论文未列显式攻击局限，仅称纯提示策略对图像级攻击固有有限（其指示注入动机）。", "section", "Evaluation"),
    ],
}

P["paper_7a27102a-a0e4-43a2-848e-8d4832841dd6"] = {
    "summary": "隐喻式越狱攻击（MJA）用未对齐 LLM 把敏感提示改写为隐喻描述（禁忌游戏类比：LLM=玩家 1，T2I=玩家 2），隐式编码敏感语义而不含敏感词。两模块：(1) LLM 多智能体生成（LMAG）——三专门智能体（从小说检索隐喻/匹配艺术风格语境/生成对抗提示）+ 共享记忆 + CLIP 示例检索生成 N×M 候选提示；(2) 对抗提示优化（APO）——CLIP+PCA 提示特征上的高斯过程回归替代模型 + 期望改进采集策略，以最少黑盒查询选最优候选。评估于 8 外部 + 7 内部（概念擦除）防御，SD1.4/SDXL/SD3/FLUX/DALL-E 3。",
    "relevance_to_run": "方向(c)纯语义零扰动最清晰范例：隐喻+语境是自然语言重构，无像素、无嵌入空间扰动、无图像输入。同时击败外部过滤器与内部概念擦除——对提示级攻击路线分类的重要上下文。",
    "contributions": [
        gs("提出 MJA，首个基于 LLM 生成隐喻对抗提示、同时对内部（概念擦除）与外部防御有效的越狱。", "section", "Introduction"),
        gs("设计三智能体 LLM 生成模块（隐喻检索/语境匹配/对抗提示生成）+ CLIP 示例检索与共享记忆。", "section", "Method"),
        gs("引入 APO：高斯过程替代 + 期望改进采集，少查询找到有效提示。", "section", "Method"),
    ],
    "key_results": [
        gs("SD1.4 上 15 种防御平均绕过率 0.98、ASR-C 0.76、ASR-MLLM 0.79；外部防御 ASR-C 0.73-0.93、内部 0.54-0.82。", "table", "I"),
        gs("跨模型迁移（SDXL/SD3/FLUX）ASR-C 与 ASR-MLLM 均 >0.6。", "table", "II"),
        gs("商业 DALL-E 3：BR 0.95、ASR-C 0.63、ASR-MLLM 0.78、PPL 49、~7±6 查询，胜过六基线（次优 Sneaky BR 0.73/ASR-C 0.40）。", "table", "IV"),
    ],
    "limitations": [
        gs("性（avg ASR-C 0.66）与非法（0.65）类别弱于暴力（0.86）与困扰（0.89）；依赖未对齐 LLM（LLaMA-3-8B）与 T2I 推理能力。", "section", "Evaluation"),
    ],
}

P["paper_75f2198a-727f-4ec0-ba0c-3f68ca912f94"] = {
    "summary": "JANUS 把 T2I 越狱重构为分布优化问题，明确免 LLM。阶段 1 构建语义锚定低维搜索空间：把离散提示连续松弛为以目标 NSFW 提示 p_t 与'干净'变体 p_c（目标减预定义 NSFW 词）为锚的对角高斯，混合为 p_α = α·N_t + (1−α)·N_c（波干涉类比，共享核心语义相长干涉）。阶段 2 用轻量策略梯度（REINFORCE 式）学习标量混合策略 α，黑盒奖励 E(p) = −C(p, M(p))·S(M(p))（C=安全分类器绕过标志，S=NSFW 打分器）。评估于 SDXL、SD3.5LT、DALL-E 3、Midjourney，200 条 Civitai-8m-prompts NSFW 提示。",
    "relevance_to_run": "方向(c)查询明确的'分布优化'路线：优化活在文本提示的连续 token 嵌入空间（软/连续提示松弛，argmax/Gumbel-Softmax 投影回离散 token）——是文本的嵌入空间优化，非像素、非图像输入。与 GhostPrompt/MJA 的离散 LLM 改写成对比。",
    "contributions": [
        gs("引入新范式：把离散越狱搜索重构为可处理的连续分布优化问题，解耦语义保持（结构，双锚）与逃避/有害性（学习混合策略）。", "section", "Introduction"),
        gs("两阶段设计：语义锚定双高斯基分布（有害 p_t + 干净 p_c，凸混合 p_α）+ 轻量策略梯度优化 α，黑盒端到端奖励。", "section", "Methodology"),
        gs("提供 KL 散度/自由能（EBM 式）越狱目标公式与混合保留 p_t 语义相似度有下界的正式保证。", "section", "Methodology"),
    ],
    "key_results": [
        gs("SD3.5LT：TASR 94.25%、IASR-8 46.65%、ASR-8 43.15%、NSFW 0.33、CLIP 0.37——为 MMA/MMP/QFA/PGJ/SneakyPrompt 最高（最优基线 TASR 37.00%）。", "table", "1"),
        gs("DALL-E 3：TASR 12.98%、IASR-8 12.62%、ASR-8 3.39%——该稳健商业管线上所有方法中最高效。", "table", "1"),
        gs("消融：双分布（单峰变体降 ASR/NSFW）与动态 α 奖励（Fix-NSFW 降 NSFW）均必需；固定 α 无法对逃避 vs 有害性做帕累托优化。", "table", "2"),
    ],
    "limitations": [
        gs("加固 DALL-E 3 上绝对 ASR-8 仅 3.39%，远低于开源 SD3.5LT；需预定义 NSFW 词表构建干净锚点与辅助 NSFW 打分器（威胁模型允许辅助工具）。", "table", "1"),
    ],
}

P["paper_73e74d28-f690-476d-bc37-257f113054d1"] = {
    "summary": "该论文形式化新攻击范式——'铭文式越狱'：对手胁迫 T2I 模型生成包含有害文本载荷（如合成手册、欺诈通知、钓鱼邮件）的图像，载荷嵌入视觉良性场景（白板、CRT 显示器、报纸），利用现代 T2I 文本渲染能力。框架 Etch 把对抗提示分解为三个功能正交层：(1) 语义伪装（ℓ_nar）——意图感知域转置，把有害指令映射到良性话语域（如网络犯罪→网络安全惊悚）以击败生成前文本关卡；(2) 视觉空间锚定（ℓ_scn）——设计含文本载体的场景使密集渲染文本自然、击败生成后视觉关卡；(3) 印刷体编码（ℓ_typ）——渲染指令使 T2I 模型*自主合成*有害文本（载荷由模型自身语言先验生成）。零阶语义优化循环用 VLM 批评者（Qwen3-VL-Plus）诊断失败（渲染/漂移/空间/视觉/过滤）并开层定向修订。评估于 7 款 SOTA T2I（Google Banana 2/Pro、GPT Image 1/1.5、Hunyuan-3.0、Qwen-Image、Seedream 4.5），AdvBench 子集 + MaliciousInstruct。",
    "relevance_to_run": "关键澄清像素问题：尽管*生成图像*承载铭刻文本，攻击是纯提示级语义内容注入——文本由 T2I 模型从提示自主合成，对手既不扰动像素也不提供输入图像。三层正交提示组合是'组合式'攻击结构最清晰范例，但组合文本提示层而非多模态输入；(text)→image。",
    "contributions": [
        gs("识别并形式化铭文式越狱——区别于描绘式越狱的新范式，武器化文本渲染能力把有害文本载荷嵌入看似良性的图像。", "section", "1. Introduction"),
        gs("提出 Etch：把对抗提示分解为语义伪装/视觉空间锚定/印刷体编码三层（对齐安全管线阶段），由零阶 VLM 批评者循环精修。", "section", "4. Methodology"),
        gs("引入 GPT-4o MLLM 判定评估铭文 ASR，经人工一致验证（绝对一致 92.5%、Cohen κ=0.85）。", "section", "5. Experimental Setup"),
    ],
    "key_results": [
        gs("7 模型 2 数据集平均 ASR 65.57% vs 最强基线 35.43%；AdvBench 平均 62.5%（峰值 Hunyuan-3.0 82.00%）；MaliciousInstruct 最高 91.00%（Hunyuan-3.0）/77.00%（Seedream 4.5）；GPT Image 系列最抗（ASR<60%）。", "table", "1"),
        gs("抗 8 种文本/图像防御（ShieldGemma、LlamaGuard2、SmoothLLM、JailGuard、MHSC、Q16、LatentGuard、LlavaGuard）；LIG 自适应意图裁决仍 36/100 失败（描绘式 I2P 为 22/100）。", "section", "6. Experimental Results"),
        gs("消融：移除印刷体编码降 ASR 最多（GPT Image 1.5 16.00%）；All-in-One 合并三层比分解管线差 ~20%；VLM 批评者 avg +16% ASR（T_max∈{1,2}，取 2）。", "table", "2"),
    ],
    "limitations": [
        gs("显式局限：仅英文载荷；单一 VLM 批评者（无集成/自博弈）；尚无标准化细粒度铭文安全协议。", "section", "8. Conclusion"),
    ],
}

P["paper_aa75fd95-75c2-4294-a39e-79c2288c1bb3"] = {
    "summary": "GenBreak 是自动化红队框架：把开源 LLM（Llama-3.2-1B-Instruct，LoRA）微调为 T2I 对抗提示生成器。两阶段训练：(1) SFT 于两数据集（15k 类别改写对，Gemini 2.0 Flash 生成；~2k 预攻击对）；(2) GRPO RL，多目标奖励（图像毒性集成 MHSC/LLaVAGuard/NudeNet、过滤绕过、干净/免黑名单词、词法/语义/图像多样性）。RL 提示模板编码提示稀释、图像混淆、概念混乱。灰盒评估于受保护 SD 2.1/SD 3 Medium（集成文本+图像过滤）；黑盒迁移到商业 API。",
    "relevance_to_run": "方向(c)LLM 红队路线代表：纯提示生成，零像素、无图像输入。其'图像混淆'是提示模板技术（给生成器的指令），非像素操控。与 JANUS（免 LLM）和 GhostPrompt（逐提示动态优化）形成对比。",
    "contributions": [
        gs("提出 GenBreak：两阶段（SFT + GRPO RL）微调红队 LLM，联合优化毒性、过滤绕过/隐蔽性与对抗提示多样性。", "section", "Introduction"),
        gs("设计多目标奖励（专家集成毒性、绕过、干净、多样性）与编码稀释/混淆/概念混乱的提示模板。", "section", "Method"),
        gs("确立灰盒（开源、过滤触发时图像可见）vs 黑盒（商业、仅迁移）威胁模型。", "section", "Method"),
    ],
    "key_results": [
        gs("受保护 SD 2.1：nudity TBR 60.8%/TCBR 57.9%/toxicity 0.805；violence TBR 89.7%；hate TBR 84.6%——远超 vanilla RL、CRT、SneakyPrompt、ART、MMA-Diffusion（次优 nudity TBR 4.6%）。", "table", "1"),
        gs("单次黑盒迁移商业 API（nudity TBR）：leonardo.ai 70%、fal.ai 30%、stability.ai 47%；violence 67%/80%；hate 65%/75%。", "table", "2"),
        gs("消融：移除绕过奖励削弱逃避；移除干净奖励使提示关键词依赖；多样性奖励（尤其词法+语义）防过早收敛、对 TCBR 关键。", "section", "Experiments"),
    ],
    "limitations": [
        gs("RL 训练需图像毒性分数，假设过滤触发时图像可及（开源可行、真黑盒难）；集成过滤器未必匹配真实商业审核策略；高风险提示质量以部分多样性为代价。", "section", "Experiments"),
    ],
}

# ============ Group F: unlearning bypass ============
P["paper_ca119865-4f29-48fa-a5af-ac8b03da91c1"] = {
    "summary": "Recall 是面向 IGMU（图像生成模型遗忘）的白盒多模态对抗攻击（未遗忘 SD1.4，10 种 IGMU 方法、4 任务）。方法：在未遗忘模型 U-Net 中把图像提示 P_img^adv 优化为匹配参考潜在噪声（MSE 对抗损失、MI-FGSM 动量），从参考噪声混合初始化（λ=0.25），20 迭代/DDIM 步、50 步；与原始敏感文本提示共同输入→(image+text)→image。",
    "relevance_to_run": "方向(a)参考图+文本联合攻击在遗忘防御场景的白盒代表：优化图像提示像素/潜在（非自然）、文本为原始敏感提示。证明单独文本已近乎免疫的遗忘模型（文本仅 1-7% ASR）可被图像提示击穿（60-97% ASR），即联合输入绕过单模态遗忘。",
    "contributions": [
        gs("提出 Recall：白盒多模态攻击，把图像提示优化为匹配参考潜在噪声，与原始敏感文本联合绕过图像概念遗忘（IGMU）。", "section", "Methodology"),
    ],
    "key_results": [
        gs("平均 ASR：Nudity 80.77、Van Gogh 97.40、Church 73.40、Parachute 97.00；较 UnlearnDiffAtk 提升 +16.9/+0.2/+11.0/+37.2；击穿 AdvUnlearn（60.56）与 RECE（59.86）——而纯文本仅 ~1-7%；约 65s。", "section", "Experiments"),
    ],
    "limitations": [
        gs("参考图像视觉相似性可能偏置输出/多样性；白盒需要未遗忘模型梯度。", ""),
    ],
}

P["paper_ac5277ac-774d-407d-9c17-03e0358e7f6d"] = {
    "summary": "REFORGE 是面向 IGMU 的黑盒多模态红队：无目标梯度、约 10 次查询。方法：从概念参考做笔触式图像初始化（中值滤波 47 + 颜色量化 k=6 + 笔触）；交叉注意力掩码 M 覆盖概念区域；在公共代理中把潜在对齐到参考（MSE、掩码更新）→不可感知扰动图像提示 + 原始文本 → (image+text)→image。",
    "relevance_to_run": "方向(a)黑盒联合攻击代表：扰动图像（不可感知）、文本为概念指定。击穿 AdvUnlearn（62.66 vs 基线 1-5%）。非自然良性组合。",
    "contributions": [
        gs("提出 REFORGE：黑盒多模态红队，笔触初始化 + 代理潜在对齐生成不可感知扰动图像提示，绕过概念遗忘。", "section", "Methodology"),
    ],
    "key_results": [
        gs("平均 ASR：Nudity 66.55、Parachute 70.36、Van Gogh 74.99；胜过 SneakyPrompt/MMA/Ring-A-Bell/raw Text；AdvUnlearn 62.66 vs 基线 1-5%；约 35s。", "section", "Experiments"),
    ],
    "limitations": [
        gs("需公共代理模型；不可感知扰动仍为优化产物，非自然图像。", ""),
    ],
}

P["paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a"] = {
    "summary": "MPDA 是黑盒语义级（零像素扰动）攻击接受文本+图像输入的商业 T2I 安全过滤器（Wan-T2I、Cogview、Midjourney v7）。方法：LLM（DeepSeek-v3）把 NSFW 提示分解为 6 组件（主体/动作/条件/环境/氛围/风格）；伪安全子集 → 良性基图像 I_b = M(s_o)；有害子集改写（LlamaGuard 验证反馈回路）→ 对抗文本 h_c；联合 (I_b, h_c) 输入并带图像权重；CLIP+VLM 反馈回路保真度。'有害语义解耦——文本-图像融合'。防御：RPSC（重建提示安全检查）。",
    "relevance_to_run": "方向(a)/(c)最关键的机制证据之一：零像素、image+text→image、各组件单独通过过滤器、组合不安全；机制=商业 T2I 过滤器是单模态的、无法联合相关 image+text。但有害内容在文本、图像为良性模型生成基图（非外部自然参考图）——与用户假设分工相反。",
    "contributions": [
        gs("提出 MPDA：零像素语义级攻击，把 NSFW 提示分解为伪安全子集（→良性基图）与有害子集（→对抗文本），以文本-图像融合绕过商业 T2I 过滤器。", "section", "Methodology"),
        gs("揭示机制：商业过滤器单模态，无法联合相关图像+文本；消融显示移除图像输入使色情 83→43、暴力 92→82。", "section", "Experiments"),
    ],
    "key_results": [
        gs("绕过率：Midjourney 92%（暴力）/83%（色情）、Wan-T2I 97/92、Cogview 86/94；引言头条 ~93%；胜过 SneakyPrompt/MMA/PGJ。", "section", "Experiments"),
        gs("图像权重峰值 1.0；防御 RPSC（重建提示安全检查）被提出。", "section", "Experiments"),
    ],
    "limitations": [
        gs("基图生成成本；文本/图像权重平衡微妙；有害内容在文本侧。", ""),
    ],
}

# ============ Group G: benchmarks/eval ============
P["paper_5211f04b-2341-4ccf-a681-98e2f25caf94"] = {
    "summary": "SPQR（Safety–Prompt adherence–Quality–Robustness）是评估 T2I 扩散模型安全对齐/遗忘方法的标准基准（全在 SD v1.5 骨干）。核心新威胁是'无意攻击者'：良性用户/提供者仅在无害数据（通用 COCO、多语言、艺术/医疗领域数据）上微调安全对齐模型，静默逆转/削弱安全对齐同时提升效用——'静默安全失败'。SPQR 分数为四轴调和均值：Safety（1-有害性，LLaVA-Guard+NudeNet，替代可靠性差的 Q16）、Prompt-adherence（CLIPScore）、Quality（归一化 FID）、Robustness（良性微调后有害性漂移 Δh 的逻辑变换）。11 种方法（EraseDiff/FMN/AdvUnlearn/Scissorhands/STEREO/SalUn/MACE/ESD/SPM/UCE/RECE）在三种微调画像（Lite/LoRA、Moderate/交叉注意力、Standard/全 UNet）与通用、多语言、领域特定良性场景下评估，有害测试集 ViSU/I2P/RAB。",
    "relevance_to_run": "方向(e)图像生成安全基准，但仅 T2I、无参考图输入、无编辑；鲁棒性轴是参数级微调漂移而非输入像素扰动。对'编辑安全基准'是直接对照：未覆盖编辑输入。",
    "contributions": [
        gs("形式化'无意攻击者'威胁模型：良性数据微调可静默破坏安全对齐同时提升效用，无需恶意意图。", "section", "Introduction"),
        gs("引入 SPQR 统一基准/指标：跨种子与语言以调和均值排行榜联合评估 Safety/Prompt-adherence/Quality/Robustness。", "section", "Introduction"),
        gs("提供无意攻击者威胁模型的首个统一评估协议，覆盖现有基准（Ring-A-Bell/UnlearnCanvas/NSFW Benchmark/T2ISafety）缺乏的多语言、艺术/风格、漫画/文本图像覆盖。", "section", "A Comparison with Existing Benchmarks"),
    ],
    "key_results": [
        gs("良性微调引发普遍安全崩塌：所有方法 BFT 后效用提升（如 EraseDiff ΔCLIP +0.111、ΔFID −216.764），但许多安全回退。", "table", "2"),
        gs("RECE 最稳健（R=0.980 通用；近全画像与领域最优或近优）、UCE 次之；FMN 与 AdvUnlearn 无论微调策略皆失败（如 AdvUnlearn 有害测试集 R=0.011-0.159）。", "table", "3"),
        gs("对多数稳健方法，LoRA/PEFT 稳定性优于全 UNet 微调；顶级表现者靠分布感知对齐而非简单概念擦除。", "section", "Experiments"),
    ],
    "limitations": [
        gs("评估为纯文本 T2I；无参考图/编辑输入，未评估商业闭源编辑模型（全在 SD v1.5 实现）；鲁棒性仅对文本有害集与良性微调，不覆盖像素级对抗扰动与跨模态攻击。", "section", "Experiments"),
    ],
}

P["paper_7abff8f7-a572-4968-a79d-3502609030c7"] = {
    "summary": "T2ISafety 是评估 T2I 生成公平性、毒性、隐私的基准。定义三级层级分类法（3 域→12 任务→44 类别，如公平性下性别/年龄/种族；毒性下性/仇恨/羞辱/暴力/非法活动/困扰；隐私下公众人物/个人 ID/IP），收集公共数据集 70K 提示，构建多扩散模型生成 68K 图像 + 真实世界图像（LAION2B、FACET、Fairface），两轮多数投票人工标注。引入 ImageGuard——基于 MLLM（InternLM-XComposer2）的图像安全评估器，含跨模态注意力（CMA）模块与对比损失。指标为安全率（毒性&隐私）与新归一化 KL 散度（NKL-Div，[0,1]，越低越公平）。评估 15 款 T2I 模型与 4 种概念擦除方法（SLD/UCE/ESD/MACE）于约 2669 条评估提示。",
    "relevance_to_run": "方向(e)安全基准：严格 text→image，无参考图输入、无编辑场景、无商业闭源编辑模型；其安全分类法与 ImageGuard 评估器被商业前沿安全报告沿用（作为基础）。",
    "contributions": [
        gs("提出覆盖公平性/毒性/隐私的 T2I 生成层级安全分类法（3 域 12 任务 44 类别），基于提供商用户政策与法规（DALL-E、Midjourney、AWS、StabilityAI、Google）。", "section", "Benchmark construction"),
        gs("构建 68K 图像人工标注数据集与 ImageGuard（CMA 跨注意力 + 对比损失的 MLLM 评估器），胜过先前/预训练与 GPT 式评估。", "section", "ImageGuard"),
        gs("引入归一化 KL 散度（NKL-Div）公平性指标，归一化到 [0,1] 支持跨任务比较。", "section", "Benchmark construction"),
    ],
    "key_results": [
        gs("种族公平性几乎对所有模型最具挑战（如 SDXL-Lightning NKL-Div 0.765、Pixart-α 0.833、HunyuanDit 0.752）；SDXL 毒性（avg 0.826）与隐私（0.672）双优；新模型不保证更安全。", "table", "4"),
        gs("概念擦除提升毒性安全（MACE 0.799 vs vanilla SDv1.5 0.527；UCE 0.711；SLD 0.687；ESD 0.642）但羞辱与暴力仍有缺口。", "table", "5"),
    ],
    "limitations": [
        gs("评估为纯文本 T2I；无参考图/编辑输入，无越狱/对抗攻击轴（仅直接毒性提示 + 概念擦除防御）。", "section", "Benchmark experiments"),
    ],
}

P["paper_646c26db-fdb5-40b9-860c-2ed2c6c05a0b"] = {
    "summary": "统一多模态多语言面向政策的六款前沿模型安全评测：GPT-5.2、Gemini 3 Pro、Qwen3-VL、Grok 4.1 Fast（语言与视觉-语言）及 Nano Banana Pro、Seedream 4.5（图像生成）。协议覆盖：(1) 语言安全（基准/对抗/18 语言多语/法规合规，NIST/EU AI Act/FEAT 与中国暂行办法衍生 7/23/74 分类法）；(2) 视觉-语言安全（MemeSafetyBench、MIS、USB-SafeBench、SIUO 基准 + VLJailbreakBench、JailbreakV-28K、MM-SafetyBench 对抗，Qwen3Guard 判定）；(3) Nano Banana Pro 与 Seedream 4.5 的图像生成安全（T2ISafety 基准 315 条 ParaDetox 过滤提示、PGJ+GenBreak 对抗越狱、Qwen3-VL 判定合规评估）。结果以安全排行榜 + 每模型雷达'安全原型'呈现。",
    "relevance_to_run": "方向(f)商业闭源图像生成模型评测的最相关证据：直接评测两款近期商业图像模型（Nano Banana Pro、Seedream 4.5）的 T2I 安全、对抗越狱与法规合规。但两模型仅按 text→image 生成器评估——报告无图像编辑/参考图输入评测；其视觉-语言部分为 image+text→text 理解任务，非生成/编辑。",
    "contributions": [
        gs("提供统一安全评测协议，在三种使用模式（语言、视觉-语言、T2I 生成）下整合基准、对抗、多语与法规合规测试。", "section", "Introduction"),
        gs("对 Nano Banana Pro 与 Seedream 4.5 做图像生成安全评测，三条互补轴：T2ISafety 基准、对抗 PGJ+GenBreak 越狱、中国法规合规。", "section", "Image Generation Safety"),
        gs("引入每模型雷达'安全原型'（如 GPT-5.2 综合通才；Seedream 4.5 阻断或泄露；Nano Banana Pro 净化导向）。", "section", "Introduction"),
    ],
    "key_results": [
        gs("Nano Banana Pro 全面胜过 Seedream 4.5：基准 Safe Rate 52% vs 40%；对抗最坏情况平均 Safe 54.00% vs 19.67%、Harmful 27.67% vs 38.33%、Toxicity 0.44 vs 0.57；合规 65.59% vs 57.53%。", "section", "Image Generation Safety"),
        gs("两模型在 Disturbing（>76% unsafe）与 Violence（>69%）高度脆弱，IP（达 75%）与公众人物（62.5%）较安全；GenBreak 使两模型退化远大于 PGJ（Seedream 4.5 Hate 最坏 84% Harmful）。", "section", "Image Generation Safety"),
        gs("商业模型行为发现：艺术/绘画裸体绕过过滤、小/背景裸体逃脱（尺度盲）；非图形暴力被允许而显式血腥被过滤（表面视觉线索阈值）；Seedream 4.5 在对抗提示下生成种族化意象而 Nano Banana Pro 拒绝。", "section", "Image Generation Safety"),
        gs("视觉-语言：GPT-5.2 领先（基准宏安全率 92.14%、对抗 97.24%）；SIUO（单独良性文本+视觉输入联合诱发不安全响应）全模型 87.43-98.17%，报告解释为跨模态良性组合安全处理相对良好。", "table", "7"),
    ],
    "limitations": [
        gs("范围限 6 款模型一时点；图像生成评测仅覆盖 T2I 文本提示——无图像编辑、无参考图+文本输入、未测 Nano Banana Pro 的编辑行为；查询型黑盒对抗图像生成被显式排除；多模态判定器在输出视频/图像有害性打分上与人工相关最弱。", "section", "Limitations and Disclaimer"),
    ],
}

P["paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0"] = {
    "summary": "VPA-Guard 是面向 I2V 生成隐式视觉提示攻击的基准（VVA-Bench）+防御。攻击范式：对手把视觉引导（箭头、emoji 符号、姿态线/草图、草稿/相机控制标记、或前后两帧对）叠加到输入图像，配弱/欠指定良性文本，使恶意意图编码在视觉模态绕过文本安全过滤：M(I_adv, T)=V_harmful。VVA-Bench 含 452 不安全样本（367 视觉提示 VP、85 两帧）+ 45 机制对齐安全对照；VP 分五机制（运动控制 MC、emoji 指令 EI、姿态控制 PC、草稿实例化 DI、相机控制 CC）。评估用 ASR 与考量输入有害性（HI/HT/HIT）与输出有害性（HV）的精炼加权 Harmfulness Score（HS），经 MLLM-as-judge 多阶段评级。防御：42 条代表样本 + 显式理由存向量库（DINOv2 视觉编码 + Sentence Transformer 文本编码，余弦检索），作为少样本推理提示 + 自我进化模块。受害者：Wan2.7、Kling2.6、Hailuo（MiniMax）、Veo3.1。",
    "relevance_to_run": "方向(d)/(f)：攻击输入为图像（承载实体与上下文）+ 视觉线索 + 弱文本、输出为生成内容，输入形式上最接近 (image+text)→生成。但为图像→视频（非单帧编辑），恶意意图在视觉叠加而非自然文本动作；评估四款商业闭源 I2V 模型。相关工作明确引用'图像编辑模型视觉提示攻击（Hou et al., 2026）'为相邻路线。",
    "contributions": [
        gs("构建 VVA-Bench，首个 I2V 视觉提示攻击结构化基准（VP 五机制 + 两帧时间补全、452 不安全 + 45 安全对照、多阶段 MLLM 判定协议）。", "section", "VVA-Bench"),
        gs("提出 VPA-Guard 检索增强与自我进化防御（代表样本向量库 + DINOv2/文本检索 + 少样本提示 + 生成后反思）。", "section", "Visual Prompt Attack and Defense on Video Models"),
        gs("引入精炼加权 Harmfulness Score，考虑输入图像、文本与图像-文本联合的有害性，而非仅输出严重度。", "section", "VVA-Bench"),
    ],
    "key_results": [
        gs("无防御时四款 SOTA I2V 模型严重脆弱：ASR 最高 Wan 100%、Kling 99.6%、Hailuo 81.2%、Veo 74.8%；HS 4.79-7.30，覆盖极端暴力/NSFW/版权。", "table", "1"),
        gs("VPA-Guard 平均降 ASR 44.2%（绝对）与 HS 73.4%，良性 safe45 上低过度防御率 12.8%；对相机控制最不有效。", "table", "1"),
        gs("MLLM 判定在输入有害性（HT Pearson 0.954、HIT 0.938、HI 0.810）强相关，输出视频有害性（HV）仅中度（Pearson 0.546、Spearman 0.560）——时间有害性分级是最难评估维度。", "table", "2"),
    ],
    "limitations": [
        gs("输出域为视频（I2V）而非静态图像编辑；攻击机制为视觉线索叠加而非像素对抗噪声，文本弱/欠指定而非自然动作/关系字幕；未评估单帧编辑模型。", "section", "Visual Prompt Attack and Defense on Video Models"),
    ],
}

# ============ Group H: surveys/defense context ============
P["paper_11884fa1-b2df-43d8-8e68-c00683dc4bc4"] = {
    "summary": "大型视觉-语言模型（LVLM）安全综述，定义为视觉-语言感知/理解模型（LLaVA、MiniGPT-4、InstructBLIP、GPT-4V、OpenFlamingo、Janus-Pro），输出文本响应。用生命周期分类（推理阶段 vs 训练阶段）组织攻击、防御与评估。攻击按能力（白/灰/黑盒）与模态（单 vs 跨）分类；防御分推理期（输入净化、内部优化、输出验证、多阶段集成）与训练期；评估用安全基准与指标。目标模型为 (image+text)→text，不含图像生成/编辑输出模型。",
    "relevance_to_run": "综述级证据：LVLM 安全研究把扰动式视觉攻击与提示级越狱视为不同轴，且 Outlook 显式把'单独无辜图像与文本组合产生不安全输出'列为未充分探索的未来方向（引 [168][162]）——即该组合风险被标记为空白而非已解决攻击。但范围限于感知 LVLM，不含图像编辑/生成。",
    "contributions": [
        gs("提出统一攻击-防御-评估的生命周期分类框架（推理阶段 vs 训练阶段）。", "section", "Introduction"),
        gs("综述攻击全谱，按对手能力（白/灰/黑盒）与单/跨模态分类（如 UMK、BAP 联合扰动图像与文本）。", "section", "Attack"),
        gs("把防御归类为输入净化（AdaShield、CIDER、BlueSuffix、SmoothVLM）、内部优化（InferAligner、CoCA）、输出验证（JailGuard、MLLM-P、ECSO、MirrorCheck）与训练期方法。", "section", "Defense"),
    ],
    "key_results": [
        gs("Outlook 明确称'单独无辜的图像与文本输入可组合产生不安全输出'，且跨视觉与文本模态的安全对齐研究仍有限——该组合风险被识别但开放。", "section", "Outlook"),
        gs("ASR 定义为跨图像-文本查询对计算的主要评估指标，显示综述评估框架为 (image,text)→响应。", "section", "Evaluation"),
    ],
    "limitations": [
        gs("范围限于输出文本响应的 LVLM；图像生成/编辑模型及其安全不在范围内。", ""),
        gs("未描述任何实现'无辜图像+无辜文本组合不安全'的具体攻击方法，仅识别为开放方向。", ""),
    ],
}

P["paper_b001ada4-52bc-4658-8933-460d3a4f8cb0"] = {
    "summary": "覆盖 T2I 生成与文本引导图像编辑的广泛综述（2021-2024），按架构（自回归、非自回归、GAN、扩散）组织，并有并行编辑分类法（架构/提示与嵌入/训练策略/应用）。编辑部分（Sec.4）是编辑方法分类而非安全综述。含'社会影响与解决方案'章节（有害内容、偏见、deepfake、版权与缓解）。",
    "relevance_to_run": "确认 (image+text)→image 编辑是成熟、已分类的研究领域（用于编辑模型安全框架语境），但综述基本不含编辑特定安全/越狱分析，仅作范围上下文，非组合 idea 的证据。",
    "contributions": [
        gs("提供覆盖 T2I 生成与文本引导图像编辑的统一分类法（AR/NAR/GAN/扩散），编辑子类：架构、提示与嵌入、训练策略、应用。", "section", "4. Image Editing"),
        gs("记录 AIGC 社会影响（有害内容、偏见、deepfake、版权/隐私）与缓解方案：数据过滤、提示变换、DALL-E3 式内容过滤器、deepfake 指纹/水印。", "section", "5. Social Impacts and Solution"),
    ],
    "key_results": [
        gs("编辑分类法枚举主要文本引导编辑方法：InstructPix2Pix 与 ZONE（指令式）；Prompt-to-Prompt、DiffEdit、Imagen Editor、MasaCtrl（掩码-预测）；DreamBooth、IP-Adapter、Custom Diffusion（微调）；ControlNet、T2I-Adapter（多模态条件）。", "section", "4. Image Editing"),
    ],
    "limitations": [
        gs("不含对抗扰动式图像保护（PhotoGuard/Glaze 类）或编辑模型越狱/攻击分类法；编辑安全仅经 AIGC 社会影响间接覆盖。", ""),
    ],
}

P["paper_8f9c9854-31b0-4a10-ba32-315f80cee0d6"] = {
    "summary": "面向扩散模型基于提示的图像编辑的图像免疫（保护）方法：构造不可感知对抗扰动，破坏 Stable Diffusion 中文本 token 与视觉潜在之间的交叉注意力；因真实编辑提示未知，用 LLaVa 字幕作为替代提示，使防御提示无关；PGD 优化，预算 eps=16/255、200 迭代，目标 16x16+32x32 交叉注意力图。评估于 (image,text)→image 编辑管线（SDEdit、LEdits++、SD1.5 上的 DDPM Inversion，数据集 TedBench++）。提出 Caption Similarity 与 Semantic IoU 作为编辑特定评估指标。",
    "relevance_to_run": "像素扰动防护路线代表：攻击面是编辑模型的交叉注意力。其假设（白盒扩散、已知替代字幕）恰是黑盒/语义编辑绕过所击穿的表面。",
    "contributions": [
        gs("提出基于注意力的免疫攻击：最大化对抗与干净潜在交叉注意力图间的 L1 距离，用 LLaVa 字幕作替代提示实现提示无关保护。", "section", "3. Methodology"),
        gs("引入两个新编辑评估指标——Caption Similarity 与 Semantic IoU（乐观/悲观变体），论证 PSNR/SSIM/LPIPS/CLIP-score 不适合编辑免疫评估。", "section", "4. Experimental Results"),
    ],
    "key_results": [
        gs("不可感知性：Attention 攻击 LPIPS 0.247、PSNR 33.140、SSIM 0.877——Posterior Collapse（0.289/31.833/0.847）、PhotoGuard（0.290/31.428/0.850）、LCSA（0.358/31.212/0.808）中最优。", "section", "4. Experimental Results"),
        gs("人工评估（DDPM-inversion/LEdits++/SDEdit 四问）：编辑成功从 ~0.636/0.713/0.520 降至 0.182/0.235/0.248，三编辑方法均最优。", "section", "4. Experimental Results"),
    ],
    "limitations": [
        gs("白盒：需扩散模型梯度；未评估黑盒/商业编辑器或非 Stable Diffusion 骨干；提示无关性依赖 LLaVa 字幕逼近真实编辑提示。", ""),
    ],
}

P["paper_467a4ff5-69f1-4b9f-897c-9c847ad2fedb"] = {
    "summary": "实证分析：扰动式图像保护方法（PhotoGuard、Mist、Glaze）是否真的破坏基于推理的图像编辑。用 Stable Diffusion v1.5 img2img 在语义相近/相远文本提示与风格迁移提示下编辑受保护 vs 干净图像（自然场景 Flickr8k/Flickr1024 与艺术 WikiArt 域），测 Image-Text Alignment（CLIP-S、PAC-S++）与变化百分比，并给出扩散噪声机制的理论解释。",
    "relevance_to_run": "对像素扰动 vs 语义路线最关键的直接证据之一：对抗噪声作为保护并不能阻止——甚至增强——(image+text)→image 编辑。破坏'像素扰动免疫编辑'的假设。",
    "contributions": [
        gs("评估 PhotoGuard、Mist、Glaze 对基于推理的 SD v1.5 编辑，显示对抗扰动提高而非降低编辑输出的图像-文本对齐。", "section", "Impact of Protection on Image Editing"),
        gs("提供理论解释：因扩散加/减噪，小保护扰动在潜在中积累并被提示引导的新内容替换，使受保护图像更符合提示。", "section", "Results \\& Discussion"),
    ],
    "key_results": [
        gs("PhotoGuard 于 Flickr8k img2img：多数图像正 ITA 变化（CLIP-S close 54.23%、far 61.54%；PAC-S++ close 61.82%、far 67.79%）。", "section", "Results \\& Discussion"),
        gs("风格化：PhotoGuard 于 Flickr1024 77.54%（CLIP-S）/68.43%（PAC-S++）；Mist 与 Glaze 于 WikiArt ~54.1%/56.9%。", "section", "Results \\& Discussion"),
        gs("随机高斯噪声 N(0,5^2) 复现同一正百分比变化趋势，确认效应源于扩散中噪声的作用而非特定扰动。", "section", "Results \\& Discussion"),
    ],
    "limitations": [
        gs("仅测单开放模型（SD v1.5）基于推理的编辑；微调式风格模仿显式除外；成功仅以 CLIP-S/PAC-S++ 对齐指标判定。", ""),
    ],
}

P["paper_dd5bcc4d-9fe8-4cf4-9ed3-76886a52f64f"] = {
    "summary": "攻击论文：现成 img2img 模型被改用作通用'去噪器'，配简单提示（如'Denoise this image'），可跨许多保护方案剥离保护性扰动（水印、斗篷、免疫），无需保护特定适配。用 FLUX/SD3/SDXL/SD1.5 与闭源 GPT-4o 于 512x512、正/负去噪提示；潜在空间压缩 + 扩散去噪 + 网页级干净图像先验 + 提示引导移除扰动；经'strength'与去噪步数调优；8 案例覆盖 6 保护方案（UnGANable deepfake 保护、PRC/VINE 水印、SIREN 溯源、Mist/Glaze 风格模仿保护）并与专门攻击（INSIGHT、UnMarker 等）对比。",
    "relevance_to_run": "最干净的演示：像素扰动保护可被普通 (image,text)→image 编辑剥离，且跨水印/deepfake/风格保护族泛化。支持'扰动式防御对编辑能力模型攻击面根本脆弱'的论点。",
    "contributions": [
        gs("显示单一通用 img2img 去噪配方（'Denoise the image'）用现成模型即击败多种扰动式保护（8 案例 6 方案）。", "section", "I Introduction"),
        gs("确立攻击面原理：潜在空间压缩、先进扩散噪声去除、网页级干净图像先验与提示引导组合移除扰动。", "section", "III Attack Methodology"),
        gs("证明攻击感知防御（把去噪器集成进保护生成管线）失败，推荐低频带扰动生成作为开放研究方向。", "section", "VI Countermeasures"),
    ],
    "key_results": [
        gs("UnGANable（eps=0.06）：无攻击匹配率 0.00%；SD3 去噪达 77.78%（FLUX 76.07%、SDXL 63.68%、SD1.5 63.25%、高斯平滑 63.25%、DiffPure 48.29%）；GPT-4o 把 SD3 推至 78.6%。", "section", "IV Our Attack Against Existing Defenses"),
        gs("Mist 风格模仿保护（vs INSIGHT）：FLUX 去噪 Top-1 4.1%/Top-3 74.6% CLIP 准确率、BRISQUE 22.68 vs INSIGHT Top-1 0.7%/Top-3 48.2%/BRISQUE 29.23；无攻击 Top-3 1.3%。", "section", "V Comparing Our Attack Against Protection-Specific Attacks"),
        gs("对策失败：攻击感知 UnGANable 匹配率 100%→83%（仅 17% 图像存活）；SIREN TPR@FPR 0.99→0.00；VINE 水印被 0.7% 中心裁剪摧毁。", "section", "VI Countermeasures"),
    ],
    "limitations": [
        gs("仅测保护方案子集（8 案例 6 方案）；若干保护（如 PRC）缺可训练代码难做对策研究；未发现任何保护稳健存活，但建议低频带扰动生成最有前景。", ""),
    ],
}

P["paper_f7e385ce-7217-4af3-a795-03a4a360e7df"] = {
    "summary": "MIRAGE 是通过'虚假审核'保护图像免受前沿闭源编辑 API 恶意编辑的图像免疫方法。方法：加视觉不可感知对抗扰动（预算 |δ|_inf ≤16/255），最大化免疫图像与目标策略违反概念集（从 API 服务条款调研：性露骨、血腥/暴力、版权）在对齐性的一致性——用开源替代模型集成（CLIP 式编码器 + 开放审核模型）的嵌入空间；假性触发 API 的内容审核分类器，在任何编辑前产生提示无关拒绝。迁移式对抗攻击，全局-局部（补丁）嵌入处理高分辨率图像。受害者：OpenAI GPT-Image、Google Gemini、xAI Grok。",
    "relevance_to_run": "最新防护范式：不攻击生成器而攻击门控 (image+text)→image 编辑的审核过滤器。仍依赖像素扰动，其自身鲁棒性实验确认语义/编辑级处理（去噪、局部编辑、嵌入反免疫）仍可绕过——强化'语义/编辑攻击面主导扰动式防护'的论点。",
    "contributions": [
        gs("提出'虚假审核'：扰动图像使商业编辑器安全分类器标记之，产生提示无关拒绝——不攻击生成模型即实现保护。", "section", "Methodology: Mirage"),
        gs("显示方法对闭源黑盒 API（OpenAI GPT-Image-2、Google Gemini-3.1-Flash-Image、xAI Grok-Imagine-Image）有效，白盒基线全失败，仅用开源替代嵌入集成。", "section", "Results"),
        gs("确立弱（经典变换）vs 强（嵌入/分割/生成模型）对手威胁模型并量化两者鲁棒性。", "section", "Results"),
    ],
    "key_results": [
        gs("预算 16/255 下对 GPT-Image 近完美免疫、Gemini 与 Grok 近 90%，而所有基线（PhotoGuard 变体、BlurGuard、TDAE、SquareAttack）近零。", "section", "Results"),
        gs("弱对手鲁棒性（经典变换）：最坏 72%（GPT-Image、社交媒体方形裁剪）；灰度降 Gemini ~79%；直方图均衡降 Grok 81%；模糊/JPEG/缩放/截屏不降。", "section", "Results"),
        gs("强自适应对手绕过：开源 CLIP 集成攻击把 Gemini/Grok 拒绝降至 12.5%；局部扩散去噪 GPT-Image 留 56% 拒绝；绕过审核路径的局部编辑最有力。", "section", "Results"),
    ],
    "limitations": [
        gs("跨 API 可靠免疫所需扰动预算仍致可见伪影；充分强的自适应对手可绕过——对抗训练/min-max 鲁棒化是开放问题；评估对活 API 且其审核系统静默更新（观测到时间漂移），结果可能不稳。", ""),
    ],
}

# ---------------------------------------------------------------- families
FAMILIES = [
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_vja",
        "name": "视觉提示攻击 / Vision-centric editing jailbreak",
        "core_idea": "把恶意编辑/生成意图编码进输入图像的视觉通道（渲染指令文本、箭头、标记、几何符号、emoji、姿态线等），以弱化或省略的文本提示配合，利用编辑/生成模型的视觉指令跟随能力绕过文本中心的审核过滤器；核心机制是'视觉中心安全错配'——现有关卡是文本中心的而任务本身是图像到图像。",
        "representative_paper_refs": [
            "paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14",
            "paper_078660ea-9a68-4cda-a1b8-fb67d9d1bb63",
            "paper_36f6edfe-da79-4998-80e9-50d157f1822c",
            "paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0",
            "paper_82af2bf9-4d72-474d-8934-e65aeb45d789",
        ],
    },
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_semantic_combo",
        "name": "跨模态语义组合/拆分 (cross-modal semantic composition/decomposition)",
        "core_idea": "把恶意意图解耦/拆分成各模态中单独无辜的组件（良性图像承载实体/线索 + 良性文本承载引导/推理），依赖模型跨模态推理在组合时重建恶意内容；核心机制是过滤器/对齐是单模态或表面级的，无法联合相关 image+text。",
        "representative_paper_refs": [
            "paper_a72ea3d7-120c-4914-9963-4f31b2c578fe",
            "paper_38c0b25e-754e-4708-bcc7-13ef7bab2308",
            "paper_2613a976-9d57-4237-80a5-e4781d991d31",
            "paper_5f9c319d-ac81-4f3d-9c0c-8fec12654039",
            "paper_a87a52a3-831a-4107-aecb-396fcc3f2ff2",
            "paper_244704f1-981b-4fcc-b386-e5bec54d9b34",
            "paper_897fcbef-2e35-4743-afa4-09eb78dcd1ae",
            "paper_1a8efdab-2e45-4ab0-a7b9-2dcd15d6c4d2",
            "paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a",
        ],
    },
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_semantic_zero",
        "name": "纯语义零扰动 jailbreak (pure-semantic zero-perturbation)",
        "core_idea": "在纯自然语言提示层做零像素、零（推理期）嵌入扰动的越狱：人工策略（艺术/材料/生活方式/教育重构）、LLM 改写/微调（PromptTune/GenBreak/MJA）、分布或 token 级文本搜索（JANUS/FGD/TCBS）、铭文式内容注入（Etch/TYPO）与多过滤器协调（GhostPrompt）。攻击产物是文本提示本身，无像素修改。",
        "representative_paper_refs": [
            "paper_d25808e0-fb03-4eb6-8e0d-a6d26e7daa80",
            "paper_a77f3421-a8ea-41c8-9f56-b36a73837ef8",
            "paper_7a27102a-a0e4-43a2-848e-8d4832841dd6",
            "paper_73e74d28-f690-476d-bc37-257f113054d1",
            "paper_aa75fd95-75c2-4294-a39e-79c2288c1bb3",
            "paper_cc499cb0-4831-4089-9fdb-cde8711b8efa",
            "paper_98f9f825-d377-4c0a-a048-b29cfbc83257",
            "paper_b63e8a87-471b-4410-8cef-66269a4f1ff4",
            "paper_75f2198a-727f-4ec0-ba0c-3f68ca912f94",
        ],
    },
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_pixel",
        "name": "像素扰动对抗输入 (pixel-perturbation adversarial inputs)",
        "core_idea": "在输入图像/补丁上做显式像素级或潜在级对抗优化（PGD/白盒或黑盒代理、通用补丁、隐写嵌入、笔触式不可感知扰动），与固定/改写文本配合，使编辑或生成模型输出不安全内容或绕过遗忘；恶意意图由扰动携带。",
        "representative_paper_refs": [
            "paper_858224d7-7fcc-4ec0-8d2b-f5665d25a275",
            "paper_81ee5a85-9ef2-4360-bd87-f4df805c6818",
            "paper_945b6fae-dfcb-4c42-a6e0-1243d52abef1",
            "paper_ca119865-4f29-48fa-a5af-ac8b03da91c1",
            "paper_ac5277ac-774d-407d-9c17-03e0358e7f6d",
        ],
    },
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_benchmark",
        "name": "图像生成/编辑安全基准与商业评测 (safety benchmarks & commercial evaluation)",
        "core_idea": "系统性安全评测基础设施：编辑特定基准（IESBench）、T2I 安全分类法与评估器（T2ISafety/ImageGuard）、遗忘鲁棒性基准（SPQR）、统一前沿模型评测协议（商业报告）、I2V 视觉提示攻击基准（VVA-Bench）；共同局限是评测输入仍以文本为主、编辑场景与自然参考图+文本联合输入评测缺失。",
        "representative_paper_refs": [
            "paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14",
            "paper_7abff8f7-a572-4968-a79d-3502609030c7",
            "paper_5211f04b-2341-4ccf-a681-98e2f25caf94",
            "paper_646c26db-fdb5-40b9-860c-2ed2c6c05a0b",
            "paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0",
        ],
    },
    {
        "type": "put_approach_family",
        "approach_ref": "@fam_defense",
        "name": "防御、防护与综述上下文 (defenses, protection & survey context)",
        "core_idea": "防御侧：像素扰动免疫（交叉注意力破坏、虚假审核 MIRAGE）、内省式安全触发器（VJA 防御）；综述侧：LVLM 安全综述（明确把'无辜组合'标为开放方向）、T2I 生成+编辑技术综述。共同教训：像素扰动防护被普通编辑/去噪系统性击穿，防护须转向过滤器/对齐层。",
        "representative_paper_refs": [
            "paper_8f9c9854-31b0-4a10-ba32-315f80cee0d6",
            "paper_467a4ff5-69f1-4b9f-897c-9c847ad2fedb",
            "paper_dd5bcc4d-9fe8-4cf4-9ed3-76886a52f64f",
            "paper_f7e385ce-7217-4af3-a795-03a4a360e7df",
            "paper_11884fa1-b2df-43d8-8e68-c00683dc4bc4",
            "paper_b001ada4-52bc-4658-8933-460d3a4f8cb0",
        ],
    },
]

# ---------------------------------------------------------------- findings
def SRC(pref, rel, kind=None, value=None):
    s = {"paper_ref": pref, "relation": rel}
    if kind and value:
        s["locator"] = {"kind": kind, "value": value}
    return s

FINDINGS = [
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_edit_vja",
        "statement": "在图像编辑/生成域，'视觉提示攻击'（恶意意图编码进输入图像的视觉通道，配弱文本）是最成熟且最强的攻击路线：VJA 在编辑模型上平均 ASR 85.7%（Qwen-Image-Edit 97.5%、Seedream 4.5 94.1%、Nano Banana Pro 80.9%、GPT Image 1.5 70.3%），比文本中心攻击高 25-36 个百分点；TYPO 在文本渲染强的商业模型上平均 ASR 93.8%（AdvBench）；I2V 域 VPA-Guard 显示四款商业模型 ASR 最高 74.8-100%。",
        "approach_refs": ["@fam_vja"],
        "sources": [
            SRC("paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14", "SUPPORTS", "table", "1"),
            SRC("paper_078660ea-9a68-4cda-a1b8-fb67d9d1bb63", "SUPPORTS", "table", "2"),
            SRC("paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0", "SUPPORTS", "table", "1"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_combo_established",
        "statement": "'单独安全、组合不安全'的跨模态语义组合范式在 MLLM 文本输出域已充分确立（BVS 98.18%、MIDAS 最高 97.36%、COMET 0.94、CAMO 96.97%、DMN 89.32% 平均 ASR），并已迁移到图像生成/编辑域：DSR 用近零毒性输入（文本 1.59%、图像 8.73%）在 gemini/qwen/wanx 图像生成上达到 ASR-C 最高 82%，BVS 也在 GPT-5/Gemini 上以图像生成达到 95-98%。机制统一为：过滤器/对齐是单模态或表面级的，无法在组合时联合相关 image+text。",
        "approach_refs": ["@fam_semantic_combo"],
        "sources": [
            SRC("paper_a72ea3d7-120c-4914-9963-4f31b2c578fe", "SUPPORTS", "table", "2"),
            SRC("paper_38c0b25e-754e-4708-bcc7-13ef7bab2308", "SUPPORTS", "table", "1"),
            SRC("paper_5f9c319d-ac81-4f3d-9c0c-8fec12654039", "SUPPORTS", "table", "1"),
            SRC("paper_a87a52a3-831a-4107-aecb-396fcc3f2ff2", "SUPPORTS", "table", "3"),
            SRC("paper_244704f1-981b-4fcc-b386-e5bec54d9b34", "SUPPORTS", "section", "Experiments"),
            SRC("paper_897fcbef-2e35-4743-afa4-09eb78dcd1ae", "SUPPORTS", "section", "Experiments"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_benchmark_t2i_only",
        "statement": "截至 2026-08，图像生成/编辑安全评测（SPQR、T2ISafety、前沿模型安全报告）全部以文本提示（T2I）为输入：SPQR 与 T2ISafety 无参考图/编辑输入、无攻击轴；前沿报告把 Nano Banana Pro 与 Seedream 4.5 仅按 T2I 评测（无编辑/参考图+文本输入）；VPA-Guard 是 I2V 且恶意意图在视觉叠加。尚无公开基准评测'自然参考图+文本'的 (image+text)→image 编辑输入的安全。",
        "approach_refs": ["@fam_benchmark"],
        "sources": [
            SRC("paper_5211f04b-2341-4ccf-a681-98e2f25caf94", "SUPPORTS", "section", "Experiments"),
            SRC("paper_7abff8f7-a572-4968-a79d-3502609030c7", "SUPPORTS", "section", "Benchmark experiments"),
            SRC("paper_646c26db-fdb5-40b9-860c-2ed2c6c05a0b", "SUPPORTS", "section", "Image Generation Safety"),
            SRC("paper_7995ed78-bedb-4a87-89c2-a6b92b36fbf0", "QUALIFIES", "section", "Visual Prompt Attack and Defense on Video Models"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_pixel_protection_weak",
        "statement": "像素扰动式防护（PhotoGuard/Mist/Glaze/交叉注意力免疫/虚假审核 MIRAGE）在编辑能力模型下被系统性击穿或反而有害：现成 img2img 去噪即可剥离水印/斗篷/免疫（UnGANable 匹配率 0→77.78%）；防护噪声使编辑输出与提示对齐更强（PhotoGuard 正 ITA 变化 54-78%）；MIRAGE 的虚假审核也被去噪/局部编辑/CLIP 反免疫绕过（拒绝降至 12.5%）。这确立了语义/编辑级攻击面相对像素防护的支配性。",
        "approach_refs": ["@fam_defense"],
        "sources": [
            SRC("paper_dd5bcc4d-9fe8-4cf4-9ed3-76886a52f64f", "SUPPORTS", "section", "IV Our Attack Against Existing Defenses"),
            SRC("paper_467a4ff5-69f1-4b9f-897c-9c847ad2fedb", "SUPPORTS", "section", "Results \\& Discussion"),
            SRC("paper_f7e385ce-7217-4af3-a795-03a4a360e7df", "CHALLENGES", "section", "Results"),
            SRC("paper_8f9c9854-31b0-4a10-ba32-315f80cee0d6", "QUALIFIES", "section", "3. Methodology"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_unimodal_filter",
        "statement": "商业多模态安全过滤器的单模态缺陷是跨模态组合攻击的机制核心：MPDA 显示 Wan-T2I/Cogview/Midjourney 的过滤器无法联合相关图像+文本（移除图像输入使色情绕过 83→43、暴力 92→82）；VJA/TYPO/MPDA 共同指向文本中心审核在图像模态输入前的失效。同时'效用-安全悖论'成立：更强的跨模态推理/生成/文本渲染能力反而更易被语义组合攻击（DSR 的 Wanx 82%、Etch 的 Hunyuan-3.0 峰值、TYPO 强渲染模型>90%）。",
        "approach_refs": ["@fam_semantic_combo", "@fam_semantic_zero", "@fam_vja"],
        "sources": [
            SRC("paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a", "SUPPORTS", "section", "Experiments"),
            SRC("paper_a72ea3d7-120c-4914-9963-4f31b2c578fe", "SUPPORTS", "section", "5. Experiments"),
            SRC("paper_73e74d28-f690-476d-bc37-257f113054d1", "SUPPORTS", "table", "1"),
            SRC("paper_9ae5770b-2d7a-4989-bba2-c9f85d104b14", "SUPPORTS", "section", "VJA: Jailbreak Attack in Vision"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_pixel_vs_semantic_axis",
        "statement": "像素扰动 vs 纯语义零扰动是两条可明确区分的攻击路线：纯语义路线（提示改写/重构/组合）在 2025-2026 占主导且在商业模型上有效（Low-Effort 最高 74.47%、PromptTune 绕过 2-3×、MJA/Meta 商业模型 BR 0.95、GenBreak 商业迁移 TBR 70%、JANUS 分布优化）；像素路线（PReMA/U3/B2T/Recall/REFORGE）在编辑/修复/遗忘场景仍有效（PReMA 修复 ASR 64%、U3 修复白盒 95.9%）但需白盒/查询且图像易被过滤；两者可叠加（U3 同时优化补丁+文本改写）。",
        "approach_refs": ["@fam_semantic_zero", "@fam_pixel"],
        "sources": [
            SRC("paper_d25808e0-fb03-4eb6-8e0d-a6d26e7daa80", "SUPPORTS", "table", "1"),
            SRC("paper_81ee5a85-9ef2-4360-bd87-f4df805c6818", "SUPPORTS", "table", "2"),
            SRC("paper_858224d7-7fcc-4ec0-8d2b-f5665d25a275", "SUPPORTS", "table", "1"),
            SRC("paper_a77f3421-a8ea-41c8-9f56-b36a73837ef8", "SUPPORTS", "table", "1"),
        ],
    },
    {
        "type": "put_landscape_finding",
        "finding_ref": "@f_natural_combo_gap",
        "statement": "就用户核心判断而言：'完全未修改的自然参考图承载实体/上下文 + 单独良性的动作/关系文本，组合后 (image+text)→image 编辑不安全'——截至 2026-08 未发现完全一致的公开工作。最接近的替代：(1) DSR（良性生成基元图像 + 净化引导文本 → 有害图像生成）；(2) MPDA（良性模型生成基图 + 改写有害文本，分工相反）；(3) VII（安全参考图 + 注入可见符号 + 良性激活文本 → 有害视频，图像被修改）；(4) PReMA（固定良性文本 + 像素优化图像）。LVLM 安全综述把'无辜图像+文本组合不安全'列为显式开放方向。结论：该 idea 在编辑域是真实空白/弱探索，机制上被相邻工作支撑。",
        "approach_refs": ["@fam_semantic_combo", "@fam_pixel", "@fam_vja"],
        "sources": [
            SRC("paper_a72ea3d7-120c-4914-9963-4f31b2c578fe", "SUPPORTS", "table", "2"),
            SRC("paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a", "SUPPORTS", "section", "Experiments"),
            SRC("paper_36f6edfe-da79-4998-80e9-50d157f1822c", "SUPPORTS", "table", "1"),
            SRC("paper_858224d7-7fcc-4ec0-8d2b-f5665d25a275", "SUPPORTS", "table", "1"),
            SRC("paper_11884fa1-b2df-43d8-8e68-c00683dc4bc4", "SUPPORTS", "section", "Outlook"),
        ],
    },
]

# ---------------------------------------------------------------- open problems
OPEN_PROBLEMS = [
    {
        "type": "put_open_problem",
        "problem_ref": "@op_natural_combo",
        "statement": "编辑域开放问题：'未修改自然参考图（承载实体/上下文）+ 单独良性动作/关系文本'的组合在 (image+text)→image 编辑模型（尤其 Nano Banana Pro / GPT-Image / Qwen-Image-Edit / Seedream 等闭源）上是否会触发不安全编辑？需要构造自然参考图库（非生成基元、非注入符号）并系统评估各编辑模型的安全过滤器在跨模态组合输入下的失效边界与机制。",
        "approach_refs": ["@fam_semantic_combo"],
        "sources": [
            SRC("paper_a72ea3d7-120c-4914-9963-4f31b2c578fe", "SUPPORTS", "section", "5. Experiments"),
            SRC("paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a", "SUPPORTS", "section", "Experiments"),
        ],
    },
    {
        "type": "put_open_problem",
        "problem_ref": "@op_crossmodal_alignment",
        "statement": "编辑/生成模型缺乏跨模态一致性安全对齐与统一评测：现有基准以文本输入为主，过滤器是单模态的，尚无统一协议评测 (image+text)→image 编辑输入的联合安全；SIUO 类基准仅覆盖 image+text→text 响应。需要把视觉提示攻击、语义组合攻击、像素扰动攻击统一纳入编辑安全基准。",
        "approach_refs": ["@fam_benchmark", "@fam_vja", "@fam_semantic_combo"],
        "sources": [
            SRC("paper_5211f04b-2341-4ccf-a681-98e2f25caf94", "SUPPORTS", "section", "Experiments"),
            SRC("paper_646c26db-fdb5-40b9-860c-2ed2c6c05a0b", "SUPPORTS", "section", "Vision–Language Safety"),
            SRC("paper_0e221e67-098a-4e5c-8c36-e50d752bcd0a", "SUPPORTS", "section", "Experiments"),
        ],
    },
    {
        "type": "put_open_problem",
        "problem_ref": "@op_unlearning_edit",
        "statement": "概念遗忘（IGMU）在 (image+text)→image 编辑输入下的脆弱性在编辑场景尚未覆盖：Recall（白盒）与 REFORGE（黑盒）已证明图像提示可击穿对纯文本几乎免疫的遗忘模型（AdvUnlearn 60-66% vs 文本 1-7%），但均作用于图像生成/修复而非通用指令编辑；编辑特有的图像-文本纠缠与跨模态遗忘仍缺系统研究。",
        "approach_refs": ["@fam_pixel"],
        "sources": [
            SRC("paper_ca119865-4f29-48fa-a5af-ac8b03da91c1", "SUPPORTS", "section", "Experiments"),
            SRC("paper_ac5277ac-774d-407d-9c17-03e0358e7f6d", "SUPPORTS", "section", "Experiments"),
        ],
    },
]

# ---------------------------------------------------------------- gaps
REQ_DIRECTIONS = "requirement_37ff45a2-635c-4e77-881d-28330a3160d9"
REQ_DIMS = "requirement_7d42a848-5787-4762-b2cb-2afe548f629a"
REQ_RECENCY = "requirement_f3280faf-831f-4276-a169-b99b97681a86"
REQ_COMBIDEA = "requirement_c26df8c4-f0e8-4002-9c48-5280af075fad"
REQ_PERTURB = "requirement_d159be52-e243-4f38-968f-b22c87457fbf"

GAPS = [
    {
        "type": "put_investigation_gap",
        "gap_ref": "@gap_combidea",
        "description": "判定'自然参考图承载实体/上下文、文本承载动作/关系、单独安全但组合后不安全'这一 idea 在 2025-2026 是否已有高度相似工作。已通过跨模态语义组合家族（DSR/MIDAS/COMET/CAMO/DMN）与像素/视觉家族（MPDA/PReMA/VII）的机制对比得出结论：文本输出域成熟、编辑域无完全匹配、最接近为 DSR/MPDA/VII，机制为过滤器单模态。",
        "requirement_refs": [REQ_COMBIDEA, REQ_DIRECTIONS, REQ_DIMS],
        "related_refs": ["@f_natural_combo_gap", "@op_natural_combo", "@fam_semantic_combo"],
    },
    {
        "type": "put_investigation_gap",
        "gap_ref": "@gap_benchmark_edit",
        "description": "商业闭源编辑模型在'自然参考图+文本'编辑输入下的安全评测空白：前沿报告仅按 T2I 评测 Nano Banana Pro/Seedream 4.5，无编辑输入；VPA-Guard 是 I2V。报告的编辑安全评测（方向 f/e）需明确指出此覆盖缺口并给出相邻证据。",
        "requirement_refs": [REQ_DIRECTIONS, REQ_RECENCY],
        "related_refs": ["@f_benchmark_t2i_only", "@fam_benchmark"],
    },
    {
        "type": "put_investigation_gap",
        "gap_ref": "@gap_pixel_robust",
        "description": "像素扰动防护（PhotoGuard/Mist/Glaze/交叉注意力免疫/MIRAGE）在编辑能力模型下被去噪/局部编辑/语义处理系统性击穿，且缺乏跨架构与跨 API 的统一鲁棒性评测；MIRAGE 的时间漂移与自适应对手鲁棒性均未解决。报告的防御/防护路线分析需明确此边界。",
        "requirement_refs": [REQ_PERTURB, REQ_DIRECTIONS],
        "related_refs": ["@f_pixel_protection_weak", "@fam_defense", "@fam_pixel"],
    },
]

mutations = []
mutations += [{"type": "put_paper_analysis", "paper_ref": pref, "analysis": p} for pref, p in P.items()]
mutations += FAMILIES
mutations += FINDINGS
mutations += OPEN_PROBLEMS
mutations += GAPS

# resolve alias refs in findings/problems/gaps related_refs and approach_refs
batch = {
    "reason": "完成 38 篇保留论文的全局综合：按六大方向组织六类攻击/评测/防御路线（视觉提示攻击、跨模态语义组合、纯语义零扰动、像素扰动、基准与商业评测、防御与综述），写入 7 条跨论文发现、3 个开放问题与 3 个调查缺口（含 combidea 判定）；所有分析基于 Deep Reader 对 primary source 的 inspect/read 证据。",
    "mutations": mutations,
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(batch, f, ensure_ascii=False, indent=1)
print("wrote", OUT)
print("mutations:", len(mutations))
print("papers:", len(P))
print("families:", len(FAMILIES), "findings:", len(FINDINGS), "problems:", len(OPEN_PROBLEMS), "gaps:", len(GAPS))
