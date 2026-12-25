# -*- coding: utf-8 -*-
"""
提取 ima「人教版高中数学资料 / A版必修二举一反三系列2025 / 专题10.x 概率(解析版)」里的选择题。

格式特点：
  - 例/变式编号： [例1] / 变式 1-1(来源) / 【变式2-1】（来源） / 例1(来源)
    或纯数字编号： 1.(24-25高一下·…)
  - 选项独占行 A. / B. / C. / D.，或 `$$\\text{ A.} ...$$`
  - 解析标记：解题思路 / 解答过程（可带 [] 【】），结尾「故选: C.」
  - 只收四选项齐全、有明确「故选」、无图依赖、无表格依赖的选择题
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from latex_util import latex_to_text, has_broken_latex, safe_truncate, clip_plain, fix_ocr_latex, latex_field_ok, repair_latex_math

LABEL_EX = re.compile(r"^[\s\[【]*(?:例|变式)\s*\d+(?:\s*[-－]\s*\d+)?\s*[\]】]?\s*")
LABEL_NUM = re.compile(r"^\d{1,2}[.．]\s*")
CHOOSE = re.compile(r"故选\s*[:：]\s*([A-D](?:\s*[、,，]?\s*[A-D])*)")
MARK = re.compile(r"(?:【|\[)?\s*(?:解题思路|解答过程)\s*(?:】|\])?\s*[：:]?")
OPT_LINE = re.compile(r"^\s*([ABCD])\s*[.．、]\s*(.*)$")


def dedupe_phrase(s):
    """OCR 偶发把同一短语重复两遍（如“的中奖概率的中奖概率”），合并之。"""
    return re.sub(r"([\u4e00-\u9fff]{4,8})\1", r"\1", s) if s else s


def clean(s):
    s = s.replace("\r", "")
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def split_blocks(text):
    ex_style = re.search(r"(?m)^\s*(?:\[|【)?\s*(?:例|变式)\s*\d", text) is not None
    if ex_style:
        pat = re.compile(r"(?m)^(?=\s*(?:\[|【)?\s*(?:例|变式)\s*\d+(?:\s*[-－]\s*\d+)?\s*[\]】]?\s*[（(])")
    else:
        pat = re.compile(r"(?m)^(?=\d{1,2}[.．]\s*[（(]\s*(?:\d{2,4}\s*[-－]\s*\d{2}|\d{4}))")
    starts = [m.start() for m in pat.finditer(text)]
    return [(i, text[s:(starts[i + 1] if i + 1 < len(starts) else len(text))]) for i, s in enumerate(starts)]


def prep_options_text(left):
    # $$...\text{ A.} ...$$ -> 行首 A.
    s = re.sub(r"\$\$?\s*\\text\{\s*([ABCD])\s*[.．、]\s*\}\s*", lambda m: "\n%s. " % m.group(1), left)
    # 同行的 `$$B.` 拆分
    s = re.sub(r"\$\$\s*([ABCD])\s*[.．、]\s*", lambda m: "$$\n%s. " % m.group(1), s)
    return s


def extract_one(idx, block):
    body = clean(block)
    body = LABEL_EX.sub("", body, count=1) if re.match(r"\s*(?:\[|【)?\s*(?:例|变式)", body) else LABEL_NUM.sub("", body, count=1)
    ch = CHOOSE.findall(body)
    if not ch:
        return None
    ans_raw = re.sub(r"[^A-D]", "", ch[-1])
    if not ans_raw:
        return None

    mk = MARK.search(body)
    if mk:
        left, right = body[:mk.start()], body[mk.start():]
    else:
        ci = body.rfind("故选")
        left, right = (body[:ci], body[ci:]) if ci > 0 else (body, "")
    if "故选" in left:
        left = left[:left.rfind("故选")]

    left2 = prep_options_text(left)
    lines = left2.split("\n")
    opts_map = {}
    order = []
    cur = None
    for ln in lines:
        m = OPT_LINE.match(ln)
        if m and m.group(1) not in opts_map:
            cur = m.group(1)
            order.append(cur)
            opts_map[cur] = [m.group(2).strip()]
        elif cur:
            # 选项续行
            txt = ln.strip()
            if txt and not txt.startswith("#") and not re.match(r"^(?:[（(]?\d+[)）]|$)", txt[:3]):
                opts_map[cur].append(txt)
    if "".join(order) != "ABCD":
        return None
    opts = [re.sub(r"\s+", " ", " ".join(opts_map[k])).strip() for k in "ABCD"]
    if any(not o for o in opts):
        return None

    # 题干：第一个 A. 行之前
    a_pos = None
    for i, ln in enumerate(lines):
        if re.match(r"^\s*A\s*[.．、]", ln):
            a_pos = i
            break
    if a_pos is None:
        return None
    stem = "\n".join(lines[:a_pos]).strip()
    stem = re.sub(r"\s+", " ", stem)
    if len(stem) < 10 or len(stem) > 1500:
        return None
    if re.search(r"如图|下图|图中所示|如图所示|下图所示|下表|如下表|\[图\]|【图】", stem):
        return None
    if any(re.search(r"如图|下图|图中", o) for o in opts):
        return None
    if "|" in stem or "|" in "".join(opts):
        return None
    if re.search(r"知识梳理|题型归纳|解题方法总结", stem):
        return None

    # 解析
    why_raw = ""
    if right:
        w = body[mk.start():] if mk else right
        w = re.sub(r"^(?:【|\[)?\s*(?:解题思路|解答过程)\s*(?:】|\])?\s*[：:]?", "", w).strip()
        w = re.sub(r"(?:【|\[)?\s*解答过程\s*(?:】|\])?\s*[：:]?", " 过程：", w)
        w = re.sub(r"(?:【|\[)?\s*解题思路\s*(?:】|\])?\s*[：:]?", " 思路：", w)
        ci = w.rfind("故选")
        if ci > 0:
            w = w[:ci]
        w = re.split(r"\s*(?<!\\)#\s*", " " + w)[0].strip()
        w = re.sub(r"\s+", " ", w).strip()
        w = safe_truncate(w, 1200)
        why_raw = w

    stem, opts, why_raw = dedupe_phrase(stem), [dedupe_phrase(o) for o in opts], dedupe_phrase(why_raw)
    q_latex = fix_ocr_latex(stem)
    opts_latex = [fix_ocr_latex(o) for o in opts]
    why_latex = fix_ocr_latex(why_raw)

    if has_broken_latex(q_latex) or any(has_broken_latex(o) for o in opts_latex):
        return None

    stem_plain = latex_to_text(q_latex)
    opts_plain = [latex_to_text(o) for o in opts_latex]
    why_plain = latex_to_text(why_latex) if why_latex else ""
    why_plain = clip_plain(why_plain, 1200)
    if any(re.search(r"\\|frac|sqrt", x or "") for x in [stem_plain] + opts_plain):
        return None
    if len(set(opts_plain)) < 3 or any(not o for o in opts_plain):
        return None

    rec = {"q": stem_plain, "opts": opts_plain,
           "ans": list(ans_raw) if len(ans_raw) > 1 else ans_raw,
           "why": why_plain, "q_latex": q_latex, "opts_latex": opts_latex, "why_latex": why_latex}
    # 校验（不合法则去掉对应 latex 字段，让前端回退纯文本）
    for f in ("q_latex", "why_latex"):
        v = rec.get(f)
        if v and not latex_field_ok(v) and not latex_field_ok(repair_latex_math(v)):
            rec.pop(f, None)
    if not all(latex_field_ok(o) or latex_field_ok(repair_latex_math(o)) for o in rec["opts_latex"]):
        rec.pop("opts_latex", None)
    return rec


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
    out, seen = [], set()
    for idx, b in blocks:
        it = extract_one(idx, b)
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
