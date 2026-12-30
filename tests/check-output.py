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
    bare = []
    for n, line in enumerate(body.splitlines(), 1):
        rest = re.sub(rf'〔{ID} (?:{STATUS})〕', '', line)
        hit = re.findall(ID, rest)
        if hit:
            bare.append(f'{n}行 {"、".join(hit)}')
    if bare:
        problems.append(f'未各带状态（{len(bare)} 行）：' + '；'.join(bare[:8]))
    part3 = re.search(r'^## 三、.*?(?=^## 四、)', text, re.M | re.S)
    if part3:
        for sec in re.split(r'^### ', part3.group(0), flags=re.M)[1:]:
            title = sec.splitlines()[0]
            if title.startswith('RR-') and not re.search(rf'{VALUES}|未见可能的抗辩权', sec):
                problems.append(f'未写是否已主张：{title[:30]}')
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
