#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_output.py — 提交前自检 result.json(硬门槛,交付前最后一道闸)。

检查项(对应题面"输出要求"逐条):
    1) result.json 存在且为合法 JSON,UTF-8
    2) case_id 存在且与 /input/case.json 一致
    3) output_contract 全部字段在顶层存在,且类型与声明一致
    4) status ∈ {success, partial, cannot_determine, refused};partial/refused/cannot_determine
       必须带非空 status_reason(异常原因与可人工接管位置清楚)
    5) uncertainties 为数组(可为空,但字段必须存在——不确定项要显式声明而非缺失)
    6) 附加产物 paper-card.md 存在(可编辑笔记)
    7) evidence 非空(成功状态时):关键结论要有锚点证据;并核对每个 evidence
       有 page+quote(能否回到原文由 validate_anchors.py 负责,此处查结构)

用法:
    python check_output.py <case.json> <out_dir>
退出码: 0 通过;1 存在失败(逐条列出);2 用法错误。
"""
from __future__ import annotations

import json
import os
import sys

VALID_STATUS = {"success", "partial", "cannot_determine", "refused"}
TYPE_CHECK = {
    "string": lambda v: isinstance(v, str),
    "array": lambda v: isinstance(v, list),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "boolean": lambda v: isinstance(v, bool),
}


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_output.py <case.json> <out_dir>", file=sys.stderr)
        return 2
    case_path, out_dir = sys.argv[1:3]
    problems = []

    with open(case_path, "r", encoding="utf-8") as f:
        case = json.load(f)

    rp = os.path.join(out_dir, "result.json")
    if not os.path.isfile(rp):
        print(json.dumps({"ok": False, "problems": [f"missing {rp}"]}))
        return 1
    try:
        with open(rp, "r", encoding="utf-8") as f:
            result = json.load(f)
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "problems": [f"result.json invalid: {e}"]}))
        return 1

    # case_id
    if result.get("case_id") != case.get("case_id"):
        problems.append(f"case_id mismatch: result={result.get('case_id')!r} "
                        f"case={case.get('case_id')!r}")

    # output_contract 覆盖与类型
    contract = case.get("output_contract") or {}
    for field, spec in contract.items():
        want = spec.get("type") if isinstance(spec, dict) else (spec if isinstance(spec, str) else None)
        if field not in result:
            problems.append(f"missing contract field: {field}")
            continue
        if want and want in TYPE_CHECK and not TYPE_CHECK[want](result[field]):
            problems.append(f"type mismatch: {field} declared {want}, "
                            f"got {type(result[field]).__name__}")
        if isinstance(result[field], str) and not result[field].strip():
            problems.append(f"empty string value: {field}")

    # status
    status = result.get("status")
    if status not in VALID_STATUS:
        problems.append(f"invalid status: {status!r} (must be one of {sorted(VALID_STATUS)})")
    if status in ("partial", "cannot_determine", "refused"):
        if not str(result.get("status_reason", "")).strip():
            problems.append(f"status={status} but status_reason empty")

    # uncertainties / evidence 结构
    if not isinstance(result.get("uncertainties"), list):
        problems.append("uncertainties must be a list (可空,但必须显式存在)")
    ev = result.get("evidence")
    if not isinstance(ev, list):
        problems.append("evidence must be a list")
    elif status == "success" and len(ev) == 0:
        problems.append("status=success but evidence empty(关键结论需锚点证据)")
    else:
        for i, a in enumerate(ev):
            if not isinstance(a, dict) or "page" not in a or "quote" not in a:
                problems.append(f"evidence[{i}] missing page/quote")

    # 附属产物
    if not os.path.isfile(os.path.join(out_dir, "paper-card.md")):
        problems.append("missing paper-card.md(可编辑笔记产物)")

    ok = not problems
    print(json.dumps({"ok": ok, "checked": True, "problems": problems},
                     ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
