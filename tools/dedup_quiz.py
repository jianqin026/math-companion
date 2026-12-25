# -*- coding: utf-8 -*-
"""全面查重并去除 quiz.json 中重复题。
用法：python tools/dedup_quiz.py --report  仅报告
      python tools/dedup_quiz.py           执行去重（自动备份）
"""
import json, re, collections, difflib, unicodedata, sys, shutil, os

SRC = 'math-backend/data/quiz.json'
Q = json.load(open(SRC, encoding='utf-8'))

CMD = {
    'oplus':'⊕','otimes':'⊗','cap':'∩','cup':'∪','in':'∈','notin':'∉','subseteq':'⊆',
    'supseteq':'⊇','subset':'⊂','supset':'⊃','times':'×','cdot':'·','leq':'≤','geq':'≥',
    'le':'≤','ge':'≥','neq':'≠','pm':'±','circ':'°','alpha':'α','beta':'β','gamma':'γ',
    'pi':'π','theta':'θ','omega':'ω','sigma':'σ','xi':'ξ','mu':'μ','Delta':'Δ','delta':'δ',
    'sum':'∑','int':'∫','infty':'∞','angle':'∠','triangle':'△','perp':'⊥','parallel':'∥',
    'Rightarrow':'⇒','rightarrow':'→','to':'→','therefore':'∴','because':'∵','sim':'∼',
    'cong':'≌','mid':'|','approx':'≈','ldots':'…','cdots':'…','dots':'…','bar':'¯',
    'sqrt':'√','text':'','mathrm':'','mathbb':'','mathbf':'','left':'','right':'','quad':' ',
    'qquad':' ','dfrac':'frac','tfrac':'frac','frac':'frac','N':'N','R':'R','Z':'Z','Q':'Q',
    'exists':'∃','forall':'∀','neg':'¬','land':'∧','lor':'∨','emptyset':'∅','varnothing':'∅',
    'overline':'¯','vec':'','hat':'','ln':'ln','log':'log','lim':'lim','max':'max','min':'min',
}

def latex_to_text(s):
    s = s or ''
    for _ in range(5):
        s = re.sub(r'\\d?frac\{([^{}]*)\}\{([^{}]*)\}', r'(\1/\2)', s)
    s = re.sub(r'\\sqrt\{([^{}]*)\}', r'√(\1)', s)
    s = re.sub(r'\\(?:text|mathrm|mathbb|mathbf|overline)\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'\\[a-zA-Z]+', lambda m: CMD.get(m.group(0)[1:], ''), s)
    return s.replace('$', '').replace('\\', '')

OCR_CMD = [
    ('ldots','…'),('cdots','…'),('rightarrow','→'),('Rightarrow','⇒'),('approx','≈'),
    ('subseteq','⊆'),('supseteq','⊇'),('subset','⊂'),('supset','⊃'),('oplus','⊕'),
    ('otimes','⊗'),('infty','∞'),('leq','≤'),('geq','≥'),('mid','|'),('cdot','·'),
    ('times','×'),('sqrt','√'),('frac','/'),('therefore','∴'),('because','∵'),
    ('exists','∃'),('forall','∀'),('parallel','∥'),('perp','⊥'),('neq','≠'),
]
def norm(s, strip_bar=False):
    s = latex_to_text(s)
    for a, b in OCR_CMD:
        s = s.replace(a, b)
    s = re.sub(r'\bto\b', '→', s)
    s = re.sub(r'\bsim\b', '∼', s)
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'[，,。．.；;：:？?（）()\[\]【】"\'“”‘’|｜{}]', '', s)
    s = s.replace('−', '-').replace('–', '-').replace('—', '-')
    return s.lower()

def clean_head(s):
    """去掉题号、来源括号、分值等前缀，用于比对"""
    s = s or ''
    s = re.sub(r'^[（(]?\d{1,4}[分.)、]?\s*', '', s)
    s = re.sub(r'^[（(]\s*\d{2,5}[-–]\d{2,5}[^)）]*[)）]\s*', '', s)
    s = re.sub(r'^[（(]\s*20\d{2}[^)）]*[)）]\s*', '', s)
    s = re.sub(r'^[（(]\s*\d{2,5}[^)）]*[)）]\s*', '', s)
    s = re.sub(r'^(?:多选|单选|填空|解答)题?[（(][^)）]*[)）]\s*', '', s)
    return s

for i, x in enumerate(Q):
    x['_i'] = i
    x['_q'] = norm(clean_head(x.get('q_latex') or x.get('q', '')))
    x['_q2'] = norm(clean_head(x.get('q', '')))
    x['_opts'] = [norm(o) for o in (x.get('opts') or [])]
    x['_why'] = norm(x.get('why_latex') or x.get('why', ''))
    # 主比对键：优先 q_latex 还原，否则 q 还原
    x['_key'] = x['_q'] if x.get('q_latex') else x['_q2']

# --- 精确组 ---
groups = collections.defaultdict(list)
for x in Q:
    groups[x['_key']].append(x)
exact = [v for v in groups.values() if len(v) > 1]

# --- 近似组：用题干前 30 字倒排分桶 ---
def shingles(s, n=10):
    return set(s[k:k+n] for k in range(0, max(0, len(s)-n+1)))
inv = collections.defaultdict(list)
for k in groups:
    for sh in shingles(k): inv[sh].append(k)
