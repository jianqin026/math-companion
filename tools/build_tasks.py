# -*- coding: utf-8 -*-
"""
建立「必刷5000题」讲次 → 数学学伴章节 id 的映射，并生成抓取任务清单。

cid 依据 math-companion.html 的 CHAPTERS 表：
  g1-1..g1-10  必修第一册(1-5) + 必修第二册(6-10)
  g2-1..g2-8   选择性必修第一册(1-3) + 第二册(1-2) + 第三册(1-3)
"""
import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# 讲号 → (cid, 难度倾向)
# 难度判定规则：讲次中带"综合/拓展/压轴/题型全归纳/恒成立/证明/最值/范围"→提高；其余→基础
HARD_HINT = ("综合", "拓展", "压轴", "全归纳", "恒成立", "证明", "最值", "范围",
             "应用", "存在性", "定点", "定值", "轨迹", "分类", "递推", "隐圆",
             "偏移", "同构", "双变量", "阿基米德", "旋转", "距离")

LECTURE_CID = {
    1: "g1-1", 2: "g1-1", 3: "g1-2", 4: "g1-2", 5: "g1-2",
    6: "g1-3", 7: "g1-3", 8: "g1-3", 11: "g1-3", 12: "g1-3", 13: "g1-3",
    9: "g1-4", 10: "g1-4", 17: "g1-4",
    28: "g1-5", 29: "g1-5", 30: "g1-5", 31: "g1-5", 32: "g1-5", 33: "g1-5", 34: "g1-5",
    35: "g1-6", 36: "g1-6", 37: "g1-6", 38: "g1-6",
    39: "g1-7",
    46: "g1-8", 47: "g1-8", 48: "g1-8", 49: "g1-8", 50: "g1-8",
    51: "g1-8", 52: "g1-8", 53: "g1-8", 55: "g1-8", 56: "g1-8",
    54: "g2-1",
    57: "g2-2", 58: "g2-2", 59: "g2-2", 60: "g2-2", 61: "g2-2", 62: "g2-2", 63: "g2-2",
    64: "g2-3", 65: "g2-3", 66: "g2-3", 67: "g2-3", 68: "g2-3", 69: "g2-3", 70: "g2-3",
    71: "g2-3", 72: "g2-3", 73: "g2-3", 74: "g2-3", 75: "g2-3", 76: "g2-3", 77: "g2-3",
    78: "g2-3", 79: "g2-3", 80: "g2-3", 81: "g2-3", 82: "g2-3",
    40: "g2-4", 41: "g2-4", 42: "g2-4", 43: "g2-4", 44: "g2-4", 45: "g2-4",
    14: "g2-5", 15: "g2-5", 16: "g2-5", 18: "g2-5", 19: "g2-5", 20: "g2-5",
    21: "g2-5", 22: "g2-5", 23: "g2-5", 24: "g2-5", 25: "g2-5", 26: "g2-5", 27: "g2-5",
    85: "g2-6", 86: "g2-6", 87: "g2-6",
    88: "g2-7", 89: "g2-7", 90: "g2-7", 91: "g2-7", 92: "g2-7", 93: "g2-7",
    83: "g2-8", 84: "g2-8",
}


def build():
    idx = json.load(io.open(os.path.join(HERE, "kb_index.json"), encoding="utf-8"))
    tasks = []
    for x in idx:
        if "解析版" not in x["folder_path"]:
            continue
        m = re.search(r"第(\d+)讲", x["title"])
        if not m:
            continue
        n = int(m.group(1))
        cid = LECTURE_CID.get(n)
        if not cid:
            print("WARN 未映射讲次:", n, x["title"])
            continue
        title = re.sub(r"\.pdf$", "", x["title"]).strip()
        clean_name = re.sub(r"^第\d+讲\s*", "", title)
        level = "提高" if any(h in clean_name for h in HARD_HINT) else "基础"
        tasks.append({
            "lec": n,
            "media_id": x["media_id"],
            "title": title,
            "cid": cid,
            "level": level,
            "src": "必刷5000题·%s" % title,
            "slug": "lec%02d" % n,
        })
    tasks.sort(key=lambda t: t["lec"])
    return tasks


if __name__ == "__main__":
    tasks = build()
    out = os.path.join(HERE, "fetch_tasks.json")
    json.dump(tasks, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    import collections
    c = collections.Counter(t["cid"] for t in tasks)
    print("任务数:", len(tasks), "->", out)
    print("按章:", dict(sorted(c.items())))
    print("难度:", dict(collections.Counter(t["level"] for t in tasks)))
