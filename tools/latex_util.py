# -*- coding: utf-8 -*-
"""把提取到的 LaTeX 转成浏览器可直接阅读的纯文本。不做公式求值，只做符号替换。"""
import re

# 顺序很重要：先长后短
UNICODE = [
    (r"\\geqslant", "≥"), (r"\\leqslant", "≤"),
    (r"\\geq(?![a-zA-Z])", "≥"), (r"\\leq(?![a-zA-Z])", "≤"),
    (r"\\ge(?![a-zA-Z])", "≥"), (r"\\le(?![a-zA-Z])", "≤"),
    (r"\\neq(?![a-zA-Z])", "≠"), (r"\\ne(?![a-zA-Z])", "≠"),
    (r"\\times", "×"), (r"\\cdot", "·"), (r"\\div", "÷"),
    (r"\\pm", "±"), (r"\\mp", "∓"),
    (r"\\infty", "∞"), (r"\\pi", "π"),
    (r"\\because", "∵"), (r"\\therefore", "∴"),
    (r"\\forall", "∀"), (r"\\exists", "∃"), (r"\\nexists", "∄"),
    (r"\\Leftrightarrow", "⟺"), (r"\\Leftarrow", "⇐"),
    (r"\\Rightarrow", "⇒"), (r"\\leftrightarrow", "↔"),
    (r"\\rightarrow", "→"), (r"\\leftarrow", "←"),
    (r"\\to(?![a-zA-Z])", "→"),
    (r"\\subsetneqq", "⫋"), (r"\\supsetneqq", "⫌"),
    (r"\\subseteq", "⊆"), (r"\\supseteq", "⊇"),
    (r"\\varsubsetneq", "⊊"), (r"\\subsetneq", "⊊"),
    (r"\\varsupsetneq", "⊋"), (r"\\supsetneq", "⊋"),
    (r"\\subset", "⊂"), (r"\\supset", "⊃"),
    (r"\\cup", "∪"), (r"\\cap", "∩"),
    (r"\\in(?![a-zA-Z])", "∈"), (r"\\notin(?![a-zA-Z])", "∉"),
    (r"\\varnothing", "∅"), (r"\\emptyset", "∅"),
    (r"\\angle", "∠"), (r"\\triangle", "△"),
    (r"\\alpha", "α"), (r"\\beta", "β"), (r"\\gamma", "γ"),
    (r"\\theta", "θ"), (r"\\lambda", "λ"), (r"\\mu", "μ"),
    (r"\\rho", "ρ"), (r"\\sigma", "σ"), (r"\\tau", "τ"),
    (r"\\varphi", "φ"), (r"\\phi", "φ"), (r"\\omega", "ω"),
    (r"\\Delta", "Δ"), (r"\\Omega", "Ω"),
    (r"\\mid", "|"), (r"\\vert", "|"), (r"\\lvert", "|"), (r"\\rvert", "|"),
    (r"\\lVert", "‖"), (r"\\rVert", "‖"),
    (r"\\sim", "∼"), (r"\\approx", "≈"), (r"\\equiv", "≡"),
    (r"\\cdots", "⋯"), (r"\\ldots", "…"), (r"\\dots(?![a-zA-Z])", "…"),
    (r"\\degree", "°"), (r"\\prime", "′"),
    (r"\\blacksquare", "■"), (r"\\square", "□"),
    (r"\\circ(?![a-zA-Z])", "∘"),
    (r"\\not(?![a-zA-Z])", "¬"),
]


def _frac(m):
    a, b = m.group(1), m.group(2)
    a = a.strip().strip("{}")
    b = b.strip().strip("{}")
    return "(%s)/(%s)" % (a, b)


