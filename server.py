# -*- coding: utf-8 -*-
"""高中数学学伴后端。仅用 Python 标准库。

启动：python server.py   然后打开 http://127.0.0.1:8765/math-companion.html
数据：data/kb.json（知识点）、data/quiz.json（题目），均由 ima 知识库内容整理。
"""
import datetime
import json
import math
import os
import re
import secrets
import sys
import threading
import time
import urllib.request
import zlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE                             # 前端页面与本服务同源，线上用相对路径 /api 即可
DATA = os.path.join(HERE, "data")
sys.path.insert(0, os.path.join(HERE, "tools"))
try:
    from latex_util import latex_to_text, safe_truncate  # noqa: E402
except ImportError:
    # 精简部署（如 Pages 仓库）可能不带 tools/，这里给出可用兜底，保证服务能启动
    _SYM = {
        "geq": "≥", "geqslant": "≥", "leq": "≤", "leqslant": "≤",
        "neq": "≠", "times": "×", "cdot": "·", "div": "÷", "pm": "±",
        "infty": "∞", "pi": "π", "in": "∈", "notin": "∉",
        "subset": "⊂", "supset": "⊃", "cup": "∪", "cap": "∩",
        "alpha": "α", "beta": "β", "gamma": "γ", "theta": "θ", "lambda": "λ",
        "Rightarrow": "⇒", "rightarrow": "→", "to": "→", "sqrt": "√",
    }

    def latex_to_text(s):
        t = re.sub(r"\\([A-Za-z]+)", lambda m: _SYM.get(m.group(1), ""), str(s or ""))
        return t.replace("{", "").replace("}", "").replace("$", "").replace("^", "^").strip()

    def safe_truncate(s, n):
        t = str(s or "")
        return t if len(t) <= n else t[:n].rstrip() + "…"
KB_FILE = os.path.join(DATA, "kb.json")
QUIZ_FILE = os.path.join(DATA, "quiz.json")
TOKEN_FILE = os.path.join(DATA, "admin_token.txt")
PORT = int(os.environ.get("PORT", "8765"))
HOST = os.environ.get("HOST", "0.0.0.0")
KB_TYPES = {"C", "M", "E"}
LEVELS = {"基础", "提高"}
WRITE_LOCK = threading.Lock()

# ===== 每日一题：联网高考真题（GaoKao-Bench 开源数据集，hf-mirror 镜像） =====
GAOKAO_CACHE = os.path.join(DATA, "gaokao_mcq.json")
GAOKAO_META = os.path.join(DATA, "gaokao_mcq.meta.json")
GAOKAO_URLS = [
    "https://hf-mirror.com/datasets/RUCAIBox/gaokao-bench/resolve/main/test/2010-2022_Math_I_MCQs.jsonl",
    "https://hf-mirror.com/datasets/RUCAIBox/gaokao-bench/resolve/main/test/2010-2022_Math_II_MCQs.jsonl",
]
GAOKAO_SOURCE_PAGE = "https://huggingface.co/datasets/RUCAIBox/gaokao-bench"
GAOKAO_LOCK = threading.Lock()
GAOKAO_MEM = {"loaded": False, "items": [], "meta": {}}
GAOKAO_OPTMARK = re.compile(r"(?:^|(?<=[\s\n]))([A-D])[.．、]\s*")


def _fix_gk_text(t):
    # 数据集里有极少数 \bar 被 JSON 解成退格符的脏数据
    return (t or "").replace("\x08", "\\b").replace("\x0c", "\\f")


def _parse_gk_question(text):
    """把原始题干拆成 stem + A/B/C/D 选项。找不到连续 ABCD 时返回 None。"""
    text = _fix_gk_text(text)
    marks = [(m.group(1), m.start(), m.end()) for m in GAOKAO_OPTMARK.finditer(text)]
    seq = None
    for i, (ch, st, en) in enumerate(marks):
        if ch != "A":
            continue
        cur = [i]
        want = "B"
        for j in range(i + 1, len(marks)):
            if marks[j][0] == want:
                cur.append(j)
                want = chr(ord(want) + 1)
                if want > "D":
                    break
        if want > "D":
            seq = cur
            break
    if not seq:
        return None
    stem = text[:marks[seq[0]][1]].strip()
    opts = []
    for k in range(4):
        a = marks[seq[k]][2]
        b = marks[seq[k + 1]][1] if k < 3 else len(text)
        opts.append(text[a:b].strip())
    m = re.match(r"^\s*(\d{1,3})\s*[.．、]\s*", stem)
    num = int(m.group(1)) if m else None
    stem = re.sub(r"^\s*\d{1,3}\s*[.．、]\s*", "", stem, count=1)
    stem = re.sub(r"^\s*[（(][^）)\n]{0,20}分[^）)\n]*[）)]\s*", "", stem, count=1)
    return stem.strip(), opts, num


