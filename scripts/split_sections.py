#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""split_sections.py — 论文章节地图(确定性切分,不调用模型)。

用途:
    读 extract_pdf.py 产出的页级文本,识别章节标题,输出"章节地图":
    每节 {section_id, title, level, page_start, page_end, char_count, flag_long}。
    章节骨架跟随论文自身结构,是"对得上"的基础;阅读者按此逐节填卡,
    每条笔记锚点引用 section_id + 页码,实现"找得回"。

识别的标题形态:
    同行式:"1. Introduction"  "1 Introduction"  "1.1 Dataset"  "1.1.2 xxx"
            "II. METHODS"  "一、引言"  "(一)方法"  "第3章 实验设置"
    分行式:pdftotext 等引擎常把编号与标题拆成两行:
            行A 是纯编号("3.1"/"1."),行B 是短标题(字母开头)→ 合并为一条标题。
    无编号常见标题词:Abstract/Introduction/Background/Results/Conclusion/
            References/Appendix/摘要/引言/结果/结论/参考文献/附录 等。

防误报规则(表格数字行、页眉回声、目录重复是主要噪声源):
    1) 标题部分必须以字母开头且 ≤80 字符 ≤16 词、无 et al;
    2) 编号标题做**序列合理性校验**:新章号只能 +1,新节号须属于当前章,
       表格里的 "28.4"/"0.2"/"90.4" 等不可能通过;
    3) 无编号歧义词(model/method/results 等通用词)做**表格区检测**:
       若其后的短行密集且多含数字/引用号,判定为表内标签,拒绝;
    4) 同名同层重复仅保留首次;参考文献之后不再切正文(附录除外)。

输出:
    sections.json:
    {
      "ok": true,
      "sections": [ {"section_id": "1", "title": "1 Introduction", "level": 1,
                      "page_start": 1, "page_end": 3, "char_count": 5120,
                      "flag_long": false}, ... ],
      "page_texts": [ {"page": 1, "text": "..."} ... ],
      "stats": {"headings_found": N, "sections": N, "split_heading_count": M,
                "rejected_count": K}
    }

    识别不到标题时输出单节 "全文",stats.headings_found=0,上层应把该情况
    记入 uncertainties,而不是硬造章节。

用法:
    python split_sections.py <paper_pages.json> <out_sections.json>