def latex_to_text(s):
    if not s:
        return ""
    s = s.replace("\r", "")

    # 花括号转义（集合/区间记号）：用占位符保护，最后还原
    s = s.replace("\\{", "\x01").replace("\\}", "\x02")

    # 去掉美元符号界符（保留内容）
    s = s.replace("\\(", "").replace("\\)", "")
    s = s.replace("\\[", "").replace("\\]", "")
    s = s.replace("$$", "").replace("$", "")

    # 分段函数：展开为文字（简化）
    s = re.sub(r"\\begin\{cases\}(.*?)\\end\{cases\}", lambda m: m.group(1).replace("&", "，"), s, flags=re.S)
    s = re.sub(r"\\begin\{aligned\}(.*?)\\end\{aligned\}", lambda m: m.group(1).replace("&", " "), s, flags=re.S)
    s = re.sub(r"\\begin\{array\}[^}]*\}(.*?)\\end\{array\}", lambda m: m.group(1).replace("&", " "), s, flags=re.S)
    s = re.sub(r"\\begin\{[^}]+\}|\\end\{[^}]+\}", "", s)

    # 根号先转（否则嵌套在分数里时 frac 的花括号正则匹配失败）
    s = re.sub(r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]{1,40})\}", lambda m: "^(1/%s)√(%s)" % (m.group(1), m.group(2)), s)
    s = re.sub(r"\\sqrt\s*\{([^{}]{1,60})\}", lambda m: "√(%s)" % m.group(1), s)
    # 分数：迭代 3 次，由内向外展开嵌套
    for _ in range(3):
        prev = s
        s = re.sub(r"\\d?frac\s*\{([^{}]{1,60})\}\s*\{([^{}]{1,60})\}", _frac, s)
        if s == prev:
            break
    # 上标下标
    s = re.sub(r"\^\{([^{}]{1,20})\}", lambda m: "^" + m.group(1), s)
    s = re.sub(r"_\{([^{}]{1,20})\}", lambda m: "_" + m.group(1), s)
    # 向量/上横线：取内容（纯文本无法表示箭头）
    s = re.sub(r"\\(?:overrightarrow|overline|vec)\s*\{([^{}]{1,30})\}", lambda m: m.group(1), s)
    # text/mathrm/mathbb 取内容
    s = re.sub(r"\\(?:text|mathrm|mathbb|mathbf|operatorname|boldsymbol|rm)\s*\{([^{}]{1,40})\}", lambda m: m.group(1), s)

    for pat, rep in UNICODE:
        s = re.sub(pat, rep, s)

    # 定界与间距
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.replace("\\!", "").replace("\\,", " ").replace("\\;", " ").replace("\\:", " ").replace("\\quad", " ").replace("\\qquad", "  ")
    s = s.replace("\\%", "%").replace("\\&", "&").replace("\\_", "_").replace("\\#", "#")
    s = s.replace("\\ ", " ").replace("\\\\", " ")

    # 剩余未知命令：去掉反斜杠但保留名称（sin/log/max 等函数名）
    s = re.sub(r"\\([a-zA-Z]+)", lambda m: m.group(1), s)
    # 普通花括号：直接去掉（保留内容）
    s = re.sub(r"\{([^{}]{1,30})\}", lambda m: m.group(1), s)
    s = s.replace("{", "").replace("}", "")
    # 还原集合/区间记号花括号
    s = s.replace("\x01", "{").replace("\x02", "}")

    # 合并空白
    s = re.sub(r"[ \t　]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def has_broken_latex(s):
    """返回 True 表示公式残缺，应剔除。"""
    if not s:
        return False
    if s.count("$") % 2:
        return True
    # 花括号不配对（转义的除外）
    if s.count("{") != s.count("}"):
        return True
    # 分数/根号没写完整
    if re.search(r"\\(?:d?frac|sqrt)\s*(?!\{|\[)", s):
        return True
    return False


def fix_ocr_latex(s):
    """修正 PDF OCR 产生的固定畸形 LaTeX 命令。"""
    if not s:
        return s
    # \ddot{U} / \dot{U} 是真包含符号 ⫋ 的 OCR 乱码
    s = re.sub(r"\\d?dot\s*\{?\s*U\s*\}?", r"\\subsetneqq ", s)
    return s


def clip_plain(s, maxlen=1200):
    """纯文本解析截断：落在句末，不加省略号残片。"""
    if not s or len(s) <= maxlen:
        return s or ""
    cut = s[:maxlen]
    for i in range(len(cut) - 1, max(0, len(cut) - 200), -1):
        if cut[i] in "。；;":
            return cut[:i + 1]
    return cut


def safe_truncate(s, maxlen):
    """按长度截断 LaTeX，尽量落在标点且不破坏 $ / {} 配对。"""
    if not s or len(s) <= maxlen:
        return s or ""
    cut = s[:maxlen]
    for i in range(len(cut) - 1, max(0, len(cut) - 200), -1):
        if cut[i] in "。；;，,":
            cand = cut[:i + 1]
            if not has_broken_latex(cand):
                return cand
    # 找不到合适标点：退到最后一个配对安全的位置（宁短勿破）
    for i in range(len(cut), max(0, maxlen - 600) - 1, -1):
        cand = cut[:i].rstrip()
        if not cand:
            break
        if cand[-1] in "\\$^{(":
            continue
        if not has_broken_latex(cand):
            return cand
    return ""


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


_TEXT_WRAP_RE = re.compile(r"\\(?:text|mbox|textrm|textbf|operatorname)\s*\{[^{}]*\}")


def _first_bad_cjk(content):
    """返回公式串里第一处不在 \\text{} 内的中文字符位置；没有返回 -1。"""
    masked = list(content)
    for m in _TEXT_WRAP_RE.finditer(content):
        for k in range(m.start(), m.end()):
            masked[k] = " "
    for idx, ch in enumerate(masked):
        if "\u4e00" <= ch <= "\u9fff":
            return idx
    return -1


def repair_latex_math(s):
    """修复 PDF 转换常见的定界符畸变：
    1) 解析开头残留 \\text{【解析】} 的 '}'；
    2) 公式漏了右定界符、把后面的中文正文吞进公式 -> 在中文前补上右定界符；
    3) 空公式/无法配对的孤立定界符 -> 删掉。
    """
    if not s:
        return s
    t = s.lstrip()
    if t.startswith("}"):
        s = "$$" + t[1:].lstrip()
    for _ in range(40):
        i, n, changed = 0, len(s), False
        while i < n:
            c = s[i]
            if c == "\\":
                i += 2
                continue
            if c == "$":
                delim = "$$" if s.startswith("$$", i) else "$"
                j = i + len(delim)
                end = -1
                while j < n:
                    if s[j] == "\\":
                        j += 2
                        continue
                    if s.startswith(delim, j):
                        end = j
                        break
                    j += 1
                content = s[i + len(delim):end] if end >= 0 else s[i + len(delim):]
                tail_after = s[end:] if end >= 0 else ""
                k = _first_bad_cjk(content)
                if k >= 0:
                    head = content[:k].strip(" \t\n,，;；、")
                    rest = content[k:].lstrip()
                    if head and head.count("{") == head.count("}"):
                        s = s[:i] + delim + head + delim + " " + rest + tail_after
                    else:
                        s = s[:i] + rest + tail_after
                    changed = True
                    break
                if end < 0:
                    # 未闭合且无中文：整段当正文，删掉这个孤立定界符
                    s = s[:i] + s[i + len(delim):]
                    changed = True
                    break
                i = end + len(delim)
            else:
                i += 1
        if not changed:
            break
    return s


def check_math_pairing(s):
    """$ / $$ 成对且花括号配对返回 True。"""
    if not s:
        return False
    i, n, depth = 0, len(s), 0
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth < 0:
                return False
        i += 1
    if depth != 0:
        return False
    i = 0
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "$":
            delim = "$$" if s.startswith("$$", i) else "$"
            j = i + len(delim)
            end = -1
            while j < n:
                if s[j] == "\\":
                    j += 2
                    continue
                if s.startswith(delim, j):
                    end = j
                    break
                j += 1
            if end < 0:
                return False
            i = end + len(delim)
        else:
            i += 1
    return True


def _outside_text(s):
    """按与 check_math_pairing 相同的扫描规则，返回公式以外的正文。"""
    parts, i, n, last = [], 0, len(s), 0
    while i < n:
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == "$":
            delim = "$$" if s.startswith("$$", i) else "$"
            j = i + len(delim)
            end = -1
            while j < n:
                if s[j] == "\\":
                    j += 2
                    continue
                if s.startswith(delim, j):
                    end = j
                    break
                j += 1
            if end < 0:
                break
            parts.append(s[last:i])
            last = end + len(delim)
            i = last
        else:
            i += 1
    parts.append(s[last:])
    return " ".join(parts)


def latex_field_ok(s):
    """字段可安全交给前端 KaTeX：定界符/花括号配对，公式外无裸 LaTeX 命令。"""
    if not s or not check_math_pairing(s):
        return False
    outside = _outside_text(s)
    if re.search(r"\\[A-Za-z]{2,}", outside):
        return False
    return True


def extract_latex_spans(s):
    """返回文本中的 LaTeX 公式片段（不含 $ 界符），用于 KaTeX 渲染。"""
    if not s:
        return []
    out = []
    # $...$ 行内公式
    for m in re.finditer(r"\$([^$\n]{1,300})\$", s):
        out.append(m.group(1).strip())
    # $$...$$ 块公式
    for m in re.finditer(r"\$\$([^$]{1,500})\$\$", s, re.S):
        out.append(m.group(1).strip())
    return out


def to_katex_text(s):
    """把可读文本 + 公式片段转成 KaTeX 可渲染的 markdown 式文本。
    现有降级文本没有 LaTeX 源时返回原文；有源时用 $...$ 包裹。"""
    spans = extract_latex_spans(s)
    if not spans:
        return s
    return s