def normalize_gaokao(rows):
    out, seen = [], set()
    for r in rows:
        try:
            parsed = _parse_gk_question(r.get("question", ""))
            if not parsed:
                continue
            stem, opts, num = parsed
            if len(opts) != 4 or any(not o for o in opts):
                continue
            if any(k in stem for k in ("如图", "下图", "图中", "图所示")):
                continue
            ans_raw = r.get("answer") or []
            if isinstance(ans_raw, str):
                ans_raw = [ans_raw]
            ans = [ord(str(a).strip().upper()) - 65 for a in ans_raw if str(a).strip()]
            if not ans or any(a < 0 or a >= 4 for a in ans):
                continue
            ans = sorted(set(ans))
            if len(ans) == 1:
                ans = ans[0]
            qplain = latex_to_text(stem).strip()
            optsplain = [latex_to_text(o).strip() for o in opts]
            if not qplain or any(not o for o in optsplain):
                continue
            analysis = _fix_gk_text(str(r.get("analysis", "") or ""))
            why_raw = safe_truncate(analysis.strip(), 900)
            whyplain = latex_to_text(why_raw).strip()
            if len(whyplain) > 500:
                whyplain = whyplain[:500].rstrip() + "…"
            year = str(r.get("year", "") or "")
            paper = str(r.get("category", "") or "").strip("（）() ")
            num = num or (int(r.get("index", 0) or 0) + 1)
            src = (f"{year}年{paper}数学 第{num}题" if paper else f"{year}年高考数学 第{num}题")
            key = re.sub(r"\s+", "", stem)[:90]
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "q": qplain, "opts": optsplain, "ans": ans, "why": whyplain,
                "q_latex": stem, "opts_latex": opts, "why_latex": why_raw,
                "cid": "gaokao", "level": "真题", "src": src,
                "year": year, "paper": paper, "number": num, "doc": "gaokao-bench",
            })
        except Exception:
            continue
    return out


def _fetch_gaokao_rows():
    rows = []
    for url in GAOKAO_URLS:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            text = resp.read().decode("utf-8", "replace")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def _load_gaokao_cache():
    if GAOKAO_MEM["loaded"]:
        return GAOKAO_MEM["items"], GAOKAO_MEM["meta"]
    items, meta = [], {}
    try:
        if os.path.exists(GAOKAO_CACHE):
            items = load(GAOKAO_CACHE)
        if os.path.exists(GAOKAO_META):
            meta = load(GAOKAO_META)
    except Exception:
        items, meta = [], {}
    GAOKAO_MEM.update(loaded=True, items=items, meta=meta)
    return items, meta


def get_gaokao_daily(date_str, refresh=False, count=5):
    """联网刷新（每天最多成功拉一次；失败时静默回退本地缓存），按日期稳定出一组题。"""
    today = date_str or datetime.date.today().isoformat()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", today):
        today = datetime.date.today().isoformat()
    with GAOKAO_LOCK:
        items, meta = _load_gaokao_cache()
        now = time.time()
        need = bool(refresh) or not items or (
            meta.get("date") != today and now - float(meta.get("last_try_ts") or 0) > 900
        )
        if need:
            try:
                new = normalize_gaokao(_fetch_gaokao_rows())
                if len(new) >= 20:
                    dump(GAOKAO_CACHE, new)
                    meta = {
                        "date": today,
                        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "last_try_ts": now,
                        "online": True,
                        "count": len(new),
                        "source": "GaoKao-Bench（RUCAIBox）",
                        "source_url": GAOKAO_SOURCE_PAGE,
                    }
                    dump(GAOKAO_META, meta)
                    GAOKAO_MEM["items"], GAOKAO_MEM["meta"] = new, meta
                    items = new
                else:
                    meta = dict(meta)
                    meta.update(last_try_ts=now, online=False, error="远端没有取到题目")
                    dump(GAOKAO_META, meta)
                    GAOKAO_MEM["meta"] = meta
            except Exception as e:
                meta = dict(meta)
                meta.update(last_try_ts=now, online=False, error=str(e)[:200])
                dump(GAOKAO_META, meta)
                GAOKAO_MEM["meta"] = meta
        if not items:
            return [], 0, meta
        n = len(items)
        try:
            count = int(count)
        except Exception:
            count = 5
        count = max(1, min(count, n, 50))
        start = zlib.crc32(today.encode("utf-8")) % n
        step = 17
        while math.gcd(step, n) != 1:
            step += 1
        chosen, seen, cur = [], set(), start
        while len(chosen) < count and len(seen) < n:
            if cur not in seen:
                seen.add(cur)
                chosen.append(cur)
            cur = (cur + step) % n
        info = dict(meta)
        info["count"] = n
        info["date"] = today
        info["dailyCount"] = len(chosen)
        return [items[i] for i in chosen], start, info


def admin_token():
    """写操作令牌。首次启动生成并落盘；线上部署后必须带上才能改数据。"""
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            t = f.read().strip()
        if t:
            return t
    t = secrets.token_urlsafe(18)
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(t)
    return t


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(path, items):
    tmp = "%s.%s.tmp" % (path, secrets.token_hex(4))
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def valid_kb(it):
    return (isinstance(it, dict) and isinstance(it.get("q"), str)
            and isinstance(it.get("a"), str) and isinstance(it.get("src"), str)
            and it.get("type") in KB_TYPES and it.get("direct") in ("是", "否"))


