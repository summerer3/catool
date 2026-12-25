"""Build the ten-product small-batch decision pack. Run from any working directory."""
import base64
import csv
import io
import json
import math
from collections import defaultdict
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image

from costs import HERE, ROOT, WAGE, MACHINE, REJECT, SETUP, ROLL, model, summary, money, read_csv, part_path
from quotes import REFERENCES, url
from workbook import BOOK, generate

PAGE = '小批量降本.html'
REQUEST = '工厂询价单.csv'
FDM = '切片对照.csv'
PILOT = '首件与合单.csv'
TRIAL = '首轮试印.zip'
PRINT_REQUEST = '代打比价.csv'
FIRST = [
    ('A3_drum', 'B3_drum'), ('B6_slide', 'B7_lifter', 'B4_saddle'),
    ('I5_spool', 'I7_eye', 'I8_tip'), ('C4_wheel', 'C3_yoke'),
    ('D1_pivot', 'D4_crank'), ('E4_knob', 'E5_pad', 'E7_hub'), ('F3_turntable', 'F5_socket'),
    ('02_Lantern',), (), ('turret', 'crank', 'slider'),
]
PRECHECK = [
    '试电机 D 轴与 624ZZ，再做一台辅机。保留 8 mm 中套和两端 1 mm 隔套。',
    '先量 2 种回位簧与电机，核对滑块、顶杆直径；导向盖打完再做全程跟随，不能仅凭小件放行。',
    '检查轴孔、软线通路和弹簧，最后要和粉罩复核 14 mm 行程及法兰防脱。',
    '试配一侧轮、硅胶圈与护架，核方向及电机；整机另验转向与停车。',
    '试曲柄与轴筒，夹臂及挂钩须另做低位静载测试。',
    '先配 M10、压盘和偏角套，再打承力壳；负载必须在整机上复测。',
    '先配薄壁轴承、D 轴和包覆柔杆；整套必须双端配平。',
    '先用一颗 LED 与纸板校角，无需打印；效果合格再试一件灯壳。检查质量上限。',
    '先查底车电压、壳内空间与每个方向探测，ST-LINK 整批共用；没有自打壳。',
    '试舵盘、滑块与 D 孔，确认全缩回和舵机行程，最后做白壳与透光罩。',
]


def thumbnail(n):
    if n == 9:
        return '<div class="mouse" aria-label="智能鼠仅有改造方案">3 × IR<br><small>底车改造</small></div>'
    path = (model(n).parent/'preview.png' if n <= 7 else
            ROOT/('budaowong/Mochi/Mochi.png' if n == 8 else 'ufo/images/exterior.png'))
    buf = io.BytesIO()
    with Image.open(path) as im:
        im.thumbnail((350, 350))
        im.convert('RGB').save(buf, 'JPEG', quality=88)
    return '<img alt="原设计渲染，非供应商实物" src="data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()+'">'


def write_request(data):
    with (HERE/REQUEST).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['产品', '外观与功能（同规格回价）', '验收和样机试验', '现货或公模型号', '每台完整供货项目',
                    '1台单价', '5台单价', '10台单价', '后续1000台单价', '最低起订量', '可售地区及书面授权',
                    '颜色及尺寸图', '电池/电源规格、保护与检测记录', '缺件/差异/改动费', '一次性模具费',
                    '一次性开发、工装与制样费', '是否含税', '到厂运费', '交期及报价有效期', '返工退换约定'])
        for row in data:
            p = row['info']
            w.writerow([p.name, p.criteria, p.test, '', '按含外壳、动力/光电、供电、配件、装配、厂测、基本包装的完整套件报。'
                        '拒绝配件引流价；无一次性费用填0，差异请逐条列明。']+['']*15)


def roll_plan(data):
    stock = defaultdict(lambda: defaultdict(float))
    for row in data:
        for part in row['printed']:
            stock[(part['material'], part['color'])][row['n']] += part['qty']*part['lean_g']
    rows = []
    for (material, color), uses in stock.items():
        grams = sum(uses.values())
        price = ROLL[material][1]
        rows.append([material, color, ' / '.join(f'{i:02d}' for i in uses), round(grams, 2),
                     math.ceil(grams/1000), math.ceil(grams/1000)*price,
                     math.ceil(grams/100), math.ceil(grams/100)*price])
    return rows


