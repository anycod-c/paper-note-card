# 锚点规范(Anchor Spec)

锚点 = 笔记与原文之间的可核验连接。"找得回"的机器保证:
`validate_anchors.py` 会检查每条 quote 是否真的出现在所指页。

## 锚点结构

```json
{"page": 3, "section": "3.2", "quote": "achieves 94.5% top-1 accuracy"}
```

| 字段 | 必填 | 含义 | 校验 |
|---|---|---|---|
| `page` | ✓ | PDF 物理页码,1 起(含摘要/参考文献计入的页) | 必须是整数且在 1..总页数 |
| `section` | 建议 | 章节编号,如 "3.2";无编号章节用标题词,如 "References" | 软校验:应存在于章节地图 |
| `quote` | ✓ | **从所指页逐字摘录的原文片段**,建议 ≤120 字符 | 归一化后必须是该页文本的子串 |

## quote 摘录规则

1. **逐字复制**,不改写、不翻译、不拼接两处文本(拼接会导致校验失败)。
2. **选信息密度最高的片段**:含数字、指标、条件的关键句优先。
3. **长度建议 6–120 字符**(校验器拒绝归一化后不足 4 字符的 quote);
   太短区分度不足,太长易受换行/连字影响。
4. 校验器会自动处理:大小写、空白/换行折叠、跨行连字断词
   (`super-\nvision`→`supervision`)、unicode 标点变体(弯引号/长破折号/全角空格)。
   但**不要**主动测试这些容忍度——老老实实逐字摘录。
5. `page` 缺失或非整数也会校验失败(`page_missing_or_not_int`)。

## locator(可选,人类可读定位)

面向人的补充定位,不参与机器校验:

```
"locator": "p3 §3.2 第2段 / Figure 3"
```

支持:`p<页>`、`§<节>`、`第N段`、`Fig.N`、`Table N`、`Eq.(N)`、`算法N`。

## 图表锚点

图表内容的引用锚点指向**图表所在页**,quote 摘录图表标题或图注文字
(图注是文本,可被抽取与校验);图表数据本身的读取受抽取限制时,
在 `uncertainties` 记 `extraction_limit`,不要凭图臆造数值。

## 校验流程

```bash
python scripts/validate_anchors.py work/card.json work/paper_pages.json --report work/anchor-report.json
```

- 退出码 0 = 全部通过;1 = 有失败(看 `failures` 列表,只回查失败项对应原文位置);
  失败原因四种:`quote_not_found_on_page`(常见:改写了原文/拼接触/页码错)、
  `page_out_of_range`、`quote_too_short`、`page_missing_or_not_int`。
- **修正方式**:回到所指页重新逐字摘录,或修正页码;绝不删掉锚点蒙混通过。