seen = set()
pairs = []
for k in groups:
    cand = collections.Counter()
    for sh in shingles(k):
        for k2 in inv[sh]:
            if k2 != k: cand[k2] += 1
    for k2, c in cand.items():
        p = tuple(sorted((k, k2)))
        if p in seen: continue
        seen.add(p)
        a, b = groups[k][0], groups[k2][0]
        r = difflib.SequenceMatcher(None, k, k2).ratio()
        if r >= 0.85:
            pairs.append((r, a, b))

# 合并为连通块（并查集）
parent = {i: i for i in range(len(Q))}
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[rb] = ra

for v in exact:
    if len({tuple(x['_opts']) for x in v}) == 1 and len({json.dumps(x.get('ans'), sort_keys=True) for x in v}) == 1:
        for x in v[1:]: union(v[0]['_i'], x['_i'])

# 近似对：必须有选项+答案一致的强证据，或题干几乎完全一致(>=0.985)且答案一致
strong_pairs = []
similar_but_diff = []
def opts_equal(a, b):
    if not a['_opts'] or not b['_opts'] or len(a['_opts']) != len(b['_opts']): return False
    return all((x == y) or (x and y and (x in y or y in x)) for x, y in zip(a['_opts'], b['_opts']))
for r, a, b in pairs:
    same_opts = opts_equal(a, b)
    same_ans = (a.get('ans') == b.get('ans'))
    if (same_opts and same_ans) or (r >= 0.985 and same_ans):
        strong_pairs.append((r, a, b, same_opts))
        union(a['_i'], b['_i'])
    else:
        similar_but_diff.append((r, a, b))

print('相似但不同的题目对（保留）：', len(similar_but_diff))
for r, a, b in sorted(similar_but_diff, key=lambda t: -t[0]):
    print('  %.3f #%-4d vs #%-4d | %s' % (r, a['_i'], b['_i'], a.get('q','')[:60].replace('\n',' ')))

clusters = collections.defaultdict(list)
for x in Q: clusters[find(x['_i'])].append(x)
dups = [v for v in clusters.values() if len(v) > 1]

def quality(x):
    """分数越高越该保留"""
    s = 0
    if x.get('q_latex'): s += 100
    if x.get('opts_latex'): s += 30
    if x.get('why_latex'): s += 30
    if x.get('doc'): s += 2
    if len(x.get('q', '')) > len(x.get('q_latex') or ''): s += 1
    # 惩罚 OCR 损坏痕迹
    raw = x.get('q', '') + x.get('why', '')
    for bad in ['leq', 'mid', 'ldots', 'sim ', 'leq ', 'asto', 'cdot', 'to 0', 'frac', 'oplus B=']:
        if bad in raw: s -= 3
    if re.match(r'^\s*\d{1,4}\s', x.get('q', '')): s -= 4
    s -= min(len(x.get('q', '')) - len(x.get('q_latex') or ''), 0) * 0  # no-op
    return s

print('=== 查重结果 ===')
print('总题数', len(Q), '重复组', len(dups), '应删除', sum(len(v)-1 for v in dups))
for n, v in enumerate(sorted(dups, key=lambda g: -max(x['_i'] for x in v)), 1):
    v = sorted(v, key=lambda x: x['_i'])
    keep = max(v, key=quality)
    print('\n[%02d] 组 %d 条，保留 #%d（分%d），删 %s' % (
        n, len(v), keep['_i'], quality(keep), [x['_i'] for x in v if x is not keep]))
    print('   %s | %s' % (keep.get('cid',''), keep.get('q','')[:95].replace('\n',' ')))
    for x in v:
        print('     #%-4d q_latex=%-5s opts_latex=%-5s why_latex=%-5s ans=%s opts=%s' % (
            x['_i'], bool(x.get('q_latex')), bool(x.get('opts_latex')),
            bool(x.get('why_latex')), x.get('ans'), [o[:14] for o in x['_opts']]))

if '--report' in sys.argv:
    sys.exit(0)

# --- 执行去重 ---
drop = set()
for v in dups:
    keep = max(v, key=quality)
    for x in v:
        if x is not keep: drop.add(x['_i'])
# 人工核对确认的重复（OCR 损坏版 / 文字转述版 / 同题残片）
EXTRA_DROP = {
    1552,  # 与 1060 同题文字转述版（甲乙成绩数据完全相同）
    1553,  # 与 1061 同题文字转述版（身高数据完全相同）
    1600,  # 与 821 同题，xisim 为 xi∼ 的 OCR 损坏
    1608,  # 与 1361 同题损坏版
    1609,  # 与 1373 同题损坏版
    1610,  # 与 966 同题损坏版（自动组误保留它而删 1631）
    1264,  # 与 237 同题（选项顺序不同）
    783,   # 与 1598 同题残缺前半句版
}
drop |= EXTRA_DROP

backup = SRC.replace('.json', '.backup-before-dedup.json')
if not os.path.exists(backup):
    shutil.copy2(SRC, backup)
out = [{k: v for k, v in x.items() if not k.startswith('_')}
       for i, x in enumerate(Q) if i not in drop]
with open(SRC, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print('\n已备份 ->', backup)
print('去重完成：%d -> %d（删除 %d）' % (len(Q), len(out), len(drop)))
