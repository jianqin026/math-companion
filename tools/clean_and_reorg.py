# -*- coding: utf-8 -*-
"""清理超纲/错位知识点、补选必二教材缺口、把 cid 改为按课本+章的中文标识。
数据来源：ima 知识库「人教版高中数学资料」(ima_kb_daUxmwwN) 教材原文与知识点手册。
"""
import json, os, shutil, collections

BASE = os.path.join(os.path.dirname(__file__), "..", "data")
KB = os.path.join(BASE, "kb.json")
QUIZ = os.path.join(BASE, "quiz.json")

# 旧 cid -> 新 cid（按课本 + 章，无 g1/g2 编码）
CID_MAP = {
    "g1-1": "必修第一册·第1章",
    "g1-2": "必修第一册·第2章",
    "g1-3": "必修第一册·第3章",
    "g1-4": "必修第一册·第4章",
    "g1-5": "必修第一册·第5章",
    "g1-6": "必修第二册·第6章",
    "g1-7": "必修第二册·第7章",
    "g1-8": "必修第二册·第8章",
    "g1-9": "必修第二册·第9章",
    "g1-10": "必修第二册·第10章",
    "g2-1": "选择性必修第一册·第1章",
    "g2-2": "选择性必修第一册·第2章",
    "g2-3": "选择性必修第一册·第3章",
    "g2-4": "选择性必修第二册·第1章",
    "g2-5": "选择性必修第二册·第2章",
    "g2-6": "选择性必修第三册·第1章",
    "g2-7": "选择性必修第三册·第2章",
    "g2-8": "选择性必修第三册·第3章",
}

# 2019 版人教 A 已删除内容（超纲）
OUTDATED = {
    "线性规划": lambda x: x["cid"] == "g1-2" and any(k in x["q"] + x["a"] for k in ["线性规划", "可行域", "目标函数"]),
    "三视图": lambda x: x["cid"] == "g1-8" and "三视图" in x["q"],
    "几何概型": lambda x: x["cid"] == "g1-10" and "几何概型" in x["q"],
    "极坐标/参数方程/伸缩变换": lambda x: x["cid"] == "g2-3" and any(k in x["q"] for k in ["极坐标", "参数方程", "伸缩变换"]),
    "直线参数方程": lambda x: x["cid"] == "g2-2" and "参数方程" in x["q"],
    "定积分/微积分基本定理": lambda x: x["cid"] == "g2-5" and any(k in x["q"] for k in ["定积分", "微积分基本定理"]),
    "推理与证明/算法框图": lambda x: x["cid"] == "g2-6" and any(
        k in x["q"] for k in ["归纳推理", "类比推理", "合情推理", "演绎推理", "综合法", "分析法", "反证法", "算法", "框图"]
    ),
    "复数三角表示等": lambda x: x["cid"] == "g1-7" and any(k in x["q"] for k in ["三角表示", "n次方根", "虚立方根", "三角形不等式"]),
}

# 章节错位归位（不删内容，只改 cid + src）
RELOCATE = {
    "解三角形": (lambda x: x["cid"] == "g1-5" and any(k in x["q"] for k in
                 ["正弦定理", "余弦定理", "三角形", "仰角", "俯角", "方向角", "方位角"]),
                 "g1-6", "人教A版必修第二册第6章"),
    "统计回归": (lambda x: x["cid"] == "g1-9" and any(k in x["q"] for k in
                 ["散点图", "曲线拟合", "线性相关", "线性回归", "最小二乘", "相关系数", "独立性检验"]),
                 "g2-8", "人教A版选择性必修第三册第3章"),
    "数学归纳法": (lambda x: x["cid"] == "g2-6" and "数学归纳法" in x["q"],
                   "g2-4", "人教A版选择性必修第二册第4章"),
}

