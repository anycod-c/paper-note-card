>(示例)以下为最小调用示例输出,基于自备公开论文 fixture(arXiv:1706.03762),非平台正式案例结果。
# 论文笔记卡(结构化)

**paper_title**: Attention Is All You Need

**paper_title_zh**: 注意力就是你所需要的一切

## authors
- Ashish Vaswani
- Noam Shazeer
- Niki Parmar
- Jakob Uszkoreit
- Llion Jones
- Aidan N. Gomez
- Łukasz Kaiser
- Illia Polosukhin

**venue_year**: arXiv:1706.03762v7 [cs.CL],2023-08-02 版

**summary**: 本文提出 Transformer:完全基于注意力机制的序列转导架构,以多头自注意力取代循环/卷积层。在 WMT 2014 英语-德语(450万句对)上取得 28.4 BLEU,超过此前最佳(含集成)2.0 以上;英语-法语上 big 模型 §6.1 正文报告 41.0(摘要与 Table 2 为 41.8,内部不一致,见 uncertainties),训练成本不足此前 SOTA 的 1/4。关键条件:Adam(β1=0.9, β2=0.98)warmup 调度、8×P100 训练 3.5 天、EN-FR 用 dropout 0.1。泛化到英语成分句法分析仍有效。作者未设独立局限章节。

**status**: success

**status_reason**: 

## research_questions
- 能否仅用注意力机制(完全去除循环与卷积)构建序列转导模型,并在翻译质量与训练效率上优于 RNN/CNN 基线  [p1 §Abstract]

## data
- WMT 2014 英语-德语:约 450 万句对;BPE 共享词表约 37000 tokens  [p7 §5.1]
- WMT 2014 英语-法语:3600 万句;32000 word-piece 词表  [p7 §5.1]

## methods
- 架构:仅注意力的 encoder-decoder(Transformer),以多头自注意力替换 encoder-decoder 中常见的循环层  [p10 §Conclusion]
- 优化器:Adam,β1=0.9、β2=0.98、ε=1e-9;学习率先 warmup 线性升温,之后按步数平方根倒数衰减  [p7 §5.3]
- 训练批次按近似序列长度组织;每个 batch 约含 25000 源 tokens 与 25000 目标 tokens  [p7 §5.1]
- 硬件与时长:8 块 P100 GPU 训练 3.5 天(EN-DE big 模型)  [p8 §6.1]

## preconditions
- EN-FR big 模型使用 dropout 0.1(而非 EN-DE big 的 0.3),结果依赖该设置差异  [p8 §6.1]
- 28.4/41.x BLEU 结论对应 big 配置(见 Table 3 底行);base 模型结果更低  [p8 §6.1]

## findings
- EN-DE:28.4 BLEU,超过此前最佳结果(含集成模型)2.0 BLEU 以上,确立新 SOTA  [p8 §6.1]
- EN-FR:§6.1 正文报告 big 模型 BLEU 41.0,训练成本不足此前 SOTA 的 1/4  [p8 §6.1]
- 摘要报告 EN-FR 单模型新 SOTA BLEU 41.8(与 §6.1 正文 41.0 不一致,见 uncertainties)  [p1 §Abstract]
- 泛化:英语成分句法分析(大量与受限训练数据)均成功,证明迁移能力  [p1 §Abstract]

## conclusions
- Transformer 是第一个完全基于注意力的序列转导模型;两个 WMT 2014 翻译任务均取得新 SOTA  [p10 §Conclusion]
- 对翻译任务,Transformer 比基于循环/卷积层的架构可显著更快训练  [p10 §Conclusion]

## limitations

## uncertainties
- EN-FR BLEU 数值内部不一致:摘要(p1)与 Table 2 为 41.8,§6.1 正文(p8)写 41.0;引用时须注明取值位置,本卡数值均标明出处  [p8 §6.1]
- 作者未设独立的局限性(Limitations)章节;结论仅提及未来计划(扩展到其他模态)  [p10 §Conclusion]
- 随机种子与重复实验次数未在抽取文本中报告;结果显著性检验未提及  [p0 §]
- Table 1/Table 2 的部分数值列在纯文本抽取中错位,本卡仅引用正文陈述与可定位数值;图表内数值未逐一核验  [p8 §6.1]

## 证据清单(evidence)

1. [p1 §Abstract] "based solely on attention mechanisms, dispensing with recurrence and convolutions"
2. [p8 §6.1] "establishing a new state-of-the-art BLEU score of 28.4"
3. [p8 §6.1] "achieves a BLEU score of 41.0"
4. [p7 §5.1] "consisting of about 4.5 million sentence pairs"
5. [p7 §5.3] "We used the Adam optimizer [20] with"
6. [p10 §Conclusion] "On both WMT 2014 English-to-German and WMT 2014"


> 本文件由 build_result.py 从 card.json 确定性渲染;所有引用以锚点回链原文。