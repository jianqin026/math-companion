# -*- coding: utf-8 -*-
"""把 ima 抓取的人教A版教材原文规范化并输出按节分组的知识点候选段落。"""
import re
import sys

SPECIAL = {
    "狓": "x", "狔": "y", "狕": "z", "狆": "p", "狇": "q", "狉": "r", "狋": "t",
    "狌": "u", "狏": "v", "狑": "w", "狀": "n", "狅": "o", "狊": "s", "狘": "|",
    "犪": "a", "犫": "b", "犮": "c", "犱": "d", "犲": "e", "犳": "f", "犵": "g",
    "犺": "h", "犻": "i", "犼": "j", "犽": "k", "犾": "l", "犿": "m",
    "犃": "A", "犅": "B", "犆": "C", "犇": "D", "犈": "E", "犉": "F", "犌": "G",
    "犎": "H", "犐": "I", "犑": "J", "犓": "K", "犔": "L", "犕": "M", "犖": "N",
    "犗": "O", "犘": "P", "犙": "Q", "犚": "R", "犛": "S", "犜": "T", "犝": "U",
    "犞": "V", "犠": "W", "犡": "X", "犢": "Y", "犣": "Z",
}
FULL = str.maketrans("０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
                     "ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ"
                     "＋－＝．＜＞／｜！？（）［］｛｝％℃",
                     "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                     "abcdefghijklmnopqrstuvwxyz"
                     "+-=.<>/|!?()[]{}%°")


def normalize(s):
    for k, v in SPECIAL.items():
        s = s.replace(k, v)
    return s.translate(FULL)


def clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def sections(text):
    """按 Markdown 标题切节，返回 [(标题, 正文), ...]"""
    lines = text.splitlines()
    out, title, buf = [], "", []
    for ln in lines:
        m = re.match(r"^#{1,4}\s*(.*)$", ln)
        if m and not re.match(r"^(第[一二三四五六七八九十]+章|[0-9]+\.\s*[0-9]+|[一二三四五六七八九十]、本章)", clean(m.group(1))):
            buf.append(ln)
        elif m:
            if title:
                out.append((title, "\n".join(buf)))
            title = clean(m.group(1))
            buf = []
        else:
            buf.append(ln)
    if title:
        out.append((title, "\n".join(buf)))
    return out


KEY = re.compile(r"叫做|称为|定义|定理|性质|公式|法则|充要|必要|充分|规定|一般地|归纳可得|因此|于是|等价|注意|满足|推广|运算律|判定|结论|特征|步骤|方法|即")
BAD = re.compile(r"^(例|练习|习题|复习参考题|思考|探究|观察|类比|信息技术|阅读与思考|探究与发现|文献阅读|数学探究|数学建模)|【答案】|^[0-9]+[\.．、]|图\s*[0-9]|[0-9]\.[0-9]-[0-9]|^\$|^\s*$")


def digest(path, cids):
    s = normalize(open(path, encoding="utf-8").read())
    secs = sections(s)
    return secs


if __name__ == "__main__":
    for path in sys.argv[1:]:
        secs = digest(path, None)
        print("=====", path, "=====")
        for title, body in secs:
            if not re.match(r"^(第[一二三四五六七八九十]+章|[0-9]+\.[0-9]+)", title):
                continue
            paras = [clean(p) for p in body.splitlines()]
            picked = []
            for p in paras:
                if len(p) < 26 or len(p) > 700:
                    continue
                if BAD.search(p[:60]) or "![" in p or "http" in p:
                    continue
                if KEY.search(p):
                    picked.append(p)
            print("###", title, "(", len(picked), ")")
            for p in picked[:18]:
                print(" -", p[:420])
