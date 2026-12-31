"""回归输出的机械检查：编号对应、状态标注、"是否已主张"取值、举证责任方。

用法：python3 tests/check-output.py 输出文件.md [...]
只查格式，不判断法律分析是否正确。查不出来的，由评分员通读：
凭记忆写规则、转述漏条件、状态标高、几项抗辩权是否逐项写明。
输出模式为简要的，不查第四至六部分和各 RR 的检验细节，以完整分析核对。
"""
import re
import sys

STATUS = ['已核验', '部分核验', '冲突', '未找到', '未检索', '使用者提供', '待核验']
ST = '|'.join(STATUS)
VALUES = ['诉讼中已主张', '仅在诉讼外表示过', '未主张', '未知']
ID = r'[NK]-\d+'
VAGUE = r'待查|待证|存在争议|两种理解|法院|基本规则|不明|(?:原告|请求权人)\s*(?:或|/|／)\s*(?:被告|相对人)'
FILLER = r'举证责任|举证|证明|分配|归属|规则|法律适用问题|法律问题|法律判断|不涉及|待核验|待定|未定|[\s（）()，,、；;。—-]'


def rows(block):
    """逐表返回 (表头, 单元格)。"""
    head = None
    for line in block.splitlines():
        if not line.startswith('|'):
            head = None
            continue
        cells = [c.strip().strip('*').strip() for c in line.strip().strip('|').split('|')]
        if head is None:
            head = cells
        elif not all(set(c) <= set('-: ') for c in cells) or not any('-' in c for c in cells):
            yield head, cells


def part(text, start, end):
    m = re.search(rf'^## {start}、.*?(?=^## {end}、|\Z)', text, re.M | re.S)
    return m.group(0) if m else ''


def check(path):
    text = open(path, encoding='utf-8').read()
    listing = part(text, '七', '八')
    if not listing:
        return ['缺少第七部分']
    body = text[:text.index(listing)]
    tail = part(text, '八', '九')
    brief = bool(re.search(r'输出模式[：:]\s*简要', text))
    problems, status, dup = [], {}, set()
    for head, cells in rows(listing):
        if not re.fullmatch(ID, cells[0]):
            continue
        if cells[0] in status:
            dup.add(cells[0])
        k = head.index('状态') if '状态' in head else -1
        value = cells[k] if 0 <= k < len(cells) else ''
        found = next((x for x in STATUS if re.match(rf'{x}(?!\s*[/／])', value)), None)
        if not found:
            problems.append(f'清单状态不在七种之内：{cells[0]} → {value[:20] or "空"}')
        status[cells[0]] = found
    if dup:
        problems.append(f'清单编号重复：{sorted(dup)}')
    cited = set(re.findall(ID, body))
    # 简要模式省略第四至六部分，清单编号的引用以完整分析核对
    if not brief and set(status) - cited:
        problems.append(f'清单有、正文未引用：{sorted(set(status) - cited)}')
    missing = (cited | set(re.findall(ID, tail))) - set(status)
    if missing:
        problems.append(f'正文有、清单没有：{sorted(missing)}')
    bare, wrong = [], []
    offset = text[:text.index(tail)].count('\n') if tail else 0
    lines = list(enumerate(body.splitlines(), 1)) + list(enumerate(tail.splitlines(), offset + 1))
    for n, line in lines:
        for i, x in re.findall(rf'〔({ID}) ({ST})〕', line):
            if status.get(i) and status[i] != x:
                wrong.append(f'{n}行 {i} 正文{x}、清单{status[i]}')
        rest = re.sub(rf'〔{ID} (?:{ST})〕', '', line)
        hit = [i for i in re.findall(ID, rest) if status.get(i) != '已核验']
        if hit:
            bare.append(f'{n}行 {"、".join(hit)}')
    if wrong:
        problems.append(f'正文与清单状态不一致（{len(wrong)} 处）：' + '；'.join(wrong[:8]))
    if bare:
        problems.append(f'未各带状态（{len(bare)} 行）：' + '；'.join(bare[:8]))
    for sec in re.split(r'^### ', part(text, '三', '四'), flags=re.M)[1:]:
        title = sec.splitlines()[0]
        if brief or not title.startswith('RR-') or '未见可能的抗辩权' in sec:
            continue
        got = re.findall(r'是否已主张["”）)]?\s*[：:]\W{0,4}([^\n]{0,30})', sec)
        if not got:
            problems.append(f'未写是否已主张：{title[:30]}')
        for g in got:
            if not any(g.startswith(v) for v in VALUES):
                problems.append(f'是否已主张取值不合规：{title[:12]} → {g[:20]}')
            elif re.match('|'.join(rf'{v}\s*(?:/|／|或)' for v in VALUES), g):
                problems.append(f'是否已主张写了多个取值：{title[:12]} → {g[:20]}')
    if not brief and not part(text, '四', '五'):
        problems.append('缺少第四部分')
    for head, cells in rows(part(text, '四', '五')):
        if '要件' not in head:
            continue
        k = next((i for i, c in enumerate(head) if '举证' in c), None)
        if k is None:
            problems.append('要件表缺少"举证责任方"栏')
            continue
        value = cells[k] if k < len(cells) else ''
        # 括号内是说明，只看括号外有没有写出具体一方
        outside = re.sub(r'（[^（）]*）|\([^()]*\)', '', re.sub(rf'〔{ID}(?: (?:{ST}))?〕', '', value))
        party = re.sub(FILLER, '', outside)
        if not party or re.search(VAGUE, outside):
            problems.append(f'举证责任方未落到一方：{cells[0][:20]} → {value[:30] or "空"}')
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
