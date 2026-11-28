# 边界情况处置(Edge Cases)

识别与处置原则:**先识别,再降级,如实标注**。任何降级都写进 result.json 的
`status` + `status_reason` + `uncertainties`,不静默吞掉。

## 1. 扫描件(无文本层)

**识别**:`extract_pdf.py` 输出 `likely_scanned=true`(平均每页字符数 < 120)或退出码 4。

**处置**:
1. 平台若声明 `ocr-tool`(见 `environment/resources.yaml`),按其说明对 PDF 做 OCR,
   把 OCR 文本按页组装成与 `paper_pages.json` 同构的 JSON 后,流程照常。
2. 无 OCR 可用时:`status=partial`,`status_reason` 写明"PDF 无文本层且无 OCR 工具,
   仅完成 <实际完成的部分>(如基于标题/元数据)";笔记字段能填多少填多少,
   不得凭 PDF 外的知识补造正文内容。

## 2. 加密 / 权限受限 PDF

**识别**:抽取器报错 encrypted / permission denied。

**处置**:先试空密码解密(extract_pdf.py 已内置 pypdf 空密码尝试);
仍失败 → `status=refused`,`status_reason` 写明"文档加密无法读取,需要口令或授权副本"。
**不要**用密码字典尝试。

## 3. 双栏 / 多栏错序

**识别**:正文出现跨栏拼接不通的句子;章节地图中标题与正文页码跳变异常。

**处置**:
- `pdftotext` 路径默认按阅读序输出,一般已正确;
- 若出现错序(常见于自定义抽取引擎),换用 `-layout` 或 PyMuPDF 的 blocks 排序重抽;
- 校验手段:抽后检查章节标题在页面上的出现顺序是否单调不减。

## 4. 图表 / 公式抽取缺失

**识别**:文本中出现大量孤立数字、公式碎片、表格散串。

**处置**:图表数据不做视觉臆测;引用图表时锚点指向图注文字所在页;
`uncertainties` 记 `extraction_limit`(如"Table 2 数值未能可靠抽取,仅有图注")。

## 5. 超长文(> 40 页)

**处置**:预算内优先级——章节地图 > 摘要/结论 > 核心章节 > 其余。
- 按 `split_sections.py` 的 `flag_long` 标记,长节只读节内首尾+关键段;
- `uncertainties` 记 `extraction_limit`:哪些节只做了浏览级笔记;
- **绝不**为省预算而让锚点失效——覆盖不全要如实说。

## 6. 非中文论文

**处置**:
- `quote` 一律保留原文语言(校验按原文匹配);
- 笔记正文语言跟随 `task.md` 的要求;task.md 未指明时用中文(本题工作语言),
  术语保留原文并括注全称;
- 翻译类字段(`paper_title_zh`)才做翻译,其余字段以原文为准、中文转述。

## 7. 章节识别失败(标题不规范)

**识别**:`split_sections.py` 输出 `headings_found=0` 或章节数明显异常(<3)。

**处置**:降级为"人工(模型)通读分段":模型按论证顺序自行划分逻辑节,
`section` 字段用自定编号 `L1/L2/...`,并在 `uncertainties` 记
`extraction_limit`:"章节地图由模型划分,未经原文标题确认"。

## 8. case.json / task.md 与实际材料不一致

**识别**:case.json 声称的领域/语言标签与 PDF 实际内容不符。

**处置**:**以实际输入文件与原论文为事实依据**,不依据错误标签补造数据;
在 `uncertainties` 记 `conflict` 说明标签与内容不符。

## 9. task.md 要求与 output_contract 冲突

**处置**:output_contract 是硬契约(评分字段),task.md 是任务说明;
两者冲突时按 output_contract 交付必填字段,同时用 `status_reason` 说明冲突,
在能力范围内兼顾 task.md 的要求(如 notes 文件)。
