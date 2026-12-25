# -*- coding: utf-8 -*-
"""去重后为「必修第一册·第1章」补足到 >=50 题，来源仍为 ima 资料。"""
import sys, os, glob, json, re, difflib, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_exam as e

def clean_head(s):
    s = s or ''
    s = re.sub(r'^[（(]?\d{1,4}[分.)、]?\s*', '', s)
    s = re.sub(r'^[（(]\s*\d{2,5}[-–]\d{2,5}[^)）]*[)）]\s*', '', s)
    s = re.sub(r'^[（(]\s*20\d{2}[^)）]*[)）]\s*', '', s)
    s = re.sub(r'^[（(]\s*\d{2,5}[^)）]*[)）]\s*', '', s)
    return s

def norm(s):
    s = e.latex_to_text(s or '')
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[，,。．.；;：:？?（）()\[\]【】"\'“”‘’|｜{}]', '', s)
    return s.replace('−', '-').lower()

SRC = 'math-backend/data/quiz.json'
Q = json.load(open(SRC, encoding='utf-8'))
CID = '必修第一册·第1章'
TARGET = 54

existing = [x for x in Q if x.get('cid') == CID]
print('当前本章题数', len(existing))

def key_of(s):
    return norm(clean_head(s))

existing_keys = [key_of(x.get('q_latex') or x.get('q', '')) for x in Q]

def bad(s):
    return (not s or '“”' in s or '$$' in s or '\\begin' in s
            or re.search(r'\bfrac\b|\bsqrt\b|\bleq\b|\bmid\b', s))

added = []
for f in sorted(glob.glob('math-backend/data/raw/sup_g1-1_*.md')):
    doc = os.path.basename(f)
    text = e.clean(open(f, encoding='utf-8').read())
    level = '提高' if '提高篇' in (text[:200] + doc) else '基础'
    for num, blk in e.split_blocks(text):
        r = e.extract_one(num, blk)
        if not r: continue
        q, opts, why = r['q'], r['opts'], r['why']
        if bad(q) or any(bad(o) for o in opts) or bad(why): continue
        if len(opts) != 4: continue
        ans = r['ans']
        if isinstance(ans, str):
            if ans not in 'ABCD': continue
            ans = 'ABCD'.index(ans)
        elif isinstance(ans, list):
            if not all(a in 'ABCD' for a in ans): continue
            ans = ['ABCD'.index(a) for a in ans]
        else:
            continue
        k = key_of(r.get('q_latex') or q)
        if not k or len(k) < 12: continue
        if any(k == ek or difflib.SequenceMatcher(None, k, ek).ratio() >= 0.90 for ek in existing_keys):
            continue
        item = {
            'q': q, 'opts': opts, 'ans': ans, 'why': why,
            'q_latex': r.get('q_latex', q), 'opts_latex': r.get('opts_latex', opts),
            'why_latex': r.get('why_latex', why),
            'cid': CID, 'level': level,
            'src': '人教A版必修第一册第1章综合测试卷·ima', 'doc': doc,
        }
        added.append(item)
        existing_keys.append(k)
        print('  +', doc, q[:70].replace('\n', ' '))
        if len(existing) + len(added) >= TARGET: break
    if len(existing) + len(added) >= TARGET: break

if added:
    Q.extend(added)
    with open(SRC, 'w', encoding='utf-8') as f:
        json.dump(Q, f, ensure_ascii=False, indent=2)
print('新增', len(added), '题；本章', len(existing) + len(added), '题；全库', len(Q), '题')
