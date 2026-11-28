# Paper Note Card — 使用与方法说明

文献总结与结构化笔记 Skill:给一篇论文 PDF,产出"章节对齐、字段齐备、
每条结论带原文锚点"的结构化笔记卡。

## 一、它能解决什么问题

基础 Agent 读论文写笔记的常见失败:骨架套模板(与论文结构对不上)、
要素遗漏(数据/前提条件/局限丢三落四)、出处笼统("见论文第3节"级别,
无法核验)、产物不可复用(一段散文)。本 Skill 用三件事改善:

1. **确定性章节切分**(`split_sections.py`):骨架来自论文自身标题,
   不是模型即兴发挥;
2. **统一字段卡**(`references/field-dictionary.md`):研究问题/数据/方法/
   前提条件/发现/结论/局限逐字段落位,多篇论文可并排比较;
3. **锚点机器校验**(`validate_anchors.py`):每条关键笔记的原文引用
   必须真的出现在所指页上——"找得回"有脚本证据,章节切分与抽取过程
   可独立复核。

## 二、完整调用步骤

### 环境要求

- Python 3.8+(脚本只用标准库;PDF 抽取按 PyMuPDF → pdftotext →
  pypdf/PyPDF2 → pdfminer 顺序自动回退,全失败才报错);
- 无网络要求;无第三方必装依赖。

### 步骤(与 SKILL.md 一致,此处给完整命令形态)

```bash
# 0. 输入:/input/case.json(case_id + output_contract)、task.md、论文 PDF
# 1. 页级文本抽取
python scripts/extract_pdf.py paper.pdf work/paper_pages.json
# 2. 章节地图
python scripts/split_sections.py work/paper_pages.json work/sections.json
# 3. (模型)按章节填卡:复制 templates/card-template.json → work/card.json 逐字段填写
# 4. 锚点校验(失败项回查原文修正,重跑直到退出码 0)
python scripts/validate_anchors.py work/card.json work/paper_pages.json --report work/anchor-report.json
# 5. 写 work/contract_map.json(output_contract 字段 → 卡片字段映射),组装输出
python scripts/build_result.py /input/case.json work/card.json work/contract_map.json output/
# 6. 终检
python scripts/check_output.py /input/case.json output/
```

## 三、输入输出解释

**输入**

| 文件 | 说明 |
|---|---|
| `/input/case.json` | `case_id` 与 `output_contract`(字段→类型)。result.json 必须含全部字段。 |
| `task.md` | 任务说明:笔记语言、侧重、特殊要求。 |
| 论文 PDF | 原始文件,无预抽取层。路径取 case.json/task.md 指明处;未指明取 /input 唯一 PDF。 |

**输出**

| 文件 | 说明 |
|---|---|
| `output/result.json` | 顶层含 `case_id` + output_contract 全字段 + `status`/`status_reason`/`uncertainties`/`evidence`/`paper_card`。 |
| `output/paper-card.md` | 从 card.json 确定性渲染的可读笔记,每条关键信息内联 [p页 §节] 锚点。 |
| `work/` 中间产物 | paper_pages.json(页级文本)、sections.json(章节地图)、card.json(笔记卡)、anchor-report.json(校验报告)。 |

**status 语义**

| 值 | 含义 |
|---|---|
| `success` | 全流程完成,evidence 非空 |
| `partial` | 部分完成(如扫描件无 OCR、超长文浏览级覆盖);status_reason 说明完成/未完成边界 |
| `cannot_determine` | 材料不足以判断(如关键页抽取失败) |
| `refused` | 无法读取(加密/损坏);原因写明 |

## 四、关键方法

1. **章节切分**(split_sections.py):行首编号标题正则(1./1.1/II./一、/第N章)
   + 无编号常见标题词表;同名重复标题去重;参考文献后不再切分;
   超长节打 flag_long。识别不到标题时输出单节并要求降级声明,不硬造章节。
2. **锚点校验**(validate_anchors.py):quote 归一化(小写、空白折叠、跨行连字合并、
   unicode 标点统一)后在所指页文本做子串匹配;失败列出精确原因与位置。
   校验器只保证"引用确实在页上",语义正确性靠字段字典摘录规则
   (逐字摘录、不拼接)与 uncertainties 披露机制。
3. **契约组装**(build_result.py):output_contract 字段缺失/类型不符时报错退出
   并列出缺什么,绝不静默编造值;string/array 等按声明做有界转换。
4. **预算纪律**:脚本做机械工作(抽取/切分/校验/组装)省下模型预算,
   模型只做阅读与写作;分节喂给模型,随时落盘,中断也有诚实部分结果。

## 五、适用场景与限制

**适用**:文本层 PDF 学术论文(中英文皆可);1–100 页;
总结/笔记/结构化问答类任务。

**限制**(诚实边界):

- 扫描件依赖平台 OCR 工具;无 OCR 时降级 partial;
- 图内数值、公式语义不可靠抽取——引用图注锚点,数据缺失记 uncertainties;
- 校验保证引用存在,不保证解释正确;可疑处必须进 uncertainties;
- output_contract 出现本 Skill 未预设的字段名时,靠 contract_map.json 显式映射,
  无法映射的字段会报错(而不是编造)。

## 六、失败处理与自查

| 症状 | 处理 |
|---|---|
| extract_pdf 退出码 4 | 疑似扫描件 → OCR 或 partial(见 references/edge-cases.md §1) |
| extract_pdf 退出码 3 | 所有引擎失败 → 确认是合法 PDF;加密走 §2 |
| split_sections headings_found=0 | 模型划分逻辑节 + uncertainty 声明(§7) |
| validate_anchors 有 failures | 只回查失败项:改页码或逐字重摘;禁止删锚点 |
| build_result 报 missing_contract_fields | 补 contract_map.json 映射,不编造值 |
| check_output 退出码 1 | 按 problems 列表逐条修复 |

自查清单(交付前):status 如实?partial+ 有 reason?uncertainties 覆盖所有
未报告/不确定/冲突?锚点校验退出码 0?result.json 含 case_id + contract 全字段?

## 七、版本与维护

- 版本:paper-note-card v1(2026-11)
- 组成:SKILL.md、scripts/×5、references/×3、templates/×1、examples/×4、docs/×1
- **来源与安装方式**:全部脚本与文档随本提交一并交付、自研原创;无独立安装步骤——
  将整个 Skill 目录置于运行环境(评测环境为 `/skills/weekly-skill`)即用;
  仅需 Python 3.8+ 标准库,PDF 抽取引擎四选一自动回退(PyMuPDF/pdftotext/pypdf/pdfminer),
  无第三方必装依赖,无网络要求
- 使用条件:文本层 PDF 学术论文;扫描件/加密/超长文等异常按 edge-cases.md 处置
- 示例基于公开论文自备 fixture,**非平台正式案例结果**