# 依据 ima《普通高中教科书 数学选择性必修第二册（人教社2019年A版）》原文补充
G2S2_ADD = [
    ("选择性必修第二册·第1章", "C", "是", "数列与函数有什么关系",
     r"数列可以看成定义域为正整数集 $N^*$（或其有限子集 $\{1,2,\cdots,n\}$）的特殊函数：序号 $n$ 是自变量，第 $n$ 项 $a_n$ 相当于函数值 $f(n)$。因此数列的图象是一系列离散的点，也可以用函数观点研究数列的单调性、最值等性质。",
     "人教A版选择性必修第二册第4章4.1"),
    ("选择性必修第二册·第1章", "C", "是", "通项公式与递推公式有什么区别",
     r"通项公式直接给出 $a_n$ 与序号 $n$ 之间的对应关系，可据此直接求任意一项；递推公式给出相邻两项（或多项）之间的关系，如 $a_n=3a_{n-1}(n\geqslant 2)$，必须配合首项才能逐项求出后面各项。由有限个前项写出的通项公式并不唯一。",
     "人教A版选择性必修第二册第4章4.1"),
    ("选择性必修第二册·第1章", "M", "是", "由递推式 $c_{n+1}=rc_n+k$ 怎么求通项",
     r"用待定系数法：设 $c_{n+1}-t=r(c_n-t)$，比较系数得 $t=\dfrac{k}{1-r}\ (r\neq 1)$。于是 $\{c_n-t\}$ 是公比为 $r$ 的等比数列，先求 $c_n-t=(c_1-t)r^{n-1}$，再加回 $t$ 即得 $c_n$。",
     "人教A版选择性必修第二册第4章4.3.2"),
    ("选择性必修第二册·第1章", "C", "是", "等比数列的单调性怎么判断",
     r"由 $a_n=a_1q^{n-1}$ 类比指数函数：$a_1>0,\ q>1$ 或 $a_1<0,\ 0<q<1$ 时递增；$a_1>0,\ 0<q<1$ 或 $a_1<0,\ q>1$ 时递减；$q=1$ 时是常数列；$q<0$ 时各项正负交替，不具有单调性。",
     "人教A版选择性必修第二册第4章4.3.1"),
    ("选择性必修第二册·第1章", "E", "是", "等比中项 $G$ 一定有两个吗",
     r"若 $a,G,b$ 成等比数列，则 $G^2=ab$，要求 $a,b$ 同号（$ab>0$），此时 $G=\pm\sqrt{ab}$ 有两个互为相反数的值；而等差中项 $A=\dfrac{a+b}{2}$ 唯一。若 $ab<0$ 则不存在实数等比中项。",
     "人教A版选择性必修第二册第4章4.3.1"),
    ("选择性必修第二册·第1章", "C", "是", "数学归纳法的两个步骤为什么缺一不可",
     r"归纳奠基（验证 $n=n_0$ 成立）提供第一块骨牌，归纳递推（假设 $n=k$ 成立推出 $n=k+1$ 成立）保证骨牌依次传递。缺第一步则没有起点，缺第二步只验证了有限个特例，都无法断定对从 $n_0$ 起的所有正整数成立。",
     "人教A版选择性必修第二册第4章4.4*"),
    ("选择性必修第二册·第1章", "M", "分步提示", "中国古代数学家怎样求数列和",
     r"教材「阅读与思考」介绍：刘徽用「平行数±中平里」计算等差数列和，给出与 $S_n=\dfrac{n(a_1+a_n)}{2}$ 等价的方法；沈括「隙积术」、杨辉「垛积术」研究三角垛等高阶等差数列求和。课本中等差求和用倒序相加法，等比求和用错位相减法。",
     "人教A版选择性必修第二册第4章阅读与思考"),
    ("选择性必修第二册·第2章", "M", "是", "已知切点或斜率怎么求曲线的切线方程",
     r"设切点为 $(x_0,f(x_0))$，先求 $f'(x_0)$ 得切线斜率 $k$，再代入点斜式 $y-f(x_0)=f'(x_0)(x-x_0)$。若题目只说「过点 $P$ 作切线」，$P$ 未必是切点，需设切点 $(t,f(t))$ 用斜率相等列方程解出 $t$。",
     "人教A版选择性必修第二册第5章5.1.2"),
    ("选择性必修第二册·第2章", "E", "是", "导数正负与单调递增是充分条件还是必要条件",
     r"在某区间内 $f'(x)>0$ 能推出 $f(x)$ 严格递增，是充分条件；但递增不要求处处 $f'(x)>0$，例如 $y=x^3$ 在 $\mathbb{R}$ 上递增而 $f'(0)=0$，所以 $f'(x)\geqslant 0$ 才是必要条件。解题时不要把「$f'(x)>0$」当成单调递增的等价条件。",
     "人教A版选择性必修第二册第5章5.3.1"),
    ("选择性必修第二册·第2章", "M", "分步提示", "图形技术怎么辅助研究导数和函数性质",
     r"教材「信息技术应用」：在同一坐标系中画出 $y=f(x)$ 与 $y=f'(x)$，由 $f'(x)$ 的零点定位可能的极值点，由 $f'(x)$ 的正负区间读出单调区间；把切点附近不断放大，可以直观看到曲线越来越接近切线，即「以直代曲」。",
     "人教A版选择性必修第二册第5章信息技术应用"),
]

def main():
    shutil.copy2(KB, os.path.join(BASE, "kb.backup-before-clean.json"))
    shutil.copy2(QUIZ, os.path.join(BASE, "quiz.backup-before-clean.json"))
    kb = json.load(open(KB, encoding="utf-8"))
    quiz = json.load(open(QUIZ, encoding="utf-8"))

    # 1) 删除超纲
    removed = collections.Counter()
    kept = []
    for x in kb:
        hit = None
        for name, pred in OUTDATED.items():
            if pred(x):
                hit = name
                break
        if hit:
            removed[hit] += 1
        else:
            kept.append(x)

    # 2) 错位归位
    relocated = collections.Counter()
    for x in kept:
        for name, (pred, new_cid, new_src) in RELOCATE.items():
            if pred(x):
                x["cid"] = new_cid
                x["src"] = new_src
                relocated[name] += 1
                break

    # 3) 补选必二教材缺口（避免重复）
    existing = set((x["cid"], x["q"].replace(" ", "").replace("$", "")) for x in kept)
    added = 0
    for cid, typ, direct, q, a, src in G2S2_ADD:
        key = (cid, q.replace(" ", "").replace("$", ""))
        if key in existing:
            continue
        kept.append({"cid": cid, "type": typ, "direct": direct, "q": q, "a": a, "src": src})
        existing.add(key)
        added += 1

    # 4) cid 全量重映射（知识点 + 题库）
    for x in kept:
        before = x["cid"]
        x["cid"] = CID_MAP.get(before, before)
        if before in CID_MAP and x.get("src", "").startswith("人教A版"):
            pass  # src 本来就是中文课本名，保持一致
    for x in quiz:
        before = x.get("cid", "")
        if before in CID_MAP:
            x["cid"] = CID_MAP[before]

    json.dump(kept, open(KB, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(quiz, open(QUIZ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("removed outdated:", dict(removed), "total", sum(removed.values()))
    print("relocated:", dict(relocated), "total", sum(relocated.values()))
    print("added from g2s2 textbook:", added)
    print("kb final:", len(kept), "quiz final:", len(quiz))
    print("kb cid distinct:", len(set(x["cid"] for x in kept)))
    for cid, n in sorted(collections.Counter(x["cid"] for x in kept).items()):
        print(" ", cid, n)

if __name__ == "__main__":
    main()
