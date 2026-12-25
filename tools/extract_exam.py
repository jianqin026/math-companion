# -*- coding: utf-8 -*-
"""
提取「全章综合测试卷(解析版)」格式的选择题。
格式：题号 "5.(5分)(来源)题干()"；选项 A./B./C./D.（含 $$\text{ A.} x$$ 形式）；
答案无【答案】标记，用「故选: X」；解析用「解答过程/解题思路」。
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from latex_util import latex_to_text, has_broken_latex, safe_truncate, clip_plain, fix_ocr_latex

# 题号行首： 5.(5分) 或 5． 或 5.
QSTART = re.compile(r"^(\d{1,3})[.．]\s*(?:\(\d+分\))?", re.M)
# 选项：行首 A. / B. 或 $$\text{ A.} xxx$$
OPT_INLINE = re.compile(r"^\s*([ABCD])[.．、]\s*(.*)$")
OPT_TEX = re.compile(r"\$\$\s*\\text\{\s*([ABCD])\.\}\s*(.*?)\$\$", re.S)
CHOOSE = re.compile(r"故选\s*[:：]\s*([A-D]{1,4})")
CHOOSE_TAIL = re.compile(r"故选\s*[:：]\s*([A-D]{1,4})\s*\.")


def clean(s):
    s = s.replace("\r", "")
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def split_blocks(text):
    marks = list(QSTART.finditer(text))
    out = []
    for i, m in enumerate(marks):
        s = m.start()
        e = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((int(m.group(1)), text[s:e]))
    return out


def extract_one(num, block):
    body = clean(block)
    cm = CHOOSE.search(body)
    if not cm:
        return None
    ans_raw = cm.group(1)

    # 跨行收集选项（A/B 可能是 $$\text{ A.}$$ 形式，C/D 可能是行首 C.）
    lines = body.split("\n")
    got = {}
    for i, ln in enumerate(lines):
        m2 = OPT_INLINE.match(ln)
        if m2 and m2.group(1) in "ABCD" and len(ln) < 300:
            key = m2.group(1)
            val = m2.group(2).strip()
            got[key] = (got.get(key, "") + " " + val).strip()
            continue
        for m3 in OPT_TEX.finditer(ln):
            key = m3.group(1)
            val = m3.group(2).strip()
            got[key] = (got.get(key, "") + " " + val).strip()
    if not all(k in got for k in "ABCD"):
        return None
    opts = [got[k].strip() for k in "ABCD"]
    # 找第一个选项所在行作为题干结尾
    opt_start = len(lines)
    for i, ln in enumerate(lines):
        if OPT_INLINE.match(ln) or OPT_TEX.search(ln):
            opt_start = i
            break
    if opts is None or any(not o for o in opts):
        return None

    stem = "\n".join(lines[:opt_start])
    stem = QSTART.sub("", stem, count=1).strip()
    stem = re.sub(r"^[（(][^）)]{3,60}(?:试题|试卷|模拟|联考|期中|期末|练习|一模|二模)[^）)]*[）)]", "", stem).strip()
    if not stem or len(stem) < 12 or len(stem) > 1500:
        return None
    if re.search(r"知识梳理|必考题型|解题方法总结|参考答案|选择题", stem):
        return None
    if re.search(r"如图|下图|图中所示|如图所示", stem):
        return None
    if "【答案】" in stem:
        return None

    # 公式残缺检查（题干和选项）
    if has_broken_latex(stem) or any(has_broken_latex(o) for o in opts):
        return None
    # 提取解析（先取原文，再转可读）
    why_raw = ""
    wm = re.search(r"(?:解答过程|解题思路|解析)\s*[：:]?(.*?)(?=故选|\Z)", body, re.S)
    if wm:
        why_raw = clean(wm.group(1))
        why_raw = re.split(r"\s*(?<!\\)#\s*", " " + why_raw)[0].strip()
        why_raw = re.sub(r"\n+", " ", why_raw).strip()
        why_raw = safe_truncate(why_raw, 1200)
    q_latex, opts_latex, why_latex = fix_ocr_latex(stem), [fix_ocr_latex(o) for o in opts], fix_ocr_latex(why_raw)
    stem = latex_to_text(q_latex)
    opts = [latex_to_text(o) for o in opts_latex]
    why = latex_to_text(why_latex)
    why = clip_plain(why, 1200)

    junk = re.compile(r"\bfrac\b|\bsqrt\b|\\|begin|end|\$\$")
    if junk.search(stem) or any(junk.search(o) for o in opts):
        return None
    if len(set(opts)) < 3 or any(len(o) < 1 for o in opts):
        return None

    return {"q": stem, "opts": opts, "ans": list(ans_raw) if len(ans_raw) > 1 else ans_raw, "why": why,
            "q_latex": q_latex, "opts_latex": opts_latex, "why_latex": why_latex}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--cid", required=True)
    ap.add_argument("--level", default="基础")
    ap.add_argument("--src", required=True)
    ap.add_argument("--doc", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    text = io.open(a.raw, encoding="utf-8").read()
    blocks = split_blocks(text)
    out = []
    seen = set()
    for num, b in blocks:
        it = extract_one(num, b)
        if not it:
            continue
        k = re.sub(r"\s+", "", it["q"])[:70]
        if k in seen:
            continue
        seen.add(k)
        it.update(cid=a.cid, level=a.level, src=a.src)
        if a.doc:
            it["doc"] = a.doc
        out.append(it)
    json.dump(out, io.open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("blocks %d kept %d" % (len(blocks), len(out)))


if __name__ == "__main__":
    main()
