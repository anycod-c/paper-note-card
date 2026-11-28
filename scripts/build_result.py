#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_result.py — 组装 result.json 与 paper-card.md(确定性,不调用模型)。

用途:
    读 /input/case.json 的 case_id 与 output_contract,把阅读者填好的
    /app/work/card.json(论文卡片+锚点)组装成平台要求的最终输出:

        /app/output/result.json   — 含 case_id + output_contract 全部字段(顶层)
                                    + status/uncertainties/evidence/notes 等附加字段
        /app/output/paper-card.md — 人类可读的笔记卡(从 card.json 渲染)

    output_contract 的字段名与卡片字段的映射由 /app/work/contract_map.json 提供:
        {"<contract字段>": "<card字段名>"}          # 直接取卡片同名/指定字段
        {"<contract字段>": {"value": <字面值>}}      # 常量
    缺映射或类型不符时报错退出,列出缺什么,由阅读者补 contract_map.json
    或补卡片字段——绝不静默编造值填充。

类型规则(按 output_contract 声明执行,未声明则透传):
    string  → 若卡片值是 list,用 "\n" 连接(每项需为 str);其他类型 str()
    array   → 若卡片值是 str,包装为 [str];list 透传
    number/integer → 数字
    object  → dict
    boolean → bool

用法:
    python build_result.py <case.json> <card.json> <contract_map.json> <out_dir>
"""
from __future__ import annotations

import json
import sys
import os
from datetime import datetime, timezone


def coerce(value, want: str | None):
    if want is None:
        return value
    if value is None:
        raise TypeError("value is None(卡片字段缺失或映射指向不存在的字段)")
    if want == "string":
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return "\n".join(str(x) for x in value)
        if isinstance(value, dict):
            return json.dumps(value, ensure_ascii=False, indent=1)
        return str(value)
    if want in ("array", "list"):
        if isinstance(value, list):
            return value
        return [value]
    if want in ("number", "integer", "float"):
        if isinstance(value, (int, float)):
            return value
        raise TypeError(f"expected {want}, got {type(value).__name__}")
    if want in ("object", "dict"):
        if isinstance(value, dict):
            return value
        raise TypeError(f"expected {want}, got {type(value).__name__}")
    if want in ("boolean", "bool"):
        if isinstance(value, bool):
            return value
        raise TypeError(f"expected {want}, got {type(value).__name__}")
    return value  # 未识别的声明类型 → 透传


def render_card_md(card: dict) -> str:
    """把卡片渲染为 markdown;锚点以 [p页 §节] 形式内联,保持可核验。"""
    lines = ["# 论文笔记卡(结构化)", ""]
    for k, v in card.items():
        if k in ("evidence",):
            continue
        if isinstance(v, dict) and "anchor" in v:
            a = v["anchor"]
            lines.append(f"- **{k}**: {v.get('value', '')}  [p{a.get('page')} §{a.get('section', '?')}]")
        elif isinstance(v, list):
            lines.append(f"## {k}")
            for item in v:
                if isinstance(item, dict) and "anchor" in item:
                    a = item["anchor"]
                    text = item.get("value", item.get("note", ""))
                    lines.append(f"- {text}  [p{a.get('page')} §{a.get('section', '?')}]")
                else:
                    lines.append(f"- {item}")
            lines.append("")
        elif isinstance(v, dict):
            lines.append(f"## {k}")
            for k2, v2 in v.items():
                lines.append(f"- **{k2}**: {v2}")
            lines.append("")
        else:
            lines.append(f"**{k}**: {v}")
            lines.append("")
    ev = card.get("evidence") or []
    if ev:
        lines += ["## 证据清单(evidence)", ""]
        for i, a in enumerate(ev, 1):
            lines.append(f"{i}. [p{a.get('page')} §{a.get('section', '?')}] \"{a.get('quote', '')}\"")
        lines.append("")
    lines += ["", "> 本文件由 build_result.py 从 card.json 确定性渲染;所有引用以锚点回链原文。"]
    return "\n".join(lines)


def main() -> int:
    if len(sys.argv) != 5:
        print("usage: build_result.py <case.json> <card.json> <contract_map.json> <out_dir>",
              file=sys.stderr)
        return 2
    case_path, card_path, map_path, out_dir = sys.argv[1:5]

    with open(case_path, "r", encoding="utf-8") as f:
        case = json.load(f)
    with open(card_path, "r", encoding="utf-8") as f:
        card = json.load(f)
    with open(map_path, "r", encoding="utf-8") as f:
        cmap = json.load(f)

    case_id = case.get("case_id")
    contract = case.get("output_contract") or {}
    if not case_id:
        print(json.dumps({"ok": False, "error": "case.json has no case_id"}))
        return 2

    result = {"case_id": case_id}
    missing, type_errors = [], []
    for field, spec in contract.items():
        want = spec.get("type") if isinstance(spec, dict) else (spec if isinstance(spec, str) else None)
        if field in cmap:
            m = cmap[field]
            if isinstance(m, dict):
                if "value" not in m:
                    type_errors.append(f"{field}: contract_map 值为 dict 但缺少 'value' 键")
                    continue
                raw = m["value"]
            elif isinstance(m, str):
                if m not in card:
                    missing.append(f"{field}(映射指向不存在的卡片字段 {m!r})")
                    continue
                raw = card[m]
            else:
                type_errors.append(f"{field}: contract_map 值类型非法: {type(m).__name__}")
                continue
        elif field in card:
            raw = card[field]
        else:
            missing.append(field)
            continue
        try:
            result[field] = coerce(raw, want)
        except TypeError as e:
            type_errors.append(f"{field}: {e}")

    if missing or type_errors:
        print(json.dumps({"ok": False,
                          "missing_contract_fields": missing,
                          "type_errors": type_errors,
                          "hint": "补 contract_map.json 或卡片字段后重跑;不要编造值"},
                         ensure_ascii=False))
        return 3

    # 附加的诚实性/可核验字段(题面输出要求:status、sources、uncertainty、change records)
    result.setdefault("status", card.get("status", "success"))
    result.setdefault("status_reason", card.get("status_reason", ""))
    result.setdefault("uncertainties", card.get("uncertainties", []))
    result.setdefault("changes", card.get("changes", []))
    result.setdefault("evidence", card.get("evidence", []))
    result.setdefault("paper_card", card)
    result.setdefault("notes_files", ["paper-card.md"])
    result.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
    result.setdefault("method", "paper-note-card v1 (章节对齐 + 字段化卡片 + 锚点回链校验)")

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out_dir, "paper-card.md"), "w", encoding="utf-8") as f:
        f.write(render_card_md(card))
    print(json.dumps({"ok": True, "contract_fields": len(contract),
                      "out": [os.path.join(out_dir, "result.json"),
                              os.path.join(out_dir, "paper-card.md")]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
