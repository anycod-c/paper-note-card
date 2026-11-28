---
name: paper-note-card
description: 文献总结与结构化笔记:把一篇真实论文变成"章节对齐、字段齐备、每条结论带原文锚点"的结构化笔记卡。当用户给出论文 PDF(或任务要求读论文做总结/笔记/问答)并需要可核验、可复用的结构化笔记时使用。核心保证:骨架跟随论文自身章节,研究问题/数据/方法/发现/局限字段化,每条关键结论可用锚点(页码+原文引用)回到原文并经脚本机器校验。
---

# Paper Note Card — 论文笔记卡(章节对齐 + 字段化 + 锚点回链)

把一篇论文变成"对得上、留得住、找得回、用得上"的结构化笔记:

- **对得上**:章节骨架由 `split_sections.py` 从论文自身标题确定性切分,不套通用摘要模板。
- **留得住**:统一字段卡覆盖研究问题/数据/方法/前提条件/发现/结论/局限。
- **找得回**:每条关键笔记带 `{page, section, quote}` 锚点,`validate_anchors.py`
  机器校验 quote 确实在所指页上。
- **用得上**:输出 JSON(可继续加工)+ Markdown(可读),字段字典统一,多篇可并排比较。

## 运行前提

- 输入:一个论文 PDF(路径由 case.json / task.md 指明;未指明时取 /input 下唯一 PDF)。
- Python 3(无需第三方依赖;PDF 抽取在 PyMuPDF/pdftotext/pypdf/pdfminer 之间自动回退)。
- 全程**不需要网络**;工作目录 `/app/work`,输出目录 `/app/output`。
- **脚本位置**:本 Skill 被安装在 `/skills/weekly-skill`(即本 SKILL.md 所在目录);
  下文 `<skill>` 一律替换为该目录。所有命令都在该前提下执行,找不到脚本时先
  `ls /skills/weekly-skill/scripts` 确认,不要臆造路径。

## 工作流程(按序执行,每步产物落盘)

### 第 0 步:读任务边界

1. 读 `/input/case.json`:记下 `case_id` 与 `output_contract` 的全部字段名和类型。
2. 读 task.md:任务对笔记的具体要求(语言、侧重、问答项)。
3. 两者冲突时:output_contract 字段必保,冲突写进 `status_reason`
   (见 `references/edge-cases.md` 第 9 条)。

### 第 1 步:抽取页级文本(脚本,1 次命令)

```bash
python <skill>/scripts/extract_pdf.py <论文.pdf> /app/work/paper_pages.json
```

- 退出码 4 = 疑似扫描件:按 `references/edge-cases.md` 第 1 条处置(OCR 或 partial)。
- 平台若在 `environment/resources.yaml` 声明了 pdf-text-tool,优先按其说明抽取,
  并把结果组装成同构 JSON(`{"pages":[{"page":N,"text":"..."}]}`)再继续;
  本脚本仅作为默认路径。

### 第 2 步:章节地图(脚本,1 次命令)

```bash
python <skill>/scripts/split_sections.py /app/work/paper_pages.json /app/work/sections.json
```

- 输出章节列表(section_id/title/page_start/page_end/flag_long)。
- `headings_found=0` → 按 `references/edge-cases.md` 第 7 条降级,不得硬造章节。

### 第 3 步:按章节填卡(模型工作,预算的主要消耗点)

以 `/app/work/sections.json` 的章节顺序阅读正文,填 `/app/work/card.json`
(模板:`templates/card-template.json`;字段含义:`references/field-dictionary.md`;
锚点规则:`references/anchor-spec.md`)。

预算纪律(64 次模型请求 / 900 秒 / 单响应 16384 tokens):

- **每次请求只喂 1–3 节正文**,不要一次塞全文;flag_long 的节只取关键段。
- 阅读顺序:摘要 → 结论 → 方法核心 → 实验结果 → 其余;先搭骨架后补细节。
- 每读完 1–3 节就**立即把该部分的卡片字段写入 card.json 并落盘**;
  即使中途被截断,card.json 也始终是诚实的部分成果。
