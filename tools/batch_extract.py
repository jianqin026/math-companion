# -*- coding: utf-8 -*-
"""批量提取所有 PDF 解析版讲次的题目，按 cid 汇总，去重，写 quiz_batch5000.json。"""
import glob
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw")
TASKS = json.load(io.open(os.path.join(HERE, "fetch_tasks.json"), encoding="utf-8"))
TASK_BY_SLUG = {"pdf" + t["slug"]: t for t in TASKS}


def main():
    files = sorted(glob.glob(os.path.join(RAW, "pdflec*.md")))
    allq = []
    stats = []
    for f in files:
        slug = os.path.splitext(os.path.basename(f))[0]
        t = TASK_BY_SLUG.get(slug)
        if not t:
            continue
        out = os.path.join(ROOT, "data", "_q_" + slug + ".json")
        try:
            subprocess.check_call([
                sys.executable, os.path.join(HERE, "extract_pdf.py"), f,
                "--cid", t["cid"], "--level", t["level"],
                "--src", "必刷5000题·" + t["title"],
                "--doc", os.path.basename(f),
                "--out", out,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            qs = json.load(io.open(out, encoding="utf-8"))
        except Exception as e:
            print("FAIL", slug, e)
            continue
        allq.extend(qs)
        stats.append((slug, t["cid"], len(qs)))

    # 答案字母 -> 索引（兼容多选数组）
    for q in allq:
        a = q["ans"]
        if isinstance(a, list):
            q["ans"] = ["ABCD".index(c) for c in a if c in "ABCD"]
        else:
            q["ans"] = "ABCD".index(a) if a in "ABCD" else 0

    # 全局去重（按题干去空白后的前 80 字）
    seen = set()
    dedup = []
    dup = 0
    for q in allq:
        key = re.sub(r"\s+", "", q["q"])[:80]
        if key in seen:
            dup += 1
            continue
        seen.add(key)
        dedup.append(q)

    out = os.path.join(ROOT, "data", "quiz_batch5000.json")
    json.dump(dedup, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    import collections
    c = collections.Counter(q["cid"] for q in dedup)
    l = collections.Counter(q["level"] for q in dedup)
    print("提取总数", len(allq), "去重后", len(dedup), "重复", dup)
    print("按章:", dict(sorted(c.items())))
    print("难度:", dict(l))
    print("产出:", out)
    print("--- 每讲题数 ---")
    print(" ".join("%s:%d" % (s, n) for s, _, n in stats))


if __name__ == "__main__":
    main()
