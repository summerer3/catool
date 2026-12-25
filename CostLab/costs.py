"""Normalize existing prototype BOMs, compare print profiles and cost a batch of good units."""
import csv
import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path

from quotes import PRODUCTS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAW = ROOT/'PawLab'
WAGE = 30
MACHINE = .65
REJECT = .04
SETUP = 6
LIMIT = 30
ROLL = {'PETG': (80, 38), 'PLA': (65, 40), '透明PLA': (90, 65)}


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def money(value):
    return math.floor(value*100+.500000001)/100


def ceiling_price(limit, count, check, packaging, extras=0, wage=WAGE, reject=REJECT, setup=SETUP):
    # A round-to-nearest ceiling can put the very first order over budget.
    raw = (limit-packaging-setup/count)*(1-reject)-check*wage/60-extras
    return math.floor(raw*100+1e-8)/100


def unit_cost(parts, minutes, packaging, count, wage=WAGE, reject=REJECT, setup=SETUP):
    if not 0 <= reject < 1 or not isinstance(count, int) or count <= 0:
        raise ValueError('损耗率或批量无效')
    return (parts+minutes*wage/60)/(1-reject)+packaging+setup/count


@dataclass(frozen=True)
class Line:
    group: str
    name: str
    qty: str
    baseline: float
    packs: int = 1
    remark: str = ''

    def each(self, count):
        return self.baseline*math.ceil(count/self.packs)/count


def paw_bom(n):
    folder, = PAW.glob(f'{n:02d}_*')
    rows = read_csv(folder/'采购清单.csv')
    source = sum(float(row['估算小计（元）']) for row in rows)
    lines = []
    for row in rows:
        cat, name, qty = (row[key] for key in ('分类', '采购搜索词', '数量'))
        amount = float(row['估算小计（元）'])
        if cat in ('耗材', '涂料', '工具'):
            continue
        packs = {'布线': 2, '抗干扰': 4, '固定': 5}.get(cat, 1)
        if n == 4 and cat == '抗干扰':
            packs = 2
        lines.append(Line(cat, name, qty, amount, packs, row['核对规格 / mm']))
    return f'原表 {source:g}（含备料）', lines


def mochi_bom():
    rows = read_csv(ROOT/'budaowong/Mochi/采购清单.csv')
    lines = []
    for row in rows:
        if not row['分类'].startswith('必买'):
            continue
        name = row['名称或搜索词']
        low, high = (float(row[k]) for k in ('整行低价(元)', '整行高价(元)'))
        packs = 5 if '胶' in name and '热缩' not in name else 2 if '热缩' in name else 1
        lines.append(Line(row['分类'], name, row['数量'], (low+high)/2, packs,
                          f'原行 {low:g}–{high:g}；'+row['规格与注意事项']))
    return '自打 54–135（区间）', lines


def markdown_rows(path, expected):
    rows = [[a.strip(' *') for a in line.split('|')[1:-1]]
            for line in path.read_text(encoding='utf-8').splitlines() if re.match(r'^\| \d+ \|', line)]
    if [r[0] for r in rows[:expected]] != list(map(str, range(1, expected+1))):
        raise ValueError(f'请复核物料表：{path}')
    return rows[:expected]


def mid(text):
    prices = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', text)]
    if not prices or len(prices) > 2:
        raise ValueError(f'价格范围无法识别：{text}')
    return sum(prices)/len(prices)


def rat_bom():
    rows = markdown_rows(ROOT/'smart_rat/样机采购清单.md', 9)
    lines = [
        Line('底车', '668 充电感应鼠，含壳、电机和原电池', '1 台', 14.08, 1, '公开摘要，非确认底车。若电源或内部空间不符，不能按本价替代。'),
        Line('供电', '供电适配、保护与接口余量', '1 组', 4, 1, '工程预留，须测电池、驱动及传感器供电，不重复买整组电池。'),
    ]
    for key, name, qty, price, total, note in rows:
        if key == '3':
            continue
        name = name.split('**')[0]
        if key == '1':
            lines.append(Line('感知', name, '3 个', mid(price)*3, 1, '每台三路，不按一颗计。'))
            lines.append(Line('备件', '额外备测红外模块', '1 个', mid(price), 10, '每 1–10 台留一只，共用不削减装机数量。'))
        else:
            packs = {'6': 2, '7': 2, '8': 4, '9': 5}.get(key, 1)
            lines.append(Line('改造', name, qty, mid(total), packs, note))
    return '新增 35–56（含工具，不含车）', lines