def pilot(data):
    with (HERE/PILOT).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['款式', '首轮各试1件（不是整机份数）', '首轮g', '首轮机时h', '首轮料和机时费',
                         '全套g', '全套机时h', '首轮失败可避免的后续打印成本上限', '先检查什么'])
        for row, first, note in zip(data, FIRST, PRECHECK):
            subset = [a for a in row['printed'] if a['file'].split('.')[0] in first]
            if len(subset) != len(first):
                raise ValueError(f'试打件编号变动：{first}')
            weight = sum(a['lean_g'] for a in subset)
            time = sum(a['lean_s'] for a in subset)/3600
            cost = sum(a['lean_g']*ROLL[a['material']][1]/1000 for a in subset)+time*MACHINE
            total = row['prices']['lean']
            writer.writerow([row['info'].name, '、'.join(first) or '不打印', money(weight), money(time),
                             money(cost), money(total['grams']), money(total['hours']),
                             money(total['printing']-cost), note])
        writer.writerow(['']*9)
        writer.writerow(['9 款同色合单 · 仅在全部款式都开打且库存为零时使用；按 1 kg/卷取整，未加坏件和试色。']+['']*8)
        writer.writerow(['材质', '原色', '涉及编号', '各1台用量g', '各1台购卷', '各1台整卷支出', '各10台购卷', '各10台整卷支出', '备注'])
        for row in roll_plan(data):
            writer.writerow(row+['计整卷采购现金，未耗用部分为库存'])


def print_order(data):
    settings = {(int(row['编号']), row['零件']): row for row in read_csv(HERE/FDM)}
    header = ['目录', '文件', '首轮数量', '整机单套数量', '材质', '颜色参考', '层高', '壁圈',
              '顶底层数', '填充率', '帽檐mm', '支撑和五金要求', '试样工艺', '预估单件g（含支撑）',
              '首样报价', '每款10台单件价', '交期 / 实际克重 / 单独加工费']
    all_parts, trials = [header], [header]
    grams = complete = 0
    with ZipFile(HERE/TRIAL, 'w', compression=ZIP_DEFLATED) as trial:
        for product, first in zip(data, FIRST):
            n = product['n']
            if not product['printed']:
                continue
            folder = model(n)
            notes = {r['STL']: r['方向与支撑'] for r in read_csv(folder.parent/'打印清单.csv')} if n <= 7 else {}
            for part in product['printed']:
                file = part['file']
                cfg = settings[n, file]
                needed = int(file.split('.')[0] in first)
                complete += part['lean_g']*part['qty']
                support = notes.get(file, '仅底板支撑' if cfg['支撑'] == 'True' else '按原方向；无支撑，先预览桥接')
                if file in ('base.stl', 'turret.stl') and n == 10:
                    support += '；只用降本包内 UFO试制 同名文件，不用原版'
                recipe = '内填 80，空移 160' if part['choice'] == '试省' else '内填 60，空移 120'
                if cfg['支撑'] == 'True':
                    recipe += '，支撑间距 '+('3.5' if part['choice'] == '试省' else '2.5')
                record = [f'{n:02d}_{product["info"].name.split()[0]}', file, needed, part['qty'],
                          part['material'], part['color'], 0.2, part['walls'], cfg['顶底层'], part['fill']+'%',
                          cfg['帽檐mm'], support, recipe, part['lean_g'], '', '', '']
                if len(record) != len(header):
                    raise ValueError(f'代打订单列数有误：{file}')
                all_parts.append(record)
                if needed:
                    grams += part['lean_g']
                    trial.write(part_path(n, file), record[0]+'/'+file)
                    trials.append(record)
        with io.StringIO(newline='') as content:
            csv.writer(content).writerows(trials)
            trial.writestr('首件订单.csv', content.getvalue().encode('utf-8-sig'))
        trial.writestr('请先读.txt', (
            '此包只做局部试配，不能装成完整玩具。按目录分款，可只选一款，所选目录每件先打一件。\n'
            '首件数量和整机数量不相加；通过后可以留用，余件另下单。请分别回报首件和整套单价。\n'
            '原 STL 按 mm、100%、原方向；0.4 mm 喷嘴，0.20 mm 层高。外壁 30 mm/s，体积流量上限 8 mm³/s。\n'
            '试样工艺中速度单位 mm/s、间距 mm。支撑只用于指定位置，3 层界面，勿填死通道、传动面和轴孔。\n'
            '以机器和线材验证为准；有欠挤出、外观瑕疵或桥接风险先暂停并反馈。价格请含料、工时、去支撑和必要攻牙，运费另列。\n'
            '不得自动缩放、镜像、改齿形或删结构。颜色以封样为准；无同色请先提供色卡。\n'
            '10_UFO 中的 turret.stl 已是试制版，不要换回旧件。下壳无需在首轮试印。'
        ).encode('utf-8'))
    with (HERE/PRINT_REQUEST).open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f).writerows(all_parts)
    return len(trials)-1, grams, complete