def valid_quiz(it):
    if not isinstance(it, dict) or not isinstance(it.get("q"), str):
        return False
    if not isinstance(it.get("opts"), list) or len(it["opts"]) < 2:
        return False
    if not all(isinstance(o, str) and o for o in it["opts"]):
        return False
    ans = it.get("ans")
    if isinstance(ans, list):
        return (bool(ans) and all(isinstance(a, int) and 0 <= a < len(it["opts"]) for a in ans)
                and it.get("level") in LEVELS)
    return isinstance(ans, int) and 0 <= ans < len(it["opts"]) and it.get("level") in LEVELS


def merge(existing, items, validator, key):
    """按题干去重后追加，返回(新列表, 新增数, 无效数)。"""
    seen = {key(x) for x in existing}
    out = list(existing)
    added = bad = 0
    for it in items:
        if not validator(it):
            bad += 1
            continue
        if key(it) in seen:
            continue
        seen.add(key(it))
        out.append(it)
        added += 1
    return out, added, bad


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _cors(self):
        # 跨域头只在 end_headers 里发一次；重复发送会被浏览器拒绝
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def end_headers(self):
        self._cors()
        path = urlparse(self.path).path
        if path.startswith("/api/") or path.endswith(".html") or path in ("/", ""):
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        data = json.loads(raw.decode("utf-8")) if raw else {}
        return data if isinstance(data, dict) else {}

    def do_GET(self):
        u = urlparse(self.path)
        p = parse_qs(u.query)
        # 根路径直接返回学伴页面
        if u.path in ("/", ""):
            self.path = "/math-companion.html"
            u = urlparse(self.path)
        # 管理令牌与批次中间文件不外泄
        if "admin_token" in u.path or u.path.endswith(("_answer_new.js", "_test_snippet.html")):
            return self._send(404, {"ok": False, "error": "not found"})
        if u.path == "/api/health":
            kb, quiz = load(KB_FILE), load(QUIZ_FILE)
            return self._send(200, {"ok": True, "kb": len(kb), "quiz": len(quiz),
                                    "source": "ima 知识库「人教版高中数学资料」"})
        if u.path == "/api/kb":
            kw = (p.get("q") or [""])[0].strip()
            typ = (p.get("type") or [""])[0]
            cid = (p.get("cid") or [""])[0]
            items = [x for x in load(KB_FILE)
                     if (not typ or x["type"] == typ)
                     and (not cid or x.get("cid") == cid)
                     and (not kw or kw in x["q"] or kw in x["a"])]
            return self._send(200, items)
        if u.path == "/api/gaokao/daily":
            date_str = (p.get("date") or [""])[0]
            refresh = bool((p.get("refresh") or [""])[0])
            count = (p.get("count") or ["5"])[0]
            try:
                qs, idx, meta = get_gaokao_daily(date_str, refresh, count)
            except Exception as e:
                return self._send(200, {"ok": False, "error": str(e)})
            if not qs:
                return self._send(200, {"ok": False, "error": "暂时没有取到高考真题，请稍后重试"})
            return self._send(200, {"ok": True, "question": qs[0], "questions": qs,
                                    "total": len(load(GAOKAO_CACHE)), "index": idx, "meta": meta})
        if u.path == "/api/quiz":
            items = load(QUIZ_FILE)
            cid = (p.get("cid") or [""])[0]
            lv = (p.get("level") or [""])[0]
            if cid:
                items = [x for x in items if x.get("cid") == cid]
            if lv:
                items = [x for x in items if x.get("level") == lv]
            return self._send(200, {"items": items, "total": len(items)})
        return super().do_GET()

    def do_POST(self):
        u = urlparse(self.path)
        # 写操作必须带管理令牌，避免公网部署后被人清空数据
        if self.headers.get("X-Admin-Token") != admin_token():
            return self._send(401, {"ok": False, "error": "缺少或错误的 X-Admin-Token"})
        with WRITE_LOCK:
            try:
                if u.path == "/api/kb/import":
                    return self._import(KB_FILE, valid_kb, lambda x: x["q"].strip())
                if u.path == "/api/quiz/import":
                    return self._import(QUIZ_FILE, valid_quiz, lambda x: x["q"].strip())
                if u.path in ("/api/kb/clear", "/api/quiz/clear"):
                    path = KB_FILE if "kb" in u.path else QUIZ_FILE
                    dump(path, [])
                    return self._send(200, {"ok": True, "total": 0})
                self._send(404, {"ok": False, "error": "not found"})
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)})

    def _import(self, path, validator, key):
        items = self._body().get("items")
        if not isinstance(items, list):
            return self._send(400, {"ok": False, "error": "items 必须是数组"})
        out, added, bad = merge(load(path), items, validator, key)
        dump(path, out)
        return self._send(200, {"ok": True, "added": added, "invalid": bad, "total": len(out)})


if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    tok = admin_token()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("数学学伴后端已启动：http://%s:%d/math-companion.html" % (HOST, PORT), flush=True)
    print("管理令牌（写入知识库/题库时需要）：%s" % tok, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
