#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_pdf.py — 页级 PDF 文本抽取(多级回退,无网络依赖)。

用途:
    把一篇论文 PDF 抽取为页级文本 JSON,供章节切分与笔记生成使用。
    每页输出 {"page": 页码(1 起), "text": "该页文本", "chars": 字符数}。
    另汇总 {"meta": {...}} 给出抽取引擎、总页数与质量信号(扫描件检测)。

用法:
    python extract_pdf.py <input.pdf> <out.json> [--engine auto|fitz|pdftotext|pypdf|pdfminer]

回退顺序(auto 时逐个尝试,取第一个产出非空结果的引擎):
    1) PyMuPDF (fitz)        — 保序好,速度快,优先
    2) pdftotext (poppler)   — 若系统装有 poppler-utils
    3) pypdf                 — 纯 Python
    4) pdfminer.six          — 纯 Python,最慢但兼容性尚可

退出码:
    0 成功;2 输入不存在/不是 PDF;3 所有引擎失败;4 抽取出但文本疑似扫描件(仍写出 JSON,供上层决定走 OCR)。

说明:
    - 本脚本不联网、不写日志文件、不改输入文件。
    - 抽取失败的页 text 为空字符串,不臆造内容。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

MIN_CHARS_FOR_TEXT_PDF = 120  # 平均每页低于该字符数则疑似扫描件


def norm_text(t: str) -> str:
    if not t:
        return ""
    return t.replace("\r\n", "\n").replace("\r", "\n").strip()


def extract_fitz(pdf_path: str):
    import fitz  # PyMuPDF

    pages = []
    with fitz.open(pdf_path) as doc:
        for i, p in enumerate(doc, start=1):
            t = norm_text(p.get_text("text"))
            pages.append({"page": i, "text": t, "chars": len(t)})
    return pages, "fitz"


def extract_pdftotext(pdf_path: str):
    exe = shutil.which("pdftotext")
    if not exe:
        raise RuntimeError("pdftotext not found")
    with tempfile.TemporaryDirectory() as td:
        layout = os.path.join(td, "out.txt")
        # -enc UTF-8 保证编码;-q 静默;不用 -layout 以免双栏混排时破坏阅读序
        r = subprocess.run(
            [exe, "-enc", "UTF-8", "-q", pdf_path, layout],
            capture_output=True, timeout=300,
        )
        if r.returncode != 0 or not os.path.exists(layout):
            raise RuntimeError(f"pdftotext failed rc={r.returncode}")
        with open(layout, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
    blocks = raw.split("\f")
    pages = []
    for i, b in enumerate(blocks, start=1):
        t = norm_text(b)
        if t or i <= len(blocks):
            pages.append({"page": i, "text": t, "chars": len(t)})
    if pages and pages[-1]["text"] == "" and pages[-1]["page"] == len(blocks):
        pages[-1:] = []  # 尾部换页符产生的空页
    return pages, "pdftotext"


def extract_pypdf(pdf_path: str):
    try:
        from pypdf import PdfReader
    except ImportError:  # 旧包名
        from PyPDF2 import PdfReader

    pages = []
    with open(pdf_path, "rb") as f:
        reader = PdfReader(f)
        if getattr(reader, "is_encrypted", False):
            try:
                reader.decrypt("")
            except Exception:
                raise RuntimeError("pdf encrypted, empty-password decrypt failed")
        for i, p in enumerate(reader.pages, start=1):
            try:
                t = norm_text(p.extract_text() or "")
            except Exception:
                t = ""
            pages.append({"page": i, "text": t, "chars": len(t)})
    return pages, "pypdf"


def extract_pdfminer(pdf_path: str):
    from pdfminer.high_level import extract_text

    t = norm_text(extract_text(pdf_path))
    # pdfminer 只给全文:按换页符近似分页
    pages = []
    for i, b in enumerate(t.split("\f"), start=1):
        tb = norm_text(b)
        pages.append({"page": i, "text": tb, "chars": len(tb)})
    return pages, "pdfminer"


ENGINES = [("fitz", extract_fitz), ("pdftotext", extract_pdftotext),
           ("pypdf", extract_pypdf), ("pdfminer", extract_pdfminer)]


def main() -> int:
    ap = argparse.ArgumentParser(description="Page-level PDF text extraction with fallbacks")
    ap.add_argument("pdf")
    ap.add_argument("out")
    ap.add_argument("--engine", default="auto",
                    choices=["auto", "fitz", "pdftotext", "pypdf", "pdfminer"])
    args = ap.parse_args()

    if not os.path.isfile(args.pdf):
        print(json.dumps({"ok": False, "error": f"input not found: {args.pdf}"}))
        return 2
    if os.path.getsize(args.pdf) < 100:
        print(json.dumps({"ok": False, "error": "input too small to be a PDF"}))
        return 2

    order = ENGINES if args.engine == "auto" else [e for e in ENGINES if e[0] == args.engine]
    errors = []
    pages = None
    engine = None
    for name, fn in order:
        try:
            pages, engine = fn(args.pdf)
            total_chars = sum(p["chars"] for p in pages)
            if pages and total_chars > 0:
                break
            errors.append(f"{name}: empty extraction")
        except Exception as e:  # noqa: BLE001 — 记录原始错误供上层诊断
            errors.append(f"{name}: {type(e).__name__}: {e}")
            pages, engine = None, None

    if not pages:
        print(json.dumps({"ok": False, "error": "all engines failed", "detail": errors}))
        return 3

    total_chars = sum(p["chars"] for p in pages)
    npages = max(len(pages), 1)
    scanned = (total_chars / npages) < MIN_CHARS_FOR_TEXT_PDF

    result = {
        "ok": True,
        "engine": engine,
        "pages": pages,
        "meta": {
            "num_pages": len(pages),
            "total_chars": total_chars,
            "avg_chars_per_page": round(total_chars / npages, 1),
            "likely_scanned": scanned,
            "try_errors": errors,
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(json.dumps({"ok": True, "engine": engine, "num_pages": len(pages),
                      "likely_scanned": scanned}, ensure_ascii=False))
    return 4 if scanned else 0


if __name__ == "__main__":
    sys.exit(main())