def page(data, trial):
    cards = []
    comparisons = []
    client = []
    for row, note in zip(data, PRECHECK):
        n, p, a = row['n'], row['info'], row['prices']
        old, lean = a['base'], a['lean']
        offer = f'¥{p.reference:.2f} / {p.minimum} 台起' if p.reference else '不套用低价'
        price = lambda q: '待同规格价' if not p.reference else ('起订不足' if p.minimum > q else f'¥{a[q]["oem"]:.2f}')
        quality = {3: '跨境限制', 5: '跨境限制', 6: '未找到同款', 8: '未找到同款',
                   9: '仅有底车', 10: '规格不同'}.get(n, '待核样')
        comparisons.append(f'''<tr><th><a href="#p{n}">{n:02d}　{p.name}</a></th>
<td>{a[10]["before"]:.2f}</td><td>{a[1]["full"]:.2f}</td><td>{a[10]["full"]:.2f}</td>
<td>{a[10]["saving"]:.2f}</td><td>{price(1)}</td><td>{price(10)}</td>
<td><strong>¥{a[10]["caps"][30]:.2f}</strong></td><td>{quality}</td></tr>''')
        cards.append(f'''<article id="p{n}"><div class="cover">{thumbnail(n)}<div>
<small>{n:02d} / {quality}　·　{row["source"]}</small><h3>{p.name}</h3>
<p>{p.savings}</p></div></div>
<div class="stripe"><span>整机线索　{offer}</span><a href="{url(p.vendor)}">1688 · {p.vendor} ↗</a></div>
<p>{p.item} <b>{p.risk}</b></p><p><strong>先验：</strong>{p.test}</p>
<details><summary>看同图试制与采购要求</summary>
<p>每套切片 {old["grams"]:.1f} → {lean["grams"]:.1f} g，机时 {old["hours"]:.1f} → {lean["hours"]:.1f} h。
省版自制 10 台时，每台硬件 {a[10]["hardware"]:.2f}、料 {lean["material"]:.2f}、机时费 {lean["hours"]*MACHINE:.2f} 元。
装配 {p.work} 分钟，测试 {p.check} 分钟，包装 {p.pack:.2f} 元。</p>
<p>{note}</p><p><strong>给工厂：</strong>{p.criteria}</p>
<p>整机外购另计：补件 {p.extra:.2f} 元、复检及配套 {p.incoming} 分钟、包装补差 {p.label:.2f} 元。</p>
</details></article>''')
        client.append(dict(name=p.name, ref=p.reference, moq=p.minimum, status=quality, minutes=p.incoming,
                           pack=p.label, extra=p.extra, criteria=p.criteria, test=p.test))
    links = ''.join(f'<li><a href="{url(offer)}">{name} ↗</a>　{text} {caution}</li>'
                    for name, offer, text, caution in REFERENCES)
    roll = roll_plan(data)
    own = sum(row['prices'][10]['saving'] for row in data)/len(data)
    hardware = sum(row['prices'][1]['hardware']-row['prices'][10]['hardware'] for row in data)/(1-REJECT)/len(data)
    profiles = sum(((part['base_g']-part['lean_g'])*ROLL[part['material']][0]/1000+
                    (part['base_s']-part['lean_s'])*MACHINE/3600)*part['qty']
                   for row in data for part in row['printed'])/(1-REJECT)/len(data)
    marks = {'entries': ''.join(comparisons), 'cards': ''.join(cards), 'refs': links,
             'book': BOOK, 'request': REQUEST, 'fdm': FDM, 'pilot': PILOT,
             'trial': TRIAL, 'shop': PRINT_REQUEST, 'pieces': str(trial[0]),
             'partial': f'{trial[1]:.0f}', 'full': f'{trial[2]:,.0f}',
             'rolls': str(sum(row[4] for row in roll)), 'cash': f'{sum(row[5] for row in roll):,.0f}',
             'saving': f'{own:.2f}', 'machine': str(MACHINE),
             'pools': f'{hardware:.2f}', 'recipe': f'{profiles:.2f}', 'repriced': f'{own-hardware-profiles:.2f}',
             'input': json.dumps(dict(items=client, wage=WAGE, reject=REJECT, setup=SETUP),
                                 ensure_ascii=False, separators=(',', ':'))}
    text = (HERE/'report.template').read_text(encoding='utf-8')
    for k, val in marks.items():
        text = text.replace('{{'+k+'}}', val)
    if '{{' in text:
        raise ValueError('报告有未赋值字段')
    (HERE/PAGE).write_text(text, encoding='utf-8')


if __name__ == '__main__':
    products = summary()
    generate(products)
    write_request(products)
    pilot(products)
    page(products, print_order(products))
    with ZipFile(HERE/'十款降本包.zip', 'w', compression=ZIP_DEFLATED) as archive:
        for name in (PAGE, BOOK, REQUEST, FDM, PILOT, PRINT_REQUEST, TRIAL,
                     'UFO试制/base.stl', 'UFO试制/turret.stl'):
            archive.write(HERE/name, name)
    for row in products:
        q = row['prices']
        print(row['info'].name, '1 / 10 自制、10 台节省、外购参考、30 红线：',
              *(money(a) if a is not None else '待询' for a in
                (q[1]['full'], q[10]['full'], q[10]['saving'], q[10]['oem'], q[10]['caps'][30])))
