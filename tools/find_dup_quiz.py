# -*- coding: utf-8 -*-
"""全面扫描题库重复题：精确、归一化、近似、跨章、选项冲突。"""
import json, re, collections, difflib, sys, unicodedata

SRC = 'math-backend/data/quiz.json'
Q = json.load(open(SRC, encoding='utf-8'))

def latex_to_text(s):
    """把 LaTeX 还原成便于比对的纯文本"""
    s = s or ''
    s = s.replace('\\left', '').replace('\\right', '').replace('\\quad', ' ').replace('\\qquad', ' ')
    # \frac{a}{b} -> (a/b)
    for _ in range(4):
        s = re.sub(r'\\d?frac\{([^{}]*)\}\{([^{}]*)\}', r'(\1/\2)', s)
    s = re.sub(r'\\sqrt\{([^{}]*)\}', r'sqrt(\1)', s)
    s = re.sub(r'\\text\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\mathrm\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\mathbb\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\mathbf\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\[a-zA-Z]+', lambda m: {'oplus':'⊕','cap':'∩','cup':'∪','in':'∈','notin':'∉',
        'N':'N','R':'R','Z':'Z','Q':'Q','times':'×','cdot':'·','leq':'≤','geq':'≥',
        'neq':'≠','pm':'±','circ':'°','alpha':'α','beta':'β','gamma':'γ','pi':'π',
        'theta':'θ','omega':'ω','sum':'∑','int':'∫','infty':'∞','angle':'∠','triangle':'△',
        'perp':'⊥','parallel':'∥','Rightarrow':'⇒','rightarrow':'→','therefore':'∴',
        'because':'∵','sim':'∽','cong':'≌','le':'≤','ge':'≥','mid':'|','%':'%'}.get(m.group(0)[1:], ''), s)
    s = s.replace('$', '').replace('\\', '')
    s = s.replace('{', '').replace('}', '')
    return s

def norm(s, keep_latex=False):
    if keep_latex:
        s = s or ''
    else:
        s = latex_to_text(s)
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[，,。．.；;：:？?q？（）()\[\]【】"\'“”‘’|｜]', '', s)
    s = s.replace('−', '-').replace('–', '-').replace('—', '-')
    return s.lower()

# 给每题做标准键
for i, x in enumerate(Q):
    x['_i'] = i
    x['_q'] = norm(x.get('q_latex') or x.get('q', '')) or norm(x.get('q', ''))
    x['_q_raw'] = norm(x.get('q', ''))
    x['_opts'] = [norm(o) for o in (x.get('opts') or [])]
    x['_why'] = norm(x.get('why_latex') or x.get('why', ''))

groups = collections.defaultdict(list)
for x in Q:
    groups[x['_q']].append(x)

exact = {k: v for k, v in groups.items() if len(v) > 1}
print('=== 完全/归一化重复组 ===', len(exact), '多余条目', sum(len(v)-1 for v in exact.values()))
for k, v in sorted(exact.items(), key=lambda kv: -len(kv[1])):
    print('---', len(v), '条 |', v[0].get('q', '')[:80].replace('\n', ' '))
    for x in v:
        print('  #%-4d %-22s %-6s ans=%s latex=%s opts=%s' % (
            x['_i'], x.get('cid', ''), x.get('level', ''), x.get('ans'),
            bool(x.get('q_latex')), [o[:18] for o in x['_opts']]))

# 近似重复：按题干前 24 字或 3-gram 分桶，避免 O(n^2)
print('\n=== 近似重复候选（相似度 >= 0.90，且未在上面精确组）===')
keys = list(groups.keys())
def shingles(s, n=8):
    return set(s[i:i+n] for i in range(0, max(0, len(s)-n+1)))
inv = collections.defaultdict(list)
for k in keys:
    for sh in shingles(k):
        inv[sh].append(k)
seen = set()
near = []
for k in keys:
    cand = collections.Counter()
    for sh in shingles(k):
        for k2 in inv[sh]:
            if k2 != k: cand[k2] += 1
    for k2, c in cand.items():
        pair = tuple(sorted((k, k2)))
        if pair in seen: continue
        seen.add(pair)
        r = difflib.SequenceMatcher(None, k, k2).ratio()
        if r >= 0.90:
            near.append((r, groups[k][0], groups[k2][0]))
for r, a, b in sorted(near, key=lambda t: -t[0]):
    print('%.3f  #%-4d %-20s | #%-4d %-20s' % (r, a['_i'], a.get('cid',''), b['_i'], b.get('cid','')))
    print('   A:', a.get('q','')[:110].replace('\n',' '))
    print('   B:', b.get('q','')[:110].replace('\n',' '))
print('\nnear pairs', len(near))

# 选项冲突统计
conf = [v for v in exact.values() if len({tuple(x['_opts']) for x in v}) > 1 or len({x.get('ans') for x in v}) > 1]
print('\n=== 同题干但选项/答案不一致的组 ===', len(conf))
for v in conf:
    print(' ', [x['_i'] for x in v], v[0].get('q','')[:70].replace('\n',' '))
