# -*- coding: utf-8 -*-
"""修复题库 LaTeX 中的 PDF 换行断裂与 $$ 显示公式误用。
- 去掉空的 $$ $$ 对
- 去掉不成对的尾部 $$
- 将 $$ 统一降为行内 $，避免句中公式被拆成居中独立行
- 折叠 PDF 换行
- 单独精修被 OCR 拆断的命题题
"""
import json, re, shutil, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, 'data', 'quiz.json')
BAK = os.path.join(BASE, 'data', 'quiz.backup-before-latexfix.json')
if not os.path.exists(BAK):
    shutil.copy2(SRC, BAK)

Q = json.load(open(SRC, encoding='utf-8'))


def normalize(s):
    if not isinstance(s, str) or '$' not in s:
        return s
    s = s.replace('\r', '')
    # 1. 空的 $$ 对（多为换行残留）
    s = re.sub(r'\$\$\s*\$\$', '', s)
    # 2. 不成对的 $$：丢弃最后一个孤立界符
    if s.count('$$') % 2 == 1:
        i = s.rfind('$$')
        s = s[:i] + s[i + 2:]
    # 3. 显示公式降级为行内公式，消除句中居中断行
    s = s.replace('$$', '$')
    # 4. 折叠 PDF 换行
    s = re.sub(r'\s*\n\s*', ' ', s)
    # 5. 不成对的单个 $：丢弃最后一个孤立界符
    if s.count('$') % 2 == 1:
        i = s.rfind('$')
        s = s[:i] + s[i + 1:]
    s = re.sub(r' {2,}', ' ', s).strip()
    return s


changed = 0
for x in Q:
    for f in ('q_latex', 'why_latex'):
        old = x.get(f)
        new = normalize(old)
        if new != old:
            x[f] = new
            changed += 1
    ol = x.get('opts_latex')
    if isinstance(ol, list):
        nl = [normalize(o) for o in ol]
        if nl != ol:
            x['opts_latex'] = nl
            changed += 1

# 精修截图中的题目（原 #912：命题 p/q 的取值范围）
target = None
for x in Q:
    if '为假命题' in x.get('q', '') and '[-7,-3)' in ' '.join(x.get('opts', [])):
        target = x
        break
if target:
    target['q'] = ('已知命题 p:∃x∈[0,3], a=-x²+2x；命题 q:∀x∈[-1,2], x²+ax-8≤0.'
                   '若 p 为假命题，q 为真命题，则实数 a 的取值范围为（　）')
    target['q_latex'] = ('已知命题 $p:\\exists x\\in[0,3],\\ a=-x^2+2x$；'
                         '命题 $q:\\forall x\\in[-1,2],\\ x^2+ax-8\\leq 0$。'
                         '若 $p$ 为假命题，$q$ 为真命题，则实数 $a$ 的取值范围为（　）')
    target['opts_latex'] = ['[-3,1]', '$(-\\infty,2]$',
                            '$[-7,-3)\\cup(1,2]$', '$(-\\infty,-3)\\cup(1,2]$']
    target['why'] = target['why'].replace('{1-a-8≤ 0\\ 4+2 a-8≤ 0. ', '1-a-8≤0 且 4+2a-8≤0，')
    changed += 1

with open(SRC, 'w', encoding='utf-8') as f:
    json.dump(Q, f, ensure_ascii=False, indent=1)
print('changed fields', changed, 'target found', bool(target))
