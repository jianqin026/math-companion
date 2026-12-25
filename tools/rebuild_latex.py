# -*- coding: utf-8 -*-
"""
从 ima raw 原文重建 LaTeX，回填到 quiz.json / kb.json。

流程：
1. 对每个 raw 文件，用保真提取器重新提取题目（输出 q_latex/opts_latex/why_latex）
2. 按可读题干（去空白前80字）匹配现有题库
3. 匹配上的题写入 latex 字段，匹配不上的保留原样（可读文本兜底）
"""
import glob
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, 'data', 'raw')
TOOLS = HERE


def norm(s):
    return re.sub(r'\s+', '', s or '')[:80]


def loose(s):
    """宽松键：去掉所有非字母数字汉字符号，用于题干被轻微污染时的匹配"""
    return re.sub(r'[^\w\u4e00-\u9fff]', '', s or '')[:60]


def main():
    quiz = json.load(io.open(os.path.join(ROOT, 'data', 'quiz.json'), encoding='utf-8'))
    # 建立可读题干 -> 题目索引
    idx = {}
    loose_idx = {}
    for i, q in enumerate(quiz):
        idx.setdefault(norm(q['q']), []).append(i)
        loose_idx.setdefault(loose(q['q']), []).append(i)

    files = sorted(glob.glob(os.path.join(RAW, '*.md')))
    stats = {'files': 0, 'extracted': 0, 'matched': 0, 'with_latex': 0}
    matched_ids = set()

    for f in files:
        base = os.path.basename(f)
        # 判断用哪个提取器
        if base.startswith('pdf'):
            extractor = 'extract_pdf.py'
        elif base.startswith('sup'):
            extractor = 'extract_exam.py'
        elif base.startswith('word') or base.startswith('truth'):
            extractor = 'extract_exam.py'  # 无公式，跳过也行
        else:
            continue
        # word/truth 无 LaTeX，跳过
        if base.startswith('word') or base.startswith('truth'):
            continue

        out = os.path.join(ROOT, 'data', '_latex_tmp.json')
        try:
            subprocess.check_call([
                sys.executable, os.path.join(TOOLS, extractor), f,
                '--cid', 'g1-1', '--level', '基础', '--src', 'x', '--doc', base, '--out', out,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            items = json.load(io.open(out, encoding='utf-8'))
        except Exception:
            continue
        stats['files'] += 1
        stats['extracted'] += len(items)

        for it in items:
            key = norm(it['q'])
            cand = idx.get(key)
            if not cand:
                cand = loose_idx.get(loose(it['q']), [])
            if not cand:
                continue
            for i in cand:
                if i in matched_ids:
                    continue
                q = quiz[i]
                # 同步降级文本（清洗后的版本）+ LaTeX 字段
                newq = it.get('q','').strip()
                if newq and len(newq) >= 10 and '【' not in newq:
                    q['q'] = newq
                    if it.get('opts'):
                        q['opts'] = it['opts']
                # 只写有 LaTeX 的字段
                if '$' in it.get('q_latex', ''):
                    q['q_latex'] = it['q_latex']
                    stats['with_latex'] += 1
                if any('$' in o for o in it.get('opts_latex', [])):
                    q['opts_latex'] = it['opts_latex']
                if '$' in it.get('why_latex', ''):
                    q['why_latex'] = it['why_latex']
                matched_ids.add(i)
                stats['matched'] += 1

    tmp = os.path.join(ROOT, 'data', '_latex_tmp.json')
    if os.path.exists(tmp):
        os.remove(tmp)

    json.dump(quiz, io.open(os.path.join(ROOT, 'data', 'quiz.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    n_qlatex = sum(1 for q in quiz if q.get('q_latex'))
    n_olatex = sum(1 for q in quiz if q.get('opts_latex'))
    n_wlatex = sum(1 for q in quiz if q.get('why_latex'))
    print('stats:', stats)
    print('最终: q_latex', n_qlatex, 'opts_latex', n_olatex, 'why_latex', n_wlatex, '/', len(quiz))


if __name__ == '__main__':
    main()
