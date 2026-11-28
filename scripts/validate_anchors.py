#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_anchors.py — 锚点校验器:每条笔记的原文引用必须真的在所指页上。

用途:
    笔记卡(card.json / result.json)里每条 evidence 锚点形如
        {"page": 3, "quote": "accuracy of 95.2% on ImageNet", "section": "4.1", ...}
    本脚本把 quote 归一化后在该页文本中做子串匹配:
        通过  → 锚点可信,"找得回"有机器证据;
        失败  → 列出原因,由阅读者只针对失败项回查原文修正,不重读全文。

归一化规则(两侧同规则处理,避免格式差异误报):
    - 全文小写;折叠所有空白(含换行)为单个空格
    - 合并跨行连字断词:"super-\nvision" → "supervision"
    - 统一 unicode 标点变体(引号/破折号/省略号)
    - 去除软连字符 \u00ad

支持两种锚点位置约定(自动探测):
    A) card.json 顶层 "evidence": [...]  每条含 page/quote
    B) card.json 任意嵌套对象内 "anchor": {"page":..,"quote":..}
       或字段值本身是 {"value":..., "anchor": {...}}

输出:
    {ok, total, passed, failed, failures:[{where, page, quote, reason}], page_stats}

退出码: 0 全部通过;1 存在失败;2 输入/结构错误。
失败不算致命:上层按 failures 修正后重跑,直到 passed=total。

用法:
    python validate_anchors.py <card.json> <paper_pages.json> [--report out.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys

PUNCT_MAP = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00ad": "",
    "\u2026": "...", "\u00a0": " ", "\t": " ",
}


def normalize(s: str) -> str:
    if not s:
        return ""
    for k, v in PUNCT_MAP.items():
        s = s.replace(k, v)
    s = s.lower()
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)      # 跨行连字断词
    s = re.sub(r"(\w)-\s+(\w)", r"\1\2", s)           # 折行导致的 "super- vision"
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def iter_anchors(node, path="$"):
    """遍历 JSON,产出 (path, anchor_dict)。每条锚点只计一次。"""
    if isinstance(node, dict):
        if "quote" in node and ("page" in node or "section" in node):
            yield path, node  # 本身就是锚点,不再深入
            return
        a = node.get("anchor")
        if isinstance(a, dict) and "quote" in a:
            yield f"{path}.anchor", a
        for k, v in node.items():
            if k == "anchor":
                continue  # 已单独产出,避免重复
            yield from iter_anchors(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from iter_anchors(v, f"{path}[{i}]")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("pages")
    ap.add_argument("--report", default=None)
    ap.add_argument("--min-quote-len", type=int, default=6)
    args = ap.parse_args()

    try:
        with open(args.card, "r", encoding="utf-8") as f:
            card = json.load(f)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"card unreadable: {e}"}))
        return 2
    try:
        with open(args.pages, "r", encoding="utf-8") as f:
            paper = json.load(f)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": f"pages file unreadable: {e}"}))
        return 2

    page_texts = {p["page"]: normalize(p.get("text", "")) for p in paper.get("pages", [])}
    max_page = max(page_texts) if page_texts else 0

    total = passed = 0
    failures = []
    per_page = {}
    for path, a in iter_anchors(card):
        quote = str(a.get("quote") or "")
        page = a.get("page")
        if not quote.strip() and not page:  # 占位/无锚点条目(如 not_reported)不参与校验
            continue
        total += 1
        reason = None
        if not isinstance(page, int):
            reason = "page_missing_or_not_int"
        elif page < 1 or page > max_page:
            reason = f"page_out_of_range(1..{max_page})"
        elif len(normalize(quote)) < max(args.min_quote_len - 2, 3):
            reason = "quote_too_short"
        else:
            nq = normalize(quote)
            if nq in page_texts[page]:
                passed += 1
                per_page[page] = per_page.get(page, 0) + 1
            else:
                reason = "quote_not_found_on_page"
        if reason:
            failures.append({"where": path, "page": page, "quote": quote[:120],
                             "reason": reason})

    report = {
        "ok": len(failures) == 0 and total > 0,
        "total": total,
        "passed": passed,
        "failed": len(failures),
        "failures": failures,
        "page_stats": per_page,
        "no_anchors_found": total == 0,
    }
    print(json.dumps({k: v for k, v in report.items() if k != "failures"},
                     ensure_ascii=False))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    return 2 if total == 0 and not isinstance(card, dict) else (1 if failures else 0)


if __name__ == "__main__":
    sys.exit(main())