- quote 从该节文本**逐字摘录**;图注/表格标题可直接摘录,图内数值不臆测。

### 第 4 步:锚点校验(脚本,1 次命令)

```bash
python <skill>/scripts/validate_anchors.py /app/work/card.json /app/work/paper_pages.json --report /app/work/anchor-report.json
```

- 退出码 0 → 进入第 5 步。
- 有失败 → 只针对 `failures` 列表回查对应页修正页码或逐字重摘,**重跑本步**直到通过;
  禁止删锚点或改 quote 迁就。
- `no_anchors_found=true` → 卡片没写锚点,回第 3 步补。

### 第 5 步:组装输出(脚本,1 次命令)

先写 `/app/work/contract_map.json`:把 output_contract 每个字段映射到卡片字段或常量
(映射目标必须是卡片里**真实存在**的字段,常量用 {"value": ...}):

```json
{"summary": "summary", "evidence": "evidence", "notes_language": {"value": "zh"}}
```

```bash
python <skill>/scripts/build_result.py /input/case.json /app/work/card.json /app/work/contract_map.json /app/output
```

- 脚本输出 `missing_contract_fields` → 补映射或补卡片字段后重跑;**不要**编造值填充。
- 产物:`/app/output/result.json`(含 case_id + contract 全字段 + status/uncertainties/
  evidence)与 `/app/output/paper-card.md`(可读笔记)。

### 第 6 步:终检(脚本,1 次命令)

```bash
python <skill>/scripts/check_output.py /input/case.json /app/output
```

- 退出码 0 → 完成;非 0 → 按输出的问题列表修复后重跑。
- 最后自查一遍:status 是否如实?partial/cannot_determine/refused 是否有 status_reason?
  uncertainties 是否包含所有"未报告/不确定/冲突"项?

## 异常处置速查

| 情形 | 处置 | 详见 |
|---|---|---|
| PDF 无文本层(扫描件) | OCR 或降级 partial,如实说明 | edge-cases.md §1 |
| 加密 PDF | 空密码尝试后 refused | edge-cases.md §2 |
| 双栏错序 | 换 -layout 重抽,校验章节顺序 | edge-cases.md §3 |
| 公式/表格抽取碎裂 | 引用图注锚点,数据缺失记 extraction_limit | edge-cases.md §4 |
| 超长文 | 按 flag_long 分片,覆盖不全如实声明 | edge-cases.md §5 |
| 非中文论文 | quote 保原文;笔记语言跟随 task.md(未指明用中文,术语留原文) | edge-cases.md §6 |
| 章节识别失败 | 模型划分逻辑节 + uncertainty 声明 | edge-cases.md §7 |
| case 标签与内容不符 | 以实际文件为准,记 conflict | edge-cases.md §8 |

## 输出契约(每个案例)

`result.json` 顶层必须含:`case_id`、output_contract 全部字段、
`status`(success/partial/cannot_determine/refused)、`status_reason`、
`uncertainties`、`evidence`(锚点数组)、`changes`(变更记录:对笔记的重大修订,
如"修正了 p8 锚点页码",无则空数组)、`paper_card`(完整笔记卡)。
`paper-card.md` 为可读版本。所有"未报告/不确定/冲突"写进 uncertainties,
**无法判断不写成事实**。

## 最小示例

见 `examples/`(example-case.json → example-card.md / example-result.json,
标注为示例,基于自备论文,非平台正式案例结果)。

## 已知限制

- 图内曲线数值、公式语义无法可靠抽取——只能引用图注/正文陈述,图内数据不臆测。
- 跨栏复杂的排版在无 pdftotext/PyMuPDF 的环境下依赖纯 Python 引擎,阅读序可能欠佳,
  此时锚点校验会兜底暴露错位(quote 找不到)。
- 校验只保证"quote 确实在所指页",不保证语义解释正确——语义正确性由字段字典的
  摘录规则约束,并由 uncertainties 机制披露可疑处。
