# 开放问题

以下是文献层面真正未决的问题，区别于某次 Run 未完成的 InvestigationGap。每个问题都已有足够 accepted 证据约束其答案空间。

## 生成器能否自身充当过程级校验器

TANGO 用独立校验器；SEVA 用单一智能体但用于事实归因而非推理；GenRM 允许共训但评估的是 best-of-N 而非闭环 RL。真自校验（同模型、闭环 RL、过程级）是否可行，PAG 与 CoVerRL 给出正面证据，但始终需要外部真实奖励训练。详见 [真自校验](./true-self-verification.md) 与 [生成器-验证器协同进化](./generator-verifier-coevolution.md)。

## 协同进化是否会在一轮后停滞

STV 阐述了协同进化愿景（更好校验器使更好生成器使更好校验器）但只演示一个 ViL 迭代；CoVerRL 的双向自举同样只展示有限轮次；V1-PairRL 的协同进化训练优于非协同进化但长期轨迹未测。闭环协同进化是真停滞还是工程上可续，未解。

## 自校验相对外部验证的根本天花板

Soft-SVeRL 的 77.0 vs 84-85 与 37 模型研究的强模型零增益共同暗示存在天花板，但都来自特定设定。PAG、RISE、V1 显示真自校验在闭环 RL 中可训练且有大幅准确率增益。天花板是根本的（信息论意义）还是可突破的（锚定/偏置可修复），未解。详见 [自校验特征性失败模式](./self-verification-failure-modes.md)。

## 自校验能否从零自举

PSRLM 的自奖励只在 PRM/MCTS/GPT-o1 初始化后成立；PAG 训练时需外部真实校验器；ReVeal 依赖执行 oracle；V1-PairRL 需要来自 ground truth 的二元正确性奖励。没有任何方法在完全无外部种子下实现自校验。完全无外部冷启动的自举是否可能，未解。

## 如何防止自生奖励的奖励黑客与长度偏置

Self-Rewarding 的长度偏置、Meta-Rewarding 的分数饱和、always-yes 崩溃、Safe Bet 崩溃、共识陷阱是不同来源的失败。过程分解、结构化奖励、去锚定、稀疏阈值分别缓解其一，但统一防护未解。详见 [真自校验](./true-self-verification.md) 各机制小节。

## 自校验可靠性是否随能力 scale

负面结果来自单一模型家族（GPT-4）的提示式自我批评，而自奖励显示改善但带长度偏置。可靠性随能力 scale 还是复合校验错误在 scale 上持续，未解。详见 [自校验特征性失败模式](./self-verification-failure-modes.md) 中提示式自校验在硬域不可靠一节。
