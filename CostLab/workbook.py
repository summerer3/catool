"""Generate the self-contained quotation workbook with cached values for read-only viewers."""
import xlsxwriter

from costs import HERE, WAGE, MACHINE, REJECT, SETUP, LIMIT, ROLL
from quotes import REFERENCES, url

BOOK = '十款小批量核价.xlsx'
YUAN = '0.00;[Red](0.00);0.00'
RATE = '0.0%'
INT = '0'


def amount(sheet, address, formula, value, fmt):
    sheet.write_formula(address, '='+formula, fmt, value)


def generate(data):
    with xlsxwriter.Workbook(HERE/BOOK, {'strings_to_urls': False}) as book:
        title = book.add_format(dict(bg_color='#173B42', font_color='white', bold=True, font_size=16,
                                     valign='vcenter', indent=1))
        subtitle = book.add_format(dict(bg_color='#DBEEEA', font_color='#173B42', text_wrap=True, valign='vcenter', indent=1))
        col = book.add_format(dict(bg_color='#245963', font_color='white', bold=True, text_wrap=True, valign='vcenter', align='center'))
        warn = book.add_format(dict(bg_color='#FFE8D4', font_color='#863B0C'))
        ok = book.add_format(dict(bg_color='#D6F2E8', font_color='#14523C'))
        formats = {}

        def fmt(style='', form=None):
            key = style, form
            if key not in formats:
                f = dict(font_name='Microsoft YaHei', font_size=10, valign='vcenter', text_wrap=True,
                         bottom=1, bottom_color='#DEEAE8', font_color='#203C45')
                if style == 'input':
                    f.update(bg_color='#FFF1C8', font_color='#164B8C')
                elif style == 'accent':
                    f.update(bg_color='#E9F4F3', bold=True)
                if form:
                    f.update(num_format=form, align='right')
                formats[key] = book.add_format(f)
            return formats[key]

        def sheet(name, heading, intro, labels, widths, rows, freeze=1, height=41):
            ws = book.add_worksheet(name)
            ws.hide_gridlines(2)
            ws.set_zoom(85)
            ws.set_landscape()
            ws.fit_to_pages(1, 0)
            ws.repeat_rows(0, 3)
            ws.freeze_panes(4, freeze)
            ws.set_default_row(height)
            for i, width in enumerate(widths):
                ws.set_column(i, i, width, fmt())
            ws.merge_range(0, 0, 0, len(labels)-1, heading, title)
            ws.set_row(0, 38)
            ws.merge_range(1, 0, 1, len(labels)-1, intro, subtitle)
            ws.set_row(1, 37)
            ws.set_row(2, 6)
            ws.write_row(3, 0, labels, col)
            ws.set_row(3, 39)
            if rows:
                ws.autofilter(3, 0, rows+3, len(labels)-1)
            ws.set_footer('&L小批量试制 · 2026-12-25&R&P / &N')
            return ws

        def valid(ws, cells, minimum, maximum, kind='decimal'):
            ws.data_validation(cells, {'validate':kind, 'criteria':'between', 'minimum':minimum, 'maximum':maximum,
                                       'error_title':'输入不符合范围', 'error_message':f'请填写 {minimum} 至 {maximum} 的数值。'})

        main = sheet('先看这里', '十款猫玩具  /  小批量决策表 · 单位：元/台',
                     '右侧整机是市场相近品，不是同款成交价。实际放行须有书面报价、可售资格及等效验样。黄色单元格可改。先看「参数」，再填「整机询价」或「零件」；请另存副本。',
                     ['款式','原资料 · 口径不同','常规自制 ×10','省版自制 ×1','省版自制 ×10','自制每台省 ×10',
                      '整机参考 ×1','整机参考 ×10','30 元线\n采购上限 ×10','实际报价判断\n自选批量','优先动作 / 不能替代的项目'],
                     [24,22,13,13,13,13,13,13,13,20,53], 10, height=78)
        settings = sheet('参数', '01  /  把假设换成你的实际工厂条件',
                         '出厂＝（材料/外购整机＋装配及测试人工＋打印机时等）÷良率＋合格品包装＋批准备费÷批量。未含税差、进出运费、平台、退货、投流、认证。含摊另列。',
                         ['参数','输入','单位','口径与限制'], [27,15,18,90], 0)
        params = [
            ('人工', WAGE, '元/小时', '按有效工时计，含装配和质检；自家操作也要计，不是固定工资报价。', YUAN, 1, 300),
            ('设备综合费', MACHINE, '元/打印小时', '自有机器折旧、电、维保的示例合计。代打不能用此费率代替真实报价。', YUAN, .01, 200),
            ('整机损耗', REJECT, '不良率', '不重复计原表备料余量。按期望损耗而非保证下单数量；单件失败可能要额外重做一件。', RATE, 0, .5),
            ('每款每批准备费', SETUP, '元/批', '换线、备工位、首件核对。与模具、开发、下载器一次性支出分开。', YUAN, 0, 99999),
            ('目标出厂上限', LIMIT, '元/合格台', '20–30；单价倒推向下取整到分，负数说明非采购部分已超标。', YUAN, 20, 30),
            ('预期售价', 65, '元/台', '60–70；售价减成本只是可用余额，不等于净利。', YUAN, 60, 70),
            ('自选批量', 10, '台/款', '1–10 整数。修改数量后要重新确认「整机询价」里的报价对应数量。', INT, 1, 10),
        ]
        for tag, (old, new) in ROLL.items():
            params.extend([(tag+'·常规', old, '元/kg', '原项目区间内比较基准，按切片消耗而非整卷计。', YUAN, 1, 999),
                           (tag+'·试省', new, '元/kg', '同材同色的询价目标，不是供应商承诺。先核色样和强度；不同色不能强拼。', YUAN, 1, 999)])
        for i, (name, value, unit, note, form, lo, hi) in enumerate(params, 5):
            settings.write_row(i-1, 0, [name, value, unit, note])
            settings.write('B'+str(i), value, fmt('input', form))
            valid(settings, 'B'+str(i), lo, hi, 'integer' if form == INT else 'decimal')
        for i, message in enumerate([
            '自制试省：保留外形、电池保护、轴承和控制程序。飞碟两列均按 UFO试制 的下壳和转台计，其余不改图。对比仅含耗材询价、辅料整包取整和切片工艺。非成交价或性能保证。',
            '整机询价：网页参考来源为 1688 公开检索摘要，有些页面要求验证。库存、税率、内销或授权与技术条件都要确认。参考成本不自动成为实际报价。不得混入两辅、无感应、无电池或配件价。',
            '切片：0.4 喷嘴 / 0.20 层高，PrusaSlicer 2.9.0 WASM 估重和机时。外壁 30 mm/s、密度与壁圈不变。支撑主体间距 2.5→3.5，填充速度 60→80，空移 120→160；仅当克重不升且更快才列试省。',
            '材料按用量，起购整卷的现金占用另查方案页；可分包容量是待试装假设，未核实前可改成 1。智能鼠底车规格待验，手持机不接受硬件弹出。UFO 按转塔版而非旧六舵机。',
            '「摊销」填模具及研发/工装总额，不发生请明确填 0；智能鼠 ST-LINK 可复用，首次需单列约 14 元。没有实价的项目不计作零成本。各行按编号对应，筛选可以，勿单独重排关联表。',
            '保留原版模式的主控 32 元已高于上限。量产询共用控制板可统一安装边界和线束，但 MCU、限流、保护、端口及固件要重新验证，不能把裸芯片当整块成品板。'
        ], 19):
            settings.merge_range(i-1, 0, i-1, 3, message, subtitle if i%2 else fmt())
            settings.set_row(i-1, 47)

        make = sheet('自制', '02  /  原几何自制 · 固定 1 台、10 台和自选批量三组',
                     '每台平均。出厂含试省耗材、设备、装配、测试、包装、损耗和批准备。常规列用同一工价、包装、测算设备和良率，按原硬件及常规切片核算；不是原表的材料预算。',
                     ['款式','批量','原硬件','试省硬件','试省耗材','机时费','装配 min','测试 min','包装','批准备/台',
                      '损耗/台','省版出厂','常规出厂','省/台','高于目标','试省整批','一次性工具/批','含工具/台'],
                     [24,9,11,11,11,11,11,11,10,11,11,13,13,11,12,13,13,13], 30, 2)
        bom = sheet('零件', '03  /  自制零件单 · 所有价格均为整行一份，不再乘数量',
                    '原资料区间取中值。F 列为整行每包试算覆盖台数；未知改为 1。G 可填同规格整行新报价，空白沿用 E；H–J 显示采购整包后平均每台价格。多件组合按整套算。',
                    ['款式','类别','物料或采购关键词','每份数量','原行价格','覆盖台数','实价/份\n可留空','1 台','10 台','自选','规格、限制与原始参考'],
                    [23,12,40,19,12,12,12,11,11,11,63], sum(len(p['lines']) for p in data), 2, 65)
        fdm = sheet('打印', '04  /  同一 STL 的切片对照 · 单件数据已按数量汇总到各款',
                    '时间为单件分钟，克重含本次模拟的支撑、帽檐。J–M 按本款总件数计。机台与实际手工支撑会影响结果；不要直接照此发 G-code。智能鼠复用底车，无 STL。',
                    ['款式','零件','件数','材料','颜色','常规 g','采用 g','常规 min','采用 min','常规料费','采用料费',
                     '常规机时费','采用机时费','推荐试验','壁圈/填充'], [22,22,9,12,15,10,10,12,12,12,12,12,12,11,13], 53, 2, 34)
        oem = sheet('整机询价', '05  /  整机供货 · 参考测算与真实回价分列',
                    'B/C 是线索，不是订单。D–F 是每台额外配套、复核装配分钟、包装补差；工厂整机必须已含壳、电路、电池、装配、厂测。I–L 只填含全套的同规格回价和对应批量。不得用配件报价。',
                    ['款式','参考裸价','参考起批','补件','复检装配 min','补包装','参考出厂×1','参考出厂×10',
                     '回价/台','起订量','报价对应台数','样机与授权','自选出厂','自选判断','来源 SKU 与差异'],
                    [23,11,10,10,12,10,13,13,12,11,11,17,12,20,56], 10, height=87)
        capital = sheet('摊销', '06  /  倒推整机采购红线、开模和开发摊销',
                        'B–F 是允许的最高全套采购价，不是预测报价，金额按分向下取整。G/H/I 无费用也要明确填 0。最低摊销量只在自选回价、税费及良率保持不变的一批内成立，不表示有此订单。',
                        ['款式','1 台 / 30','10 台 / 20','10 台 / 25','10 台 / 30','自选量 / 目标',
                         '模具费/款','开发工装/款','其他一次性','一次性/台','含摊/台','售价剩余/台','最低摊销量','本批含摊'],
                        [23,12,12,12,12,13,14,14,14,12,13,13,15,15], 10)
        leads = sheet('样机门槛', '07  /  不因价格删除的外观与性能 · 先取一台封样',
                      '2026-12-25 公开检索线索；链接不代表价格、库存、认证或销售授权已确认。实测对比原设计，未确认不得标为可用。整机网页报价与 DIY 零件价格分开。',
                      ['款式','货源页','外观及功能要求','最低验证项 · 同条件台架','降本动作','不满足的风险'], [22,18,43,46,47,43], 10, height=111)
        refs = sheet('比价依据', '08  /  配件与易误判的报价',
                     '2026-12-25 公开检索摘要，未下单、未与商家核货。报价口径不同，低价不能自动进入合格物料单。',
                     ['品类','公开链接','索引记录','处理方式'], [25,20,49,58], len(REFERENCES), height=57)
        for i, (name, offer, note, use) in enumerate(REFERENCES, 5):
            refs.write_row(i-1, 0, [name, '', note, use])
            refs.write_url('B'+str(i), url(offer), string=offer)

        for ws, area, lo, hi in [(bom, 'F5:F'+str(4+sum(len(p['lines']) for p in data)), 1, 1000),
                                 (oem, 'J5:J14', 1, 999999), (oem, 'K5:K14', 1, 10)]:
            valid(ws, area, lo, hi, 'integer')
        valid(bom, 'G5:G'+str(4+sum(len(p['lines']) for p in data)), .01, 100000)
        valid(oem, 'I5:I14', .01, 100000)
        valid(oem, 'D5:D14', 0, 9999)
        valid(oem, 'E5:E14', 1, 9999)
        valid(oem, 'F5:F14', 0, 9999)
        valid(capital, 'G5:I14', 0, 1e9)
        valid(make, 'G5:I14', .01, 9999)
        valid(make, 'Q5:Q14', 0, 1e9)
        oem.data_validation('L5:L14', dict(validate='list', source=['待核', '通过', '不通过']))
        for ws, area in [(main, 'D5:E14'), (main, 'G5:H14'), (make, 'L5:L34'), (oem, 'M5:M14')]:
            ws.conditional_format(area, dict(type='formula', criteria=f'=AND(ISNUMBER({area[:2]}),{area[:2]}>30)', format=warn))
        oem.conditional_format('N5:N14', dict(type='text', criteria='containing', value='满足出厂线', format=ok))
        b = f = 5
        for product in data:
            p, prices, n = product['info'], product['prices'], product['n']
            r = n+4
            main.write_row(r-1, 0, [p.name, product['source']])
            starts = b, f
            for line in product['lines']:
                bom.write_row(b-1, 0, [p.name, line.group, line.name, line.qty, line.baseline])
                bom.write('F'+str(b), line.packs, fmt('input', INT))
                bom.write_blank('G'+str(b), None, fmt('input', YUAN))
                for dest, q in [('H','1'), ('I','10'), ('J',"'参数'!$B$11")]:
                    formula = (f'IF(G{b}="",E{b},G{b})*ROUNDUP({q}/F{b},0)/{q}')
                    amount(bom, dest+str(b), formula, line.each(1 if q=='1' else 10), fmt('', YUAN))
                bom.write('K'+str(b), line.remark)
                b += 1
            for part in product['printed']:
                mat = part['material']
                q, old, new = part['qty'], part['base_g'], part['lean_g']
                fdm.write_row(f-1, 0, [p.name, part['file'], q, mat, part['color'], old, new])
                for column, seconds in [('H',part['base_s']), ('I',part['lean_s'])]:
                    fdm.write(column+str(f), seconds/60, fmt('', YUAN))
                for k, tag in enumerate(('base', 'lean')):
                    rate = 12+2*list(ROLL).index(mat)+k
                    amount(fdm, 'JK'[k]+str(f), f"C{f}*{'FG'[k]}{f}*'参数'!B{rate}/1000",
                           q*part[tag+'_g']*ROLL[mat][k]/1000, fmt('', YUAN))
                    amount(fdm, 'LM'[k]+str(f), f"C{f}*{'HI'[k]}{f}*'参数'!B6/60",
                           q*part[tag+'_s']*MACHINE/3600, fmt('', YUAN))
                fdm.write_row(f-1, 13, [part['choice'], f"{part['walls']} / {part['fill']}%"])
                f += 1

            def total(tab, column):
                lo, hi = (starts[0], b-1) if tab == '零件' else (starts[1], f-1)
                return f"SUM('{tab}'!{column}{lo}:{column}{hi})" if hi >= lo else '0'

            for j, q in enumerate((1, 10, 10)):
                i = r+10*j
                m = prices[q]
                tools = 14 if n == 9 else 0
                make.write('A'+str(i), p.name)
                if j:
                    amount(make, f'Q{i}', f'Q{r}', tools, fmt('', YUAN))
                else:
                    make.write(f'Q{i}', tools, fmt('input', YUAN))
                if j == 2:
                    amount(make, f'B{i}', "'参数'!B11", q, fmt('accent', INT))
                else:
                    make.write(f'B{i}', q)
                for dest, expr, val in [
                    ('C', total('零件','E'), prices[1]['hardware']),
                    ('D', total('零件','HIJ'[j]), m['hardware']),
                    ('E', total('打印','K'), prices['lean']['material']),
                    ('F', total('打印','M'), prices['lean']['hours']*MACHINE),
                    ('J', f"'参数'!B8/B{i}", SETUP/q),
                    ('K', f"(D{i}+E{i}+F{i}+(G{i}+H{i})*'参数'!B5/60)*'参数'!B7/(1-'参数'!B7)",
                     (m['full']-p.pack-SETUP/q)*REJECT),
                    ('L', f"D{i}+E{i}+F{i}+(G{i}+H{i})*'参数'!B5/60+I{i}+J{i}+K{i}", m['full']),
                    ('M', f"(C{i}+{total('打印','J')}+{total('打印','L')}+(G{i}+H{i})*'参数'!B5/60)/(1-'参数'!B7)+I{i}+J{i}", m['before']),
                    ('N', f'M{i}-L{i}', m['saving']),
                    ('O', f"MAX(0,L{i}-'参数'!B9)", max(0,m['full']-LIMIT)),
                    ('P', f'L{i}*B{i}', m['full']*q),
                    ('R', f'L{i}+Q{i}/B{i}', m['full']+tools/q),
                ]:
                    amount(make, dest+str(i), expr, val, fmt('accent' if dest == 'L' else '', YUAN))
                for dest, val in zip('GHI', (p.work,p.check,p.pack)):
                    if j:
                        amount(make, dest+str(i), dest+str(r), val, fmt('',YUAN))
                    else:
                        make.write(dest+str(i), val, fmt('input',YUAN))
            oem.write_row(r-1, 0, [p.name, p.reference, p.minimum])
            for dest, val in zip('DEF', (p.extra,p.incoming,p.label)):
                oem.write(dest+str(r), val, fmt('input', YUAN))
            for dest in 'IJK':
                oem.write_blank(dest+str(r), None, fmt('input', YUAN if dest=='I' else INT))
            oem.write(f'L{r}', '待核', fmt('input'))
            oem.write(f'O{r}', p.item+p.risk)
            for dest, q in [('G',1), ('H',10)]:
                expr = (f'''IF(OR(B{r}="",C{r}=""),"待询",IF(C{r}>{q},"起订不足",'''
                        f'''(B{r}+D{r}+E{r}*'参数'!B5/60)/(1-'参数'!B7)+F{r}+'参数'!B8/{q}))''')
                amount(oem, dest+str(r), expr, prices[q]['oem'] if prices[q]['oem'] is not None else
                       '待询' if p.reference is None else '起订不足', fmt('', YUAN))
            calc = (f'''IF(COUNT(I{r}:K{r})<3,"待报价",IF(OR(I{r}<=0,J{r}<1,K{r}<1,K{r}<>INT(K{r})),"检查输入",'''
                    f'''IF(K{r}<>'参数'!B11,"重核数量",IF(J{r}>K{r},"起订不足",'''
                    f'''(I{r}+D{r}+E{r}*'参数'!B5/60)/(1-'参数'!B7)+F{r}+'参数'!B8/K{r}))))''')
            amount(oem, f'M{r}', calc, '待报价', fmt('accent', YUAN))
            status = (f'''IF(NOT(ISNUMBER(M{r})),M{r},IF(M{r}>'参数'!B9,"出厂超标",'''
                      f'''IF(L{r}="通过","满足出厂线",IF(L{r}="不通过","不等效","待核样/授权"))))''')
            amount(oem, f'N{r}', status, '待报价', fmt('accent'))
            capital.write('A'+str(r), p.name)
            for dest, q, cap in [('B',1,30), ('C',10,20), ('D',10,25), ('E',10,30), ('F',10,LIMIT)]:
                target = "'参数'!B9" if dest=='F' else str(cap)
                batch = "'参数'!B11" if dest=='F' else str(q)
                expr = (f"INT(ROUND((({target}-'整机询价'!F{r}-'参数'!B8/{batch})*(1-'参数'!B7)"
                        f"-'整机询价'!E{r}*'参数'!B5/60-'整机询价'!D{r})*100,8))/100")
                amount(capital, dest+str(r), expr, prices[q]['caps'][cap], fmt('accent' if dest=='F' else '',YUAN))
            for dest in 'GHI':
                capital.write_blank(dest+str(r), None, fmt('input', YUAN))
            fixed = f'SUM(G{r}:I{r})'
            net = f"('参数'!B9-'整机询价'!M{r}+'参数'!B8/'参数'!B11)"
            for dest, expr in [
                ('J', f'''IF(COUNT(G{r}:I{r})=3,{fixed}/'参数'!B11,"待填")'''),
                ('K', f'''IF(AND(ISNUMBER(J{r}),ISNUMBER('整机询价'!M{r})),J{r}+'整机询价'!M{r},"待填")'''),
                ('L', f'''IF(ISNUMBER(K{r}),'参数'!B10-K{r},"待填")'''),
                ('M', f'''IF(ISNUMBER(K{r}),IF({net}>0,MAX('整机询价'!J{r},ROUNDUP(({fixed}+'参数'!B8)/{net},0)),IF(AND({net}=0,{fixed}+'参数'!B8=0),'整机询价'!J{r},"无解")),"待填")'''),
                ('N', f'''IF(ISNUMBER(K{r}),K{r}*'参数'!B11,"待填")'''),
            ]:
                amount(capital, dest+str(r), expr, '待填', fmt('', INT if dest == 'M' else YUAN))
            leads.write_row(r-1, 0, [p.name, '', p.criteria, p.test, p.savings, p.risk])
            leads.write_url('B'+str(r), url(p.vendor), string=p.vendor)
            for dest, src, val in [
                ('C', f"'自制'!M{r+10}", prices[10]['before']),
                ('D', f"'自制'!L{r}", prices[1]['full']),
                ('E', f"'自制'!L{r+10}", prices[10]['full']),
                ('F', f"'自制'!N{r+10}", prices[10]['saving']),
                ('G', f"'整机询价'!G{r}", prices[1]['oem'] if prices[1]['oem'] is not None else '待询' if p.reference is None else '起订不足'),
                ('H', f"'整机询价'!H{r}", prices[10]['oem'] if prices[10]['oem'] is not None else '待询'),
                ('I', f"'摊销'!E{r}", prices[10]['caps'][30]),
                ('J', f"'整机询价'!N{r}", '待报价'),
            ]:
                amount(main, dest+str(r), src, val, fmt('accent' if dest in 'EIJ' else '', YUAN if dest != 'J' else None))
            main.write('K'+str(r), p.savings)
