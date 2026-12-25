# -*- coding: utf-8 -*-
"""把误归到「必修第一册·第2章」的集合/常用逻辑用语题归位到第1章。"""
import json

SRC = 'math-backend/data/quiz.json'
Q = json.load(open(SRC, encoding='utf-8'))
MOVE = {
    895, 896, 897, 898, 899, 900, 901, 902, 904, 905, 906,
    907, 908, 909, 910, 911, 912, 913,
    963, 964, 965, 970, 971,
}
n = 0
for i in MOVE:
    assert Q[i]['cid'] == '必修第一册·第2章', (i, Q[i]['cid'])
    Q[i]['cid'] = '必修第一册·第1章'
    n += 1
with open(SRC, 'w', encoding='utf-8') as f:
    json.dump(Q, f, ensure_ascii=False, indent=2)
print('归位', n, '题；第1章', sum(1 for x in Q if x['cid'] == '必修第一册·第1章'),
      '第2章', sum(1 for x in Q if x['cid'] == '必修第一册·第2章'),
      '全库', len(Q))
