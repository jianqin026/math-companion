# -*- coding: utf-8 -*-
"""
从 ima「必刷5000题」PDF解析版 markdown 提取选择题。

PDF 格式特点：
  - 题号是裸数字行首: "156已知函数..." 或 "157 若..."
  - 选项独占行: "A. ...", "B. ...", "C. ...", "D. ..."
  - 答案: 【答案】C
  - 解析: 【解析】...
  - 公式是 LaTeX（保留原文，不改写）

只收：题干完整、ABCD 四选项齐全、答案字母明确、无图依赖的题。
"""
import argparse
import io
import json
import re
import sys
os_path = __import__("os").path
sys.path.insert(0, os_path.dirname(os_path.abspath(__file__)))
from latex_util import latex_to_text, has_broken_latex, safe_truncate, clip_plain, fix_ocr_latex

NUM_START = re.compile(r"^(\d{1,4})\s*", re.M)
ANS_RE = re.compile(r"【答案】\s*([A-D]{1,4})")
WHY_RE = re.compile(r"【解析】(.*?)(?=^\d{1,4}\s|【答案】|故选\s*[:：]?\s*[A-D]{1,4}|\n\s*(?<!\\)#|(?:^|\n)[^\n]{0,40}[（(]\s*20\d{2}\s*[·•]|\Z)", re.S | re.M)
OPT_LINE = re.compile(r"^\s*([ABCD])[.．、]\s*(.*)$")


def clean(s):
    s = s.replace("\r", "")
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)      # 去图
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def split_blocks(text):
    """按题号切块。只认行首 1-3 位数字。"""
    marks = list(NUM_START.finditer(text))
    blocks = []
    for i, m in enumerate(marks):
        start = m.start()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        blocks.append((int(m.group(1)), text[start:end]))
    return blocks


def extract_one(num, block):
    body = clean(block)
    # 块首可能粘带上一题的"解题总结/方法总结"尾巴，取总结之后的真正题目起点
    if re.search(r"【(?:解题|方法|知识)总结】", body):
        # 找到总结里最后一个编号项之后的位置
        m = re.search(r"\d{0,2}[、，,]\s*[^（(\n]{2,60}?[。.]\s*\n\s*(?=\()", body)
        if m:
            body = body[m.end():]
    am = ANS_RE.search(body)
    if not am:
        return None
    ans_raw = am.group(1)
    # 多选：2个以上字母 -> 索引数组；单选：保留字母，由 batch 转换
    ans = list(ans_raw) if len(ans_raw) > 1 else ans_raw

    # 选项：找连续 A B C D 行
    lines = body.split("\n")
    opt_idx = None
    for i, ln in enumerate(lines):
        m = OPT_LINE.match(ln)
        if m and m.group(1) == "A":
            # 后面 3 行内要能找到 B C D
            got = {}
            for j in range(i, min(i + 12, len(lines))):
                mm = OPT_LINE.match(lines[j])
                if mm:
                    got.setdefault(mm.group(1), mm.group(2).strip())
            if all(k in got for k in "ABCD"):
                opt_idx = i
                opts = [got[k] for k in "ABCD"]
                break
    if opt_idx is None:
        return None
    if any(not o for o in opts):
        return None

    stem = "\n".join(lines[:opt_idx]).strip()
    # 剔除混入知识梳理/题型归纳的块
    if re.search(r"知识梳理|必考题型|解题方法总结|知识清单", stem):
        return None
    # 去掉题号
    stem = re.sub(r"^\d{1,4}\s*", "", stem).strip()
    # 反复去掉开头的孤立数字（PDF 解析常把题号转成 "9" "0" "4"）
    for _ in range(3):
        stem2 = re.sub(r"^\d{1,2}\s*(?=[（(])", "", stem).strip()
        if stem2 == stem:
            break
        stem = stem2
    # 去掉开头粘带的上一题尾巴，如 "、含参时注意分类讨论. (96(2024·…"
    stem = re.sub(r'^[\s\n]*[、，,]?\s*\d{0,2}[、，,]?\s*[^（(\n]{2,60}?[。.]\s*', '', stem, count=1)
    # 去掉残留的双层题号 "(96(" -> "("
    stem = re.sub(r'^\(\d{1,4}\(\s*(?=\d{4}[·•])', '(', stem)
    # 去掉开头的试卷来源括号，如 (陕西省宝鸡市…试题)
    stem = re.sub(r"^[（(][^）)]{4,80}(?:试题|试卷|模拟|联考|月考|期中|期末)[^）)]*[）)]\s*", "", stem).strip()
    if not stem:
        return None

    # 图依赖：题干里提到"如图/下图/图中"且原文有图标记
    if "【图】" in stem or re.search(r"如图|下图|图中所示|如图所示", stem):
        if re.search(r"如图|下图|图中所示|如图所示", stem):
            return None
    if re.search(r"\|\s*-{2,}", stem):
        return None

    # 选项不能含"如图"等图依赖
    if any(re.search(r"如图|下图|图中", o) for o in opts):
        return None

    # 题干不应残留答案行
    if "【答案】" in stem:
        return None

    # 题干长度合理
    if len(stem) < 12 or len(stem) > 1500:
        return None

    why = ""
    wm = WHY_RE.search(body)
    if wm:
        why = clean(wm.group(1))
        # 边界停在“故选:X”之前时，把答案句补回解析末尾
        tail = re.match(r"\s*(故选\s*[:：]?\s*[A-D]{1,4}[.。]?)", body[wm.end():])
        if tail:
            why = why.rstrip() + " " + tail.group(1)
        # 去掉解析里粘连的下一题/标题（# 标题），并保证截断不破坏公式
        why = re.split(r"\s*(?<!\\)#\s*", " " + why)[0].strip()
        why = re.sub(r"\n+", " ", why).strip()
        why = safe_truncate(why, 1200)

    # 公式残缺检查：题干 + 选项
    if has_broken_latex(stem) or any(has_broken_latex(o) for o in opts):
        return None

    # 保存 LaTeX 原文（用于 KaTeX 渲染），转换后的是可读兜底
    q_latex, opts_latex, why_latex = fix_ocr_latex(stem), [fix_ocr_latex(o) for o in opts], fix_ocr_latex(why)
    stem = latex_to_text(q_latex)
    opts = [latex_to_text(o) for o in opts_latex]
    why = latex_to_text(why_latex)
    why = clip_plain(why, 1200)
    # 转换后可能变空
    if not stem or any(not o for o in opts):
        return None
    # 转换后仍残留不可读的公式痕迹 -> 剔除
    junk = re.compile(r"\\|\bfrac\b|\bsqrt\b|\bbegin\b|\bend\b|\^\(|\\")
    if junk.search(stem) or any(junk.search(o) for o in opts):
        return None
    # 选项过短或互相重复
    if any(len(o) < 1 for o in opts):
        return None
    if len(set(opts)) < 3:
        return None

    return {"q": stem, "opts": opts, "ans": ans, "why": why,
            "q_latex": q_latex, "opts_latex": opts_latex, "why_latex": why_latex}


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
    for num, b in blocks:
        it = extract_one(num, b)
        if not it:
            continue
        key = re.sub(r"\s+", "", it["q"])[:70]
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
    else:
        sys.stdout.write(txt)
    print("blocks %d kept %d" % (len(blocks), len(out)))


if __name__ == "__main__":
    main()
