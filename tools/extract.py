# -*- coding: utf-8 -*-
"""
从 ima「高中数学必刷5000题」解析后的 markdown 原文中提取选择题。

只收录：题干完整、四个选项都有内容、答案字母明确、解析不依赖图/表。
题目内容逐字来自原文，不改写、不补题。

用法:
  py -3 tools/extract.py <raw.md> --cid g2-8 --level 基础 --src "必刷5000题·第85讲"
输出: JSON 数组写到 stdout
"""
import argparse
import io
import json
import re
import sys

# 题目块起始标记
BLOCK_START = re.compile(r"^(例|变式|练习|例题|考点)\s*\d+\s*[．.、]", re.M)
# 答案
ANS_RE = re.compile(r"【答案】\s*([A-D])")
# 解析
WHY_RE = re.compile(r"【解析】(.*?)(?=\n\s*(?:例|变式|练习|例题|考点)\s*\d+\s*[．.、]|\n\s*##|\Z)", re.S)
# 选项标签
OPT_TAG = re.compile(r"([ABCD])\s*[．.、]\s*")

# 题干中公式丢失的典型痕迹
BROKEN = [
    "，，", "，．", "、，", "，  ，", "（）", "（　）", "（）",
]


def clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "【图】", s)
    s = s.replace("\\t", " ").replace("\t", " ")
    s = re.sub(r"[ 　]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def has_image_or_table(q):
    if "【图】" in q:
        return True
    if "parseimages" in q:
        return True
    if re.search(r"\|\s*-{2,}", q):     # markdown 表格
        return True
    if q.count("|") >= 4:
        return True
    return False


def broken_formula(q):
    for b in BROKEN:
        if b in q:
            return True
    # 形如 "为，，的" "有，，" 或 中文逗号后紧跟中文逗号
    if re.search(r"[，、]\s*[，、]", q):
        return True
    # "共9支球队，其中，，为" 已被上面覆盖；再抓 "数量词后直接逗号"
    if re.search(r"(共|有|为|是|取|设|已知)\s*[，、]\s*[（(]?", q) and re.search(r"[，、]\s*$", q):
        return True
    return False


def split_blocks(text):
    marks = list(BLOCK_START.finditer(text))
    blocks = []
    for i, m in enumerate(marks):
        start = m.start()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        blocks.append(text[start:end])
    return blocks


def extract_one(block):
    body = clean(block)
    # 去掉末尾的解题方法总结
    body = re.split(r"\n\s*##\s*【解题方法总结】", body)[0]
    body = re.sub(r"^.*?\n", "", body, count=1)   # 去掉标题行(含题号)

    ans_m = ANS_RE.search(body)
    if not ans_m:
        return None
    ans = ans_m.group(1)

    # 定位选项起点：A． 且其后有 B． C． D．
    pos_a = None
    for m in re.finditer(r"A\s*[．.、]", body):
        tail = body[m.end():]
        if re.search(r"B\s*[．.、]", tail) and re.search(r"C\s*[．.、]", tail) and re.search(r"D\s*[．.、]", tail):
            pos_a = m.start()
            break
    if pos_a is None:
        return None

    stem = body[:pos_a].strip()
    opt_text = body[pos_a:ans_m.start()].strip()

    # 按 A B C D 切选项
    tags = list(OPT_TAG.finditer(opt_text))
    if len(tags) < 4:
        return None
    # 只取前四个连续标签
    if [t.group(1) for t in tags[:4]] != ["A", "B", "C", "D"]:
        return None
    opts = []
    for i, t in enumerate(tags[:4]):
        nxt = tags[i + 1].start() if i + 1 < 4 else len(opt_text)
        opts.append(clean(opt_text[t.end():nxt]))
    if any(not o for o in opts):
        return None
    if any(("【图】" in o) or ("parseimages" in o) for o in opts):
        return None
    # 选项长度差异过大通常是丢公式
    if max(len(o) for o in opts) > 40:
        return None

    if not stem:
        return None
    if has_image_or_table(stem):
        return None
    if broken_formula(stem):
        return None
    # 题干里出现未替换的 markdown 表格残留
    if "|" in stem:
        return None

    why = ""
    wm = WHY_RE.search(body)
    if wm:
        why = clean(wm.group(1))
        why = re.sub(r"!\[[^\]]*\]\([^)]*\)", "（见原图）", why)
        why = re.sub(r"\n+", " ", why).strip()
        if len(why) > 400:
            why = why[:400] + "…"

    return {"q": stem, "opts": opts, "ans": ans, "why": why}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--cid", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--doc", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    text = io.open(a.raw, encoding="utf-8").read()
    blocks = split_blocks(text)
    out = []
    seen = set()
    for b in blocks:
        it = extract_one(b)
        if not it:
            continue
        key = it["q"][:60]
        if key in seen:
            continue
        seen.add(key)
        it["cid"] = a.cid
        it["level"] = a.level
        it["src"] = a.src
        if a.doc:
            it["doc"] = a.doc
        out.append(it)

    txt = json.dumps(out, ensure_ascii=False, indent=1)
    if a.out:
        io.open(a.out, "w", encoding="utf-8").write(txt)
        print("WROTE %s  %d questions" % (a.out, len(out)))
    else:
        sys.stdout.write(txt)
    print("blocks scanned: %d, kept: %d" % (len(blocks), len(out)))


if __name__ == "__main__":
    main()
