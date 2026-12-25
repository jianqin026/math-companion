# -*- coding: utf-8 -*-
"""
从 ima raw 原文完整重建 quiz.json（覆盖所有来源）。

流程：
1. 读现有 quiz.json，建立 doc -> (cid, level, src) 映射（映射可信，只是文本被污染）
2. 逐个 raw 文件重新提取（新的清洗规则 + 保真 LaTeX）
3. 应用坏题过滤
4. 写出 quiz.json
"""
import glob
import io
import json
import os
import re
import subprocess
import sys
import collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, 'data', 'raw')
TOOLS = HERE
QUIZ = os.path.join(ROOT, 'data', 'quiz.json')


def is_bad(x):
    s = x.get('q', '')
    if '【解析】' in s or '【答案】' in s:
        return True
    if re.search(r'\(\d{2,4}\)\s*\(多选题\)|\(\d{2,4}\)\s*[（(]', s):
        return True
    if re.search(r'#\s*\d+\s*题型|解题方法总结|常用技巧', s):
        return True
    if any(len(o) > 120 for o in x.get('opts', [])):
        return True
    if any(re.search(r'^\s*\d{2,4}\s', o) for o in x.get('opts', [])):
        return True
    return False


def pick_extractor(base):
    # 必刷5000题的解析版 PDF：pdflecNN
    if base.startswith('pdflec'):
        return 'extract_pdf.py'
    # 补充试卷（解析版 docx 解析结果）：sup / sup2 / sup3 / sup4
    if base.startswith('sup'):
        return 'extract_exam.py'
    if base.startswith('word') or base.startswith('truth'):
        return 'extract_exam.py'
    # 概率专题（必修二 举一反三 10.x 解析版）
    if base.startswith('prob'):
        return 'extract_prob.py'
    return None


def loose(s):
    """宽松匹配键：去掉标点空白，用于文本被轻微污染时匹配"""
    return re.sub(r'[^\w\u4e00-\u9fff]', '', s or '')[:60]


def main():
    old = json.load(io.open(QUIZ, encoding='utf-8'))

    # doc -> (cid, level, src)；同一 doc 下 level 可能混合，按 doc+level 存
    meta = {}
    for x in old:
        d = x.get('doc', '')
        if d:
            meta[(d, x.get('level', ''))] = (x['cid'], x.get('src', ''))
    # doc -> cid（忽略 level）
    doc_cid = {}
    for (d, lv), (cid, src) in meta.items():
        doc_cid.setdefault(d, cid)
    doc_src = {}
    for (d, lv), (cid, src) in meta.items():
        doc_src.setdefault(d, src)

    allq = []
    seen = set()
    files = sorted(glob.glob(os.path.join(RAW, '*.md')))

    # 按题干回查原题元数据：同一 doc 可能混有不同 cid/level（如 sup2_g1-2_0.md）
    by_stem = {}
    for x in old:
        by_stem.setdefault(loose(x['q']), (x['cid'], x.get('level', '基础'), x.get('src', '')))

    for f in files:
        base = os.path.basename(f)
        ex = pick_extractor(base)
        if not ex:
            continue
        cid = doc_cid.get(base)
        src = doc_src.get(base, 'ima')
        if base.startswith('prob'):
            # 新增的概率专题文档：按文档名指定章节/难度/来源
            cid = 'g1-10'
            src = '人教A版必修第二册第10章'
        if cid is None:
            continue

        # 该 doc 涉及的 level 集合（可能有多个）
        levels = sorted({lv for (d, lv) in meta if d == base}) or ['基础']
        if base.startswith('prob'):
            levels = ['提高'] if base.startswith('prob1006') else ['基础']
        if len(levels) > 1:
            sys.stderr.write('提示 %s 有多个 level %s，统一使用 %s\n' % (base, levels, levels[0]))

        out = os.path.join(ROOT, 'data', '_rb_tmp.json')
        try:
            subprocess.check_call([
                sys.executable, os.path.join(TOOLS, ex), f,
                '--cid', cid, '--level', levels[0], '--src', src,
                '--doc', base, '--out', out,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            items = json.load(io.open(out, encoding='utf-8'))
        except Exception as e:
            sys.stderr.write('提取失败 %s: %s\n' % (base, e))
            continue
        finally:
            if os.path.exists(out):
                os.remove(out)

        for it in items:
            k_l = loose(it['q'])
            if k_l in by_stem:
                it['cid'], it['level'], it['src'] = by_stem[k_l]
            else:
                it['cid'], it['level'], it['src'] = cid, levels[0], src
            it['doc'] = base
            key = re.sub(r'\s+', '', it['q'])[:80]
            if key in seen:
                continue
            seen.add(key)
            allq.append(it)

    clean = [x for x in allq if not is_bad(x)]
    fresh_keys = {loose(x['q']) for x in clean}

    # 旧库中 raw 无法回溯的题（早期 media_id 来源）保留：新提取覆盖不到的留下
    kept = []
    for x in old:
        if loose(x['q']) in fresh_keys:
            continue
        if is_bad(x):
            continue
        # 概率专题每次都由 raw 全量重提，旧副本一律不保留（避免把清洗前的脏题带回来）
        if str(x.get('doc', '')).startswith('prob'):
            continue
        for f in ('q_latex', 'opts_latex', 'why_latex'):
            if f in x and not x[f]:
                del x[f]
        kept.append(x)

    merged = clean + kept

    # 修复 LaTeX 定界符畸变（$ 误配 / 开头残留 } 等），并校验字段可用性
    sys.path.insert(0, TOOLS)
    from latex_util import repair_latex_math, latex_field_ok
    for x in merged:
        # OCR 把 ⫋ 误成 ∪：充分不必要条件意味着 A ⫋ B
        if x.get('why_latex') and '充分不必要' in (x.get('q') or ''):
            x['why_latex'] = x['why_latex'].replace('A\\cup B', 'A\\subsetneqq B')
            if x.get('why'):
                x['why'] = x['why'].replace('A∪ B', 'A⫋ B').replace('A∪B', 'A⫋B')
        for f in ('q_latex', 'why_latex'):
            if x.get(f):
                r = repair_latex_math(x[f])
                if not latex_field_ok(r):
                    x.pop(f, None)
                else:
                    x[f] = r
        if x.get('opts_latex'):
            ol = [repair_latex_math(o) if o else o for o in x['opts_latex']]
            x['opts_latex'] = [o if (o and latex_field_ok(o)) else None for o in ol]
            if not any(x['opts_latex']):
                x.pop('opts_latex', None)
        # 答案字母 -> 索引
        a = x.get('ans')
        if isinstance(a, str):
            x['ans'] = 'ABCD'.index(a) if len(a) == 1 else [ 'ABCD'.index(c) for c in a ]
        elif isinstance(a, list) and a and isinstance(a[0], str):
            x['ans'] = sorted('ABCD'.index(c) for c in a)

    out_list, s2 = [], set()
    for x in merged:
        k = loose(x['q'])
        if k in s2:
            continue
        s2.add(k)
        out_list.append(x)

    print('新提取', len(clean), '| 旧库保留', len(kept), '| 合并后', len(out_list))
    c = collections.Counter(x['cid'] for x in out_list)
    print('按章', dict(sorted(c.items())))
    print('不足50:', [k for k, v in c.items() if v < 50])
    json.dump(out_list, io.open(QUIZ, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