def ufo_bom():
    rows = markdown_rows(ROOT/'ufo/README.md', 14)
    lines = []
    for key, name, qty, price, note in rows:
        if key == '14':
            continue
        if key == '9':
            lines.append(Line('供电', name, '1 个', 12, 1, '不把家中充电头算免费；合规成品适配器预算占位，按实际报价替换。'))
        elif key == '13':
            lines.append(Line('固定', '泡棉胶、胶棒', '1 包', 5, 5, '耗材估算，不把热熔胶枪按台计费。'))
        else:
            lines.append(Line('转塔版', name.replace('**', ''), qty, mid(price),
                              {'6': 4, '7': 10}.get(key, 1), f'原行 {price}；'+note.replace('`', '')))
    return '电子约 45；打印另 30–50', lines


def model(key):
    if key <= 7:
        directory, = PAW.glob(f'{key:02d}_*')
        return directory/'STL'
    return {8: ROOT/'budaowong/Mochi/STL', 10: ROOT/'ufo/print'}[key]


def part_path(key, filename):
    if key == 10 and filename in ('base.stl', 'turret.stl'):
        return HERE/'UFO试制'/filename
    return model(key)/filename


def print_rows():
    groups = [[] for _ in PRODUCTS]
    for row in read_csv(HERE/'切片对照.csv'):
        n = int(row['编号'])
        path = part_path(n, row['零件'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != row['源文件SHA256']:
            raise ValueError(f'几何已变，需重新切片：{path}')
        material = '透明PLA' if row['原色'] == '透明' else row['材质']
        base_g, lean_g = float(row['常规g']), float(row['试省g'])
        base_s, lean_s = int(row['常规秒']), int(row['试省秒'])
        use = lean_g <= base_g and lean_s < base_s
        groups[n-1].append(dict(file=path.name, qty=int(row['数量']), color=row['原色'],
                                material=material, base_g=base_g, base_s=base_s,
                                lean_g=lean_g if use else base_g, lean_s=lean_s if use else base_s,
                                choice='试省' if use else '常规', walls=row['壁圈'], fill=row['填充%']))
    for n, rows in enumerate(groups, 1):
        if n == 9:
            if rows:
                raise ValueError('智能鼠采用现有底车，无打印件')
            continue
        files = {p.name: 1 for p in model(n).glob('*.stl')}
        if n <= 7:
            required = {r['STL']: int(r['件数']) for r in read_csv(model(n).parent/'打印清单.csv')}
            if required.keys() != files.keys():
                raise ValueError(f'打印清单与目录不符：{n}')
            files = required
        if len(rows) != len(files) or {r['file']: r['qty'] for r in rows} != files:
            raise ValueError(f'切片数量与打印清单不符：{n}')
    return groups


def summary():
    result = []
    for n, (item, printed) in enumerate(zip(PRODUCTS, print_rows()), 1):
        source, lines = paw_bom(n) if n <= 7 else (mochi_bom, rat_bom, ufo_bom)[n-8]()
        prices = {}
        for i, profile in enumerate(('base', 'lean')):
            grams = sum(row[profile+'_g']*row['qty'] for row in printed)
            hours = sum(row[profile+'_s']*row['qty'] for row in printed)/3600
            material = sum(row[profile+'_g']*row['qty']*ROLL[row['material']][i]/1000 for row in printed)
            prices[profile] = dict(grams=grams, hours=hours, material=material, printing=material+MACHINE*hours)
        for q in (1, 10):
            hardware = sum(row.each(q) for row in lines)
            minutes = item.work+item.check
            full = unit_cost(hardware+prices['lean']['printing'], minutes, item.pack, q)
            before = unit_cost(sum(row.baseline for row in lines)+prices['base']['printing'], minutes, item.pack, q)
            oem = None
            if item.reference is not None and item.minimum is not None and q >= item.minimum:
                oem = unit_cost(item.reference+item.extra, item.incoming, item.label, q)
            caps = {goal: ceiling_price(goal, q, item.incoming, item.label, item.extra) for goal in (20, 25, LIMIT)}
            prices[q] = dict(hardware=hardware, before=before, full=full, saving=before-full,
                             oem=oem, caps=caps)
        result.append(dict(n=n, info=item, source=source, lines=lines, printed=printed, prices=prices))
    return result