"""
from __future__ import annotations

import json
import re
import sys

MAX_TITLE_CHARS = 80
MAX_TITLE_WORDS = 16
MAX_BODY_CHARS_PER_SECTION = 20000  # 超长节打 flag,提示上层分片阅读

LETTER = r"[A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F\u4e00-\u9fff]"
UPPER = r"[A-Z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F\u4e00-\u9fff]"
NUM_TITLE = re.compile(
    r"^\s*(?:"
    rf"(?P<sub>[0-9]{{1,2}}(?:\.[0-9]{{1,2}}){{1,2}})[ \t]+{UPPER}"   # 1.1 标题
    rf"|(?P<dot>[0-9]{{1,2}})\.[ \t]+{UPPER}"                          # 1. 标题
    rf"|(?P<plain>[0-9]{{1,2}})[ \t]+{UPPER}"                          # 1 标题
    rf"|(?P<rom>[IVXLC]{{1,5}})\.[ \t]+{UPPER}"                        # II. 标题
    r"|(?P<cn>[一二三四五六七八九十]+)、\s*\S"                            # 一、标题
    r"|(?P<cn2>（[一二三四五六七八九十]+）)\s*\S"                        # (一)标题
    r"|(?P<chap>第\s*[0-9一二三四五六七八九十]+\s*章)\s*\S"              # 第3章 标题
    r")"
)
BARE_NUM = re.compile(r"^\s*(?:[0-9]{1,2}(?:\.[0-9]{1,2}){0,2}\.?|[IVXLC]{1,5}\.)\s*$")
NEXT_LINE_TITLE = re.compile(r"^[A-Z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F\u4e00-\u9fff]")
# 目录点引导线 + 行尾页码:"...... 8"
TRAIL_LEADERS = re.compile(r"[.·⋅\u2026][ .·⋅\u2026]{2,}\s*\d{0,3}\s*$")


def strip_leaders(s: str) -> str:
    return TRAIL_LEADERS.sub("", s).strip()

UNNUMBERED_STRONG = {  # 强标志词:出现即认为标题
    "abstract", "summary", "references", "bibliography",
    "acknowledgements", "acknowledgments", "appendix", "appendices",
    "supplementary material",
    "摘要", "概要", "参考文献", "致谢", "鸣谢", "附录",
}
UNNUMBERED_GENERIC = {  # 歧义通用词:需通过表格区检测
    "introduction", "引言", "background", "背景", "preliminaries", "预备知识",
    "related work", "相关工作", "literature review", "文献综述",
    "approach", "方法", "method", "methods", "methodology",
    "materials and methods", "材料与方法", "our approach",
    "model", "models", "模型", "model architecture",
    "problem definition", "problem formulation", "问题定义",
    "experiment", "experiments", "实验", "experimental setup", "实验设置",
    "experimental results", "实验结果", "results", "结果",
    "results and discussion", "结果与讨论", "evaluation", "评估", "评价",
    "ablation", "ablation study", "消融实验", "analysis", "分析",
    "discussion", "讨论", "conclusion", "conclusions", "结论", "结束语",
    "limitations", "局限", "局限性", "notation", "dataset", "datasets",
}
REF_STOP = {"references", "bibliography", "参考文献"}
# 图表题注:真标题不会内嵌 "Figure 3:"/"Table 2:"/"图3:" 这类标签
CAPTION = re.compile(
    r"(?:Figure|Fig\.?|Table|Listing|Algorithm|图|表|算法)\s*[A-G0-9]", re.IGNORECASE)


def clean_line(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def has_letter(s: str) -> bool:
    return re.search(r"[A-Za-z\u00C0-\u024F\u4e00-\u9fff]", s) is not None


def is_title_like(line: str) -> bool:
    line = strip_leaders(line)
    if not line or len(line) > MAX_TITLE_CHARS:
        return False
    if re.search(r"\bet\.? al\b", line, re.IGNORECASE):
        return False
    if not has_letter(line):
        return False
    if len(line.split()) > MAX_TITLE_WORDS:
        return False
    if line.endswith((".", "。", ";", "；")) and " " in line:
        return False
    return True


def parse_id(id_part: str):
    """'3' -> ('plain',3);'3.2' -> ('sub',3,2);'3.2.1' -> ('sub3',3,2,1);'II' -> rom"""
    id_part = id_part.rstrip(".").strip()
    if re.match(r"^[IVXLC]+$", id_part):
        return ("rom", id_part)
    parts = id_part.split(".")
    if len(parts) == 1:
        return ("plain", int(parts[0]))
    if len(parts) == 2:
        return ("sub", int(parts[0]), int(parts[1]))
    return ("sub3", int(parts[0]), int(parts[1]), int(parts[2]))


class SeqState:
    """编号序列状态,用于合理性校验。"""

    def __init__(self):
        self.l1 = 0
        self.l2 = 0
        self.l3 = 0

    def allow(self, id_part: str) -> bool:
        kind = parse_id(id_part)
        if kind[0] == "rom":
            return True
        if kind[0] == "plain":
            n = kind[1]
            if self.l1 == 0:
                return n <= 3
            return n <= self.l1 + 2  # 允许跳号(某章标题抽取失败时不级联拒绝)
        if kind[0] == "sub":
            a, b = kind[1], kind[2]
            if self.l1 == 0:
                return b <= 3  # 章号缺失(无编号/被引擎丢失)时,首个小节负责锚定章
            if a == self.l1:
                return self.l2 - 1 <= b <= self.l2 + 2
            if self.l1 < a <= self.l1 + 2:
                return b <= 3
            return False
        if kind[0] == "sub3":
            a, b, c = kind[1], kind[2], kind[3]
            if self.l1 == 0:
                return b <= 2 and c <= 2
            if a == self.l1 and abs(b - self.l2) <= 2:
                return c <= self.l3 + 2
            return False
        return False

    def update(self, id_part: str):
        kind = parse_id(id_part)
        if kind[0] == "rom":
            return
        if kind[0] == "plain":
            if self.l1 == 0 or kind[1] > self.l1:
                self.l1, self.l2, self.l3 = kind[1], 0, 0
        elif kind[0] == "sub":
            a, b = kind[1], kind[2]
            if self.l1 == 0 or a > self.l1:
                self.l1 = max(a, self.l1)
                self.l2, self.l3 = b, 0
            elif a == self.l1:
                self.l2, self.l3 = b, 0
        elif kind[0] == "sub3":
            a, b, c = kind[1], kind[2], kind[3]
            if self.l1 == 0:
                self.l1, self.l2, self.l3 = a, b, c
            elif a == self.l1:
                self.l2, self.l3 = b, c


def looks_like_table_region(lines_after: list[str]) -> bool:
    """其后数个非空行:短行密集且多含数字/引用号 → 表格区。"""
    sample = [ln for ln in lines_after if ln.strip()][:6]
    if len(sample) < 3:
        return False
    short = sum(1 for ln in sample if len(ln.strip()) <= 25)
    numish = sum(1 for ln in sample
                 if re.search(r"[0-9]|\[\d+\]|\[[A-Z]{1,3}\]", ln))
    if len(sample) >= 4:
        return short >= 4 and numish >= 3
    return short >= 3 and numish >= 2


def match_inline_heading(line: str):
    """返回 (section_id 或 None, level) 或 None。"""
    line = strip_leaders(line)
    m = NUM_TITLE.match(line)
    if m and is_title_like(line):
        g = m.lastgroup
        if g == "sub":
            num = m.group("sub")
            return num, min(num.count(".") + 1, 3)
        if g == "dot":
            return m.group("dot"), 1
        if g == "plain":
            return m.group("plain"), 1
        if g == "rom":
            return m.group("rom"), 1
        if g in ("cn", "cn2", "chap"):
            head = re.sub(r"^[（(]|[)）]$", "", m.group(g))
            return head, 1
    low = line.lower().rstrip(" .。:：")
    if line.endswith((".", "。", ",", ";", "；", ":")):
        return None  # 句词/句式不是标题("results." 等)
    if low in UNNUMBERED_STRONG and len(line) <= 60:
        return None, 1
    if low in UNNUMBERED_GENERIC and len(line) <= 60 and len(line.split()) <= 4:
        return None, 1
    return None


def is_urlish(s: str) -> bool:
    return "://" in s or s.lower().startswith(("www.", "http"))


def page_line_span(flat: list, start: int) -> tuple[int, int]:
    """该行所在页的行范围 [pstart, pend),用于页内位置判断。"""
    page = flat[start][0]
    pstart = start
    while pstart > 0 and flat[pstart - 1][0] == page:
        pstart -= 1
    pend = start
    while pend < len(flat) and flat[pend][0] == page:
        pend += 1
    return pstart, pend


def split_form_allowed(bare_idx: int, flat: list, nxt: str) -> bool:
    """裸编号行 + 下一标题行的守卫:区分真标题与脚注/URL/长句。"""
    if is_urlish(nxt):
        return False
    pstart, pend = page_line_span(flat, bare_idx)
    rel = (bare_idx - pstart) / max(pend - pstart, 1)
    if rel >= 0.85:  # 页底 15%:脚注区,只接受短标题形态
        return len(nxt) <= 45 and len(nxt.split()) <= 6 and not nxt.endswith((".", "。"))
    return is_title_like(nxt)


def drop_toc_clusters(headings: list) -> tuple[list, int]:
    """目录簇:连续 ≥5 个候选且相邻间距 ≤10 行 → 判为目录,整簇丢弃(保留后续真实标题)。"""
    n = len(headings)
    if n < 5:
        return headings, 0
    to_drop = set()
    run = []
    for k in range(n - 1):
        gap = headings[k + 1][0] - headings[k][0]
        if gap <= 10:
            run.append(k)
        else:
            if len(run) >= 5:
                to_drop.update(run)
            run = []
    if len(run) >= 5:
        to_drop.update(run)
    out = [h for k, h in enumerate(headings) if k not in to_drop]
    return out, len(to_drop)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: split_sections.py <paper_pages.json> <out_sections.json>", file=sys.stderr)
        return 2
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f)
    pages = data.get("pages", [])
    if not pages:
        print(json.dumps({"ok": False, "error": "no pages in input"}))
        return 2

    flat = []  # (page, text)
    for p in pages:
        for ln in (p.get("text") or "").split("\n"):
            flat.append((p["page"], ln))
    lines_only = [t for _, t in flat]

    # Pass 1:收集候选标题
    candidates = []  # (end_idx, page, title, level, sid, id_part)
    i = 0
    split_count = 0
    while i < len(flat):
        page, ln = flat[i]
        c = clean_line(ln)
        hit = match_inline_heading(c)
        if hit:
            sid, level = hit
            title = strip_leaders(c)  # 剥离点引导线;条目保留在候选中供目录簇检测
            idp = sid or ""
            candidates.append((i, page, title, level, sid, idp))
            i += 1
            continue
        if BARE_NUM.match(c):
            j = i + 1
            while j < len(flat) and not flat[j][1].strip():
                j += 1
            if j < len(flat):
                nxt = strip_leaders(clean_line(flat[j][1]))
                # 允许纯词(含无编号标题词)与裸编号合并补回章号;
                # 但下一行自身是编号标题形态时不合并,避免 "2 + 3.1 Attention"
                if NEXT_LINE_TITLE.match(nxt) \
                        and not NUM_TITLE.match(nxt) \
                        and not TRAIL_LEADERS.search(flat[j][1]) \
                        and split_form_allowed(i, flat, nxt):
                    id_part = c.rstrip(".").strip()
                    level = (min(id_part.count(".") + 1, 3)
                             if re.match(r"^[0-9]", id_part) else 1)
                    title = f"{id_part} {nxt}"
                    sid = id_part if re.match(r"^[0-9]", id_part) else nxt[:24]
                    candidates.append((j, flat[j][0], title, level, sid, id_part))
                    split_count += 1
                    i = j + 1
                    continue
        i += 1

    # 目录簇在候选阶段整体丢弃(若放到序列过滤后,被拒条目会断开簇)
    candidates, toc_dropped = drop_toc_clusters(candidates)
    # 簇外残留的点引导线条目(目录散条)剔除
    candidates = [h for h in candidates if not TRAIL_LEADERS.search(flat[h[0]][1])]

    # Pass 2:序列合理性 + 表格区 + 题注/重复编号过滤
    seq = SeqState()
    used_ids: set[str] = set()
    headings = []
    rejected = 0
    for end_idx, page, title, level, sid, id_part in candidates:
        if CAPTION.search(title):
            rejected += 1
            continue
        if id_part and re.match(r"^[0-9]", id_part):
            if not seq.allow(id_part):
                rejected += 1
                continue
            seq.update(id_part)
        else:
            low = title.lower().rstrip(" .。:：")
            if low in UNNUMBERED_GENERIC:
                after = lines_only[end_idx + 1:end_idx + 9]
                if looks_like_table_region(after):
                    rejected += 1
                    continue
        if sid and sid in used_ids:
            rejected += 1  # 编号已用且标题不同 → 表格/附录噪声(同名回声由后续去重处理)
            continue
        if sid:
            used_ids.add(sid)
        headings.append((end_idx, page, title, level, sid))

    # 目录簇丢弃(真实标题在目录之后,去重保留首次即可命中真实标题)
    headings, toc_dropped = drop_toc_clusters(headings)

    # 同名同层去重(保留首次;目录/页眉回声)
    seen: set[tuple] = set()
    dedup = []
    for h in headings:
        key = (re.sub(r"^[0-9IVX.\s]+", "", h[2].lower()), h[3])
        if key in seen:
            continue
        seen.add(key)
        dedup.append(h)
    headings = dedup

    sections = []
    if not headings:
        body = "\n".join(t for _, t in flat)
        sections.append({
            "section_id": "ALL", "title": "全文(未识别到章节标题)", "level": 1,
            "page_start": pages[0]["page"], "page_end": pages[-1]["page"],
            "char_count": len(body), "flag_long": len(body) > MAX_BODY_CHARS_PER_SECTION,
        })
        stats = {"headings_found": 0, "sections": 1, "split_heading_count": 0,
                 "rejected_count": rejected}
    else:
        # 参考文献之后不再切正文,除非其后出现附录
        ref_cut = None
        for k, h in enumerate(headings):
            low = re.sub(r"^[0-9IVX.\s]+", "", h[2].lower())
            if low.rstrip(" .") in REF_STOP:
                ref_cut = k
                break
        if ref_cut is not None:
            after = headings[ref_cut + 1:]
            app_idx = next((m for m, h in enumerate(after)
                            if "append" in h[2].lower() or "附录" in h[2]), None)
            headings = headings[:ref_cut + 1] + \
                (after[app_idx:] if app_idx is not None else [])

        for k, (idx, page, title, level, sid) in enumerate(headings):
            end_idx = headings[k + 1][0] if k + 1 < len(headings) else len(flat)
            body = "\n".join(t for _, t in flat[idx + 1:end_idx])
            if not sid:
                m = re.match(r"^([0-9]{1,2}(?:\.[0-9]{1,2}){0,2}|[IVXLC]{1,5})(?=\s|$|\.)",
                             title)
                sid = m.group(0) if m else title[:24]
            sections.append({
                "section_id": sid,
                "title": title,
                "level": level,
                "page_start": page,
                "page_end": headings[k + 1][1] if k + 1 < len(headings) else pages[-1]["page"],
                "char_count": len(body),
                "flag_long": len(body) > MAX_BODY_CHARS_PER_SECTION,
            })
        stats = {"headings_found": len(headings), "sections": len(sections),
                 "split_heading_count": split_count, "rejected_count": rejected}

    out = {
        "ok": True,
        "sections": sections,
        "page_texts": [{"page": p["page"], "text": p.get("text", "")} for p in pages],
        "stats": stats,
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({"ok": True, **stats}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
