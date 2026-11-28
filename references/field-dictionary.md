# 字段字典(Field Dictionary)

论文笔记卡的统一字段。同一领域的多篇论文可用同一套字段并排比较。
**每条信息都必须带锚点**(见 `anchor-spec.md`),没有原文依据的字段写 `"not_reported"`,
不要猜测填充。

## 顶层字段

| 字段 | 类型 | 含义 | 空值约定 |
|---|---|---|---|
| `paper_title` | string | 论文标题 | 取原文标题,不翻译 |
| `paper_title_zh` | string | 标题中文翻译 | 原文非中文时给翻译;原文即中文写原文 |
| `authors` | array[string] | 作者列表 | 按原文顺序 |
| `venue_year` | string | 发表载体与年份,如 "NeurIPS 2017" | 原文未写 → `"not_reported"` |
| `summary` | string | 笔记总览:300–600 字,概括研究问题、方法、核心发现与适用条件;数值以正文字段为准 | 必填(非 success 时可写现状说明) |
| `status` | string | 运行状态:success / partial / cannot_determine / refused | 必填 |
| `status_reason` | string | 非 success 时必填:异常原因与可人工接管的位置 | success 时可空字符串 |

## 核心内容字段(每项都是 {value, anchor} 结构)

| 字段 | 含义 | 抽取要点 |
|---|---|---|
| `research_questions` | 研究问题/目标 | 论文要回答什么;多项用数组,每项独立锚点 |
| `data` | 数据/材料 | 数据集名称、规模、来源、划分;实验材料 |
| `methods` | 方法与关键条件 | 方法名、核心步骤、模型/公式要点、**前提条件与超参**(让结论成立的条件必须记录) |
| `findings` | 主要发现 | 定量结果优先(数字+指标名+对比对象);定性结论次之 |
| `conclusions` | 作者结论 | 结论与其适用范围分开记 |
| `limitations` | 局限 | **作者自述**的局限;阅读者额外识别的放 `uncertainties` 并标注来源为阅读者 |
| `preconditions` | 结论成立的前提 | 如"仅在 X 条件下成立";原文没有明说时不编造,列入 uncertainties |

## 记录规则

1. **数字必须逐字**:论文写 95.2% 就写 95.2%,不换算、不四舍五入。
2. **否定事实也是事实**:"论文未报告消融实验"是有效信息,写进 `uncertainties`,类别 `not_reported`。
3. **作者观点 vs 阅读者判断分开**:`limitations` 只收作者自述;阅读者发现的矛盾/疑点放
   `uncertainties`,类别 `conflict` 或 `uncertain`,并写明依据锚点。
4. **术语保持原文**:缩写首次出现记全称,如 "BERT (Bidirectional Encoder Representations
   from Transformers)"。
5. **每条 value ≤ 200 字**;更长的论述拆成多条,各自独立锚点。

## uncertainties 条目结构

```json
{"category": "not_reported|uncertain|conflict|extraction_limit",
 "note": "具体说明",
 "anchor": {"page": 0, "section": "", "quote": ""}}
```

- `not_reported`:论文没写的关键信息(如数据划分、随机种子);无原文位置时
  anchor 留 `{"page": 0, "section": "", "quote": ""}` 占位,校验器会跳过
- `uncertain`:原文表述含糊,阅读者不能确定
- `conflict`:论文内部前后矛盾,或与常识明显冲突(如实记录,不裁决)
- `extraction_limit`:PDF 抽取受限导致的信息缺失(如公式/表格抽取失败)

## changes(变更记录)

对笔记的重大修订按时间追加,如:

```json
{"what": "修正 finding '41.0' 的锚点页码 7→8", "why": "锚点校验失败后回查原文确认"}
```

无修订时留空数组。这使笔记的修订过程可追溯、可复核。
