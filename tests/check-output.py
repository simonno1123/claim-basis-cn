"""回归输出的机械检查：编号对应、状态标注、"是否已主张"取值。

用法：python3 tests/check-output.py 输出文件.md [...]
只查格式，不判断法律分析是否正确；"有没有凭记忆写规则"须人工或独立评分员通读。
"""
import re
import sys

STATUS = '已核验|部分核验|冲突|未找到|未检索|使用者提供|待核验'
VALUES = '诉讼中已主张|仅在诉讼外表示过|未主张|未知'
ID = r'[NK]-\d+'


def check(path):
    text = open(path, encoding='utf-8').read()
    m = re.search(r'^## 七、.*$', text, re.M)
    if not m:
        return ['缺少第七部分']
    end = re.search(r'^## 八、', text[m.end():], re.M)
    listing = text[m.end():m.end() + end.start()] if end else text[m.end():]
    body = text[:m.start()]
    listed = re.findall(rf'^\|\s*({ID})\s*\|', listing, re.M)
    problems = []
    dup = sorted({i for i in listed if listed.count(i) > 1})
    if dup:
        problems.append(f'清单编号重复：{dup}')
    cited = set(re.findall(ID, body))
    if set(listed) - cited:
        problems.append(f'清单有、正文未引用：{sorted(set(listed) - cited)}')
    if cited - set(listed):
        problems.append(f'正文有、清单没有：{sorted(cited - set(listed))}')
    # 已核验的依据，正文可以省略状态
    verified = set(re.findall(rf'^\|\s*({ID})\s*\|.*\|\s*已核验[^|]*\|', listing, re.M))
    bare = []
    for n, line in enumerate(body.splitlines(), 1):
        rest = re.sub(rf'〔{ID} (?:{STATUS})〕', '', line)
        hit = [i for i in re.findall(ID, rest) if i not in verified]
        if hit:
            bare.append(f'{n}行 {"、".join(hit)}')
    if bare:
        problems.append(f'未各带状态（{len(bare)} 行）：' + '；'.join(bare[:8]))
    part3 = re.search(r'^## 三、.*?(?=^## 四、)', text, re.M | re.S)
    if part3:
        for sec in re.split(r'^### ', part3.group(0), flags=re.M)[1:]:
            title = sec.splitlines()[0]
            stated = '是否已主张' in sec and re.search(VALUES, sec)
            if title.startswith('RR-') and not stated and '未见可能的抗辩权' not in sec:
                problems.append(f'未写是否已主张：{title[:30]}')
    part4 = re.search(r'^## 四、.*?(?=^## 五、)', text, re.M | re.S)
    if part4:
        col = None
        for line in part4.group(0).splitlines():
            if not line.startswith('|'):
                col = None
                continue
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if col is None:
                hits = [k for k, c in enumerate(cells) if '举证责任' in c]
                col = hits[0] if hits else -1
                continue
            if col < 0 or col >= len(cells) or set(cells[col]) <= set('-: '):
                if col >= 0 and set(line) - set('|-: '):
                    problems.append(f'举证责任方为空：{cells[0][:20]}')
                continue
            party = re.sub(rf'〔{ID} (?:{STATUS})〕', '', cells[col])
            party = re.sub(r'举证责任|举证|证明|分配|归属|规则|法律适用问题|法律问题|法律判断|不涉及|待核验|待定|未定|[\s（）()，,、；;。—-]', '', party)
            if not party:
                problems.append(f'举证责任方未落到一方：{cells[0][:20]} → {cells[col][:30]}')
    return problems


if __name__ == '__main__':
    failed = 0
    for p in sys.argv[1:]:
        r = check(p)
        failed += bool(r)
        print(('不通过 ' if r else '通过   ') + p)
        for x in r:
            print('   -', x)
    sys.exit(1 if failed else 0)
