# paper-note-card — 论文笔记卡(章节对齐 + 字段化 + 锚点回链)

文献总结与结构化笔记 Skill:给一篇论文 PDF,产出**章节对齐、字段齐备、每条结论带原文锚点**的结构化笔记卡。

> 本仓库是 Playground「阅读10|文献总结与结构化笔记」(product-arena-06)赛题的参赛作品。
> 提交物即本仓库根目录的 Skill 本体(`SKILL.md` + `scripts/` + `references/` + `templates/` + `examples/` + `docs/`)。

## 它解决什么问题

基础 Agent 读论文写笔记的四个典型失败:**骨架套模板**(与论文结构对不上)、**要素遗漏**、
**出处笼统**(无法核验)、**产物不可复用**。本 Skill 用三个机制针对性改善:

| 机制 | 实现 | 对应评分关注点 |
|---|---|---|
| 确定性章节切分 | `scripts/split_sections.py` 从论文自身标题切出章节地图(序列合理性校验、目录簇剔除、页底脚注守卫、图表题注拒绝),骨架不靠模型即兴发挥 | 对得上 |
| 统一字段卡 | `references/field-dictionary.md`:研究问题/数据/方法/前提条件/发现/结论/局限逐字段落位,多篇论文可并排比较 | 留得住 |
| 锚点机器校验 | `scripts/validate_anchors.py`:每条关键笔记的原文引用归一化后必须在所指页文本中出现,"找得回"有脚本证据;失败精确到条目 | 找得回 |

产出同时给 JSON(`result.json`,可继续加工)与 Markdown(`paper-card.md`,可读),
配合 `changes` 变更记录与 `uncertainties` 不确定性披露,可复核、可复用(**用得上**)。

## 快速使用

```bash
# 1. 页级文本抽取(四引擎自动回退:PyMuPDF→pdftotext→pypdf→pdfminer;纯标准库)
python scripts/extract_pdf.py paper.pdf work/paper_pages.json
# 2. 章节地图
python scripts/split_sections.py work/paper_pages.json work/sections.json
# 3. (阅读者)按章节填卡:复制 templates/card-template.json → work/card.json
# 4. 锚点校验,失败项回查原文修正,重跑直到退出码 0
python scripts/validate_anchors.py work/card.json work/paper_pages.json --report work/anchor-report.json
# 5. 写 work/contract_map.json(output_contract 字段 → 卡片字段映射),组装输出
python scripts/build_result.py case.json work/card.json work/contract_map.json output/
# 6. 终检
python scripts/check_output.py case.json output/
```

完整调用步骤、输入输出解释、失败处理与自查清单见 [docs/USAGE.md](docs/USAGE.md);
最小调用示例见 [examples/](examples/)(标注为示例,基于自备公开论文 arXiv:1706.03762,
**非平台正式案例结果**)。

## 设计要点

- **机械工作交给脚本,模型只做阅读写作**:抽取/切分/校验/组装零模型调用,适配
  64 次模型请求 / 900 秒的执行预算;分节喂给模型,随时落盘,中断也有诚实部分成果。
- **诚实降级**:扫描件→OCR 或 partial;加密→refused;超长文→浏览级覆盖如实声明;
  全部处置路径见 [references/edge-cases.md](references/edge-cases.md)。
- **拒绝编造**:output_contract 字段缺失或映射失效时组装器报错退出并列出缺什么,
  绝不静默填充;数值逐字摘录,内部矛盾(如 Transformer 论文摘要 41.8 vs §6.1 正文 41.0)
  记入 uncertainties 而非擅自裁决。

## 验证

- 3 篇真实论文(Transformer / BERT / GPT-3,75 页超长文)章节地图与原文结构对齐
- 锚点校验 24/24、13/13、8/8 通过;负例(伪造引用/错页码)精确抓错
- 3 案例 × 3 次重复结果一致;示例锚点 33/33 对真实论文页文本校验通过
- 提交流程经格式预检(preflight)、dry-run bundle 检查与独立复核逐字节复现

## 环境

Python 3.8+,仅标准库;无网络要求。PDF 抽取在无任何 PDF 库时依赖系统 poppler
(`pdftotext`),全部缺失时报错退出并提示,不臆造内容。

## License

MIT
