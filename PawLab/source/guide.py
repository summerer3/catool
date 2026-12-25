"""Build the offline Chinese workshop, including per-kit CAD data and evidence tables."""
import argparse
import base64
import csv
import json
from pathlib import Path

import numpy as np

from chapters import CHAPTERS, TITLES
from parts import KITS, ROOT, save_csv
from workshop import DETAILS, materials, wiring

HEAD = ['分类', '采购搜索词', '数量', '估算小计（元）', '核对规格 / mm']
MARK = '''<svg viewBox="0 0 42 42" aria-hidden="true" fill="currentColor">
<circle cx="7" cy="17" r="4.5"/><circle cx="35" cy="17" r="4.5"/>
<ellipse cx="15" cy="8" rx="4.5" ry="6"/><ellipse cx="27" cy="8" rx="4.5" ry="6"/>
<path d="M21 15C14 15 5 28 8 34C11 40 16 37 21 37S31 40 34 34C37 28 28 15 21 15Z"/>
<path d="M17 28h8" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg>'''


def encode_scene(folder, info, scratch):
    nodes = []
    chunks = []
    start = 0
    with np.load(scratch/(folder.name+'.npz')) as data:
        for i, node in enumerate(info['nodes']):
            v, faces = data[f'v{i}'], data[f'f{i}']
            triangles = v[faces]
            normals = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
            lengths = np.linalg.norm(normals, axis=1)
            normals /= np.maximum(1e-12, lengths)[:, None]
            sums = np.zeros_like(v)
            for axis in range(3):
                np.add.at(sums, faces[:, axis], normals)
            sums /= np.maximum(1e-12, np.linalg.norm(sums, axis=1))[:, None]
            shading = sums[faces]
            flat = (shading*normals[:, None, :]).sum(axis=2) < .90
            shading = np.where(flat[:, :, None], normals[:, None, :], shading)
            if abs(v).max() >= 327.67:
                raise ValueError('viewer coordinate range exceeded')
            packed = np.concatenate([100*triangles, 30000*shading], axis=2)
            chunks.append(np.rint(packed).astype('<i2').tobytes())
            channel = node['color']
            nodes.append(dict(start=start, count=3*len(faces), delta=node['delta'], group=node['group'],
                              code=node['code'], label=node['label'],
                              box=np.round(np.r_[v.min(axis=0), v.max(axis=0)], 2).tolist(),
                              rgb=[round(int(channel[j:j+2], 16)/255, 3) for j in (0, 2, 4)]))
            start += 3*len(faces)
    archive = dict(view=info['view'], nodes=nodes, buffer=base64.b64encode(b''.join(chunks)).decode())
    movie = base64.b64encode((scratch/(folder.name+'.webm')).read_bytes()).decode()
    (folder/'model.js').write_text(f'setupFilm("{movie}");\nsetupViewer('+
                                   json.dumps(archive, ensure_ascii=False)+');\n')


def header(title, links, path='', theme=''):
    menu = ''.join(f'<a href="{url}">{name}</a>' for name, url in links)
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · PAW LAB</title><link rel="stylesheet" href="{path}paper.css"><link rel="icon" href="data:,">
</head><body style="{theme}"><header class="top"><div class="bar">
<a class="brand" href="{path}index.html">{MARK} PAW LAB</a><nav>{menu}</nav></div></header><main>'''


def tab(header, rows, cls=''):
    top = ''.join(f'<th scope="col">{h}</th>' for h in header)
    body = ''.join('<tr>'+''.join(f'<td>{val}</td>' for val in row)+'</tr>' for row in rows)
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table></div>'


def step(i, title, anchor):
    return f'<section id="{anchor}"><div class="eyebrow">STEP 0{i}</div><h2>{title}</h2>'


def gallery(pictures):
    tiles = ''.join(f'<figure><a href="{file}.png"><img src="{file}.png" alt="{title}" loading="lazy"></a>'
                    f'<figcaption>{title} · 点击放大</figcaption></figure>' for file, title in pictures)
    return f'<div class="three">{tiles}</div>'


def video(n, detail):
    cues = ''.join(f'<button data-seek="{6*j}"><span>00:{6*j:02d}</span>{c[0]}</button>'
                   for j, c in enumerate(CHAPTERS[n-1]))
    return step(1, '看一遍再动手', 'video')+f'''
<div class="filmgrid"><video id="film" controls playsinline preload="metadata" poster="preview.png" aria-label="三维装配和操作视频"></video>
<div class="chapters" aria-label="视频章节">{cues}</div></div>
<p id="film-error" class="warn" hidden>内嵌视频未能播放。请用下方链接在系统播放器打开，并确认已完整解压。</p>
<p class="sub"><a href="operation.mp4">单独播放 MP4</a> · 48 秒 / 中文旁白及字幕 / Blender 三维示意。点击章节可跳转。
分解方向为展示服务，装入方向以第 6 步为准。动画速度不是样机测速。</p>
<div class="duo"><div><h3>照片依据和差异</h3>{detail['ref']}</div>
<div><h3>为什么会动</h3>{detail['idea']}</div></div></section>'''


def viewer(info):
    opts = ''.join(f'<option value="{key}">{key} · {row["label"]}</option>'
                   for key, row in sorted(info['parts'].items()))
    return step(2, '把机构拆开看', 'model')+f'''
<p>拖动旋转，选“内部”隐藏外壳，也可选一件看孔位。三维预览使用装配坐标，打印表使用摆正后的方向。买件为尺寸包络；线束、胶层、部分紧固件和柔性附件已简化。</p>
<div id="stage"><div class="fallback"><span>未加载交互模型，显示静态分解图。请完整解压并启用 JavaScript。</span>
<img src="exploded.png" alt="三维分解图"></div>
<div class="pose-controls"><div class="switches"><button data-pose="whole">整机</button>
<button data-pose="split">分解</button><button data-pose="core">内部</button></div>
<label>单看<select id="part"><option value="">全部零件</option>{opts}</select></label></div>
<canvas width="840" height="520" tabindex="0" aria-label="三维装配图，可拖动或用方向键旋转"></canvas>
<div class="pose-controls"><label>拉开<input id="explode" type="range" min="0" max="170" value="0"></label>
<label>缩放<input id="zoom" type="range" min="65" max="260" value="100"></label>
<output id="view-state"></output></div></div>
{gallery([('feature', '外形细节'), ('exploded', '分解顺序示意'), ('inside', '省略外壳')])}
<p class="sub">Blender 5.3 中打开工程，空格播放；第 1 帧整机、144 帧展开，361–432 帧展示运动件。
右上按 01–07 分组，第 1 帧的零件位置是装配基准。不要把整台连同买件导出打印。</p></section>'''


def purchasing(n, rows, price):
    tools = ('打印前只买 1 套电机、开关、配合件做尺寸确认。先向商家索要尺寸图和在实际供电电压下的转速、扭矩、电流数据。'
             '表内是规格筛选条件，不保证同名商品都装得进。买不到匹配件时，按实物修改座和孔再打样。')
    return step(3, f'需要采购什么 · 约 ¥{price}', 'buy')+f'''
<p>{tools}</p><div class="aside-links"><a download href="采购清单.csv">下载采购清单</a>
<a href="../采购总表.csv">查看七款合表</a></div>{tab(HEAD, rows, 'cost')}
<p class="sub">每行价格是整行小计，不是单价。按小批量散件估算，不含设备、邮费、定制、代打、代焊或试错费用，非商家报价。可打印件和买件分开列。尺寸单位均为 mm。</p>
<div class="tip"><b>术语</b>D 轴＝一侧削平的圆轴，平面对平面传力。ST3×10＝公称直径 3、头下长 10 的塑料用自攻钉。mN·m 是扭矩，不可用堵转扭矩代替持续工作能力。1 N 约等于 102 克物体的重力。</div></section>'''


def printing(n, info, detail):
    rows = []
    for code, row in sorted(info['parts'].items()):
        size = ' × '.join(f'{x:g}' for x in row['size'])
        rows.append([f'<a download href="STL/{code}.stl">{code}</a><br>{row["label"]}'
                     f'<button class="focus-part" data-part="{code}" hidden>单看</button>', row['count'],
                     f'<span class="keep mono"><i class="swatch" style="background:#{row["color"]}"></i>#{row["color"]}</span>',
                     size, row['note']])
    return step(4, '先试孔，再整套打印', 'print')+f'''
<div class="tip"><b>本款先打：</b>{detail['print_first']}。建议平台 {detail['stage']} mm 或更大，按最大件加帽檐核对。整套单件文件都在 STL 子目录。</div>
<div class="aside-links"><a download href="../00_fit.stl">试孔片 STL</a><a download href="打印清单.csv">带三角面数的打印清单</a>
<a download href="STL.zip">本款打印包 ZIP</a></div>
{tab(['按编号下载', '件数', '原色参考', '切片 XYZ / mm', '朝向 / 支撑'], rows, 'print-table')}
<h3>发给代打店</h3>
<p>单件二进制 STL，按毫米、100% 导入，不自动缩放。PETG，0.4 mm 喷嘴，层高 0.16–0.20 mm，外壁 4 圈、顶底各 5 层，普通壳体 25% 填充。旋件 55–65%，小推杆、压盘和 D 轴套加密。夹持件至少 6 圈、40% 填充，层线沿受力臂；支撑勿焊死在导轨里。按线材标签设温，逐件检查切片第一层与悬空层。</p>
<div class="duo"><div><h3>试片怎么读</h3>把半圆缺口放左下，三列由左到右：上排 Ø13.02 / 13.18 / 13.34。下排每列左边 D 孔 Ø3.04 / 3.16 / 3.28，平面距轴心 1.02 / 1.08 / 1.14；右边 ST3 导孔 Ø2.34 / 2.44 / 2.54。中列对应模型。试片只检孔，不检轴承座深度。</div>
<div><h3>本款重点尺寸</h3>{detail['fit']} 先去毛边，过紧按试片差值对指定孔做局部补偿，打印件试配后再批量。调直径 0.10 对应单边 0.05。D 孔必须保留平面，不能拿圆钻通孔。过松或开裂须重印。</div></div>
<p class="sub">HEX 仅作选色参考。白件可合用一种白料，内部不露出的部件可用同材质余料。不要在轴、轨道、咬触面、感应窗或吸盘上喷涂。清点键帽、护套、螺钉等小件，远离宠物和儿童，未完成防拔固定不要试转。</p></section>'''


def electronics(n):
    if n == 2:
        supply = ('先用万用表校验升压板稳压 5 V，确认 SS14 方向。三节电池必须同批同型号；装电池前确认串联极性。'
                  '电脑供电和电池供电不能同时使用。干电池不可充电，长期收纳先取出。')
    else:
        supply = ('S1 是两组联动的三位开关。中位 OFF 全断；一端 RUN 给主控、电机同时供电；另一端 CHG 只把电池接到主控，电机电源必须断开。'
                  '首次请维修店用通断档识别脚位，贴标并验证。请用匹配充电规格、带保护与插头的成品包，不焊电芯、不挤压、不自行并联。'
                  '拨到 CHG 后再接普通 5 V USB，在不燃台面看护充电。拔线后经过 OFF 再进 RUN。鼓包、异味或升温异常立即停用。')
    wiring_svg = '''<div class="wires" aria-label="控制线示意，依主控丝印而非物理排列">
<b>XIAO ESP32C3</b><b>接线</b><b>DRV8833</b>
<span>D2 · 4</span><i style="color:#187561">PWM A</i><span>AIN1</span>
<span>D3 · 5</span><i style="color:#9B5118">PWM A</i><span>AIN2</span>
<span>D10 · 10</span><i style="color:#885087">故障信号</i><span>FLT</span>
<span>GND</span><i>共地</i><span>GND</span></div>'''
    return step(5, '写入程序，断电接线', 'wire')+f'''
<div class="warn"><b>不会焊接时</b>把这一节、采购表和结构图交给电子维修店。只在无电池、无 USB 时改线。主控 3V3 脚不是电机电源；不得把 5 V 送入任何信号脚。电机必须经过驱动板。</div>
<h3>先给单独的开发板写程序</h3>
<ol><li>准备一条能传数据的 USB 线。只连这一块新板，不要接电机、电池和驱动。若已有程序或资料先备份；刷固件会覆盖板上内容。</li>
<li>安装 <a href="https://thonny.org/">Thonny</a>，从 <a href="https://micropython.org/download/ESP32_GENERIC_C3/">MicroPython ESP32_GENERIC_C3</a> 取稳定版完整 <code>.bin</code>，不是 app-bin 或 Pico 的 UF2。若已是匹配的 MicroPython，跳过刷写。</li>
<li>Thonny → 工具 → 选项 → 解释器 → MicroPython (ESP32)。按住 BOOT 再插线，松开；选刚出现的串口。点安装 / 更新固件，选 ESP32-C3 及本地完整固件，起始地址 0，核对板号后写入。完成按 RESET，确认 Shell 出现 <code>&gt;&gt;&gt;</code>。没有该菜单时按上述官方安装页操作或请店家代刷。</li>
<li>下载本款 <a href="main.py" download>main.py</a>。Thonny 先“打开 → 此电脑”打开，再“另存为 → MicroPython 设备 → 根目录”，文件名必须是 <code>main.py</code>。重新打开板内文件确认 <code>KIT = {n}</code>。拔线后才焊接。</li></ol>
<h3>电源先分清</h3><p>{supply}</p>{wiring_svg}
<p>上图只画公共线，完整接线以下表为准。用 <a href="https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/">主控针脚图</a> 和
<a href="https://www.pololu.com/product/2130">驱动逻辑参考</a> 对照实物丝印；示例驱动不保证外形匹配。D 后数字是板上的名字，程序里使用 GPIO 编号。</p>
{tab(['起点', '终点', '怎么核对'], wiring(n))}
<a href="接线表.csv" download>交给维修店的接线表 CSV</a>
<h3>上电前四件事</h3><ol>
<li>拔掉一切电源，用通断档核对每一条线、确认电源正负没有持续短路。热缩绝缘后把导线固定在静止面。信号线避开齿轮、轮缝与螺柱。</li>
<li>请店家先断开电机，使用合适的限流台源验证供电极性、主控 3.3 V 及开关各档，然后断电接电机。板载端子、保险和接头要做实体试摆，严禁顶压电池。</li>
<li>先裸机空载、没有绳和杆。把输出轴隔开，按第 7 步的方式试动；电机反向只换那台电机的两根输出线，不能调换电池正负。</li>
<li>驱动故障脚拉低或程序出现过长采样间隔会锁停；排查后完全断电重启。它不是拉力、堵转、夹爪或缠绕保护。转速是选型与试车目标，PWM 百分比不是实测转速。</li></ol>
<p class="sub">驱动和主板按无排针尺寸装入。照片未提供厂内线路；本方案为替代电路。程序用电脑模拟输入做过逻辑测试，还没有在真实板上烧录或负载验证。</p></section>'''


def assembly(n, detail):
    cards = ''.join(f'<li><h3>{a}</h3><p>{b}</p></li>' for a, b in detail['steps'])
    acceptance = ['确认没有宠物或儿童在场。取下所有临时胶带、支撑和可掉落的碎屑。', *detail['checks'],
                  '停止后完全断电。用手检查外壳、轴套、夹座、软标和电线，没有松动、裂纹、毛边或异常气味。']
    checklist = ''.join(f'<label class="accept"><input type="checkbox">{a}</label>' for a in acceptance)
    lock = ''
    if n in (1, 4, 5, 6):
        lock = ('<div class="tip"><b>传动件需要止付螺钉。</b>请代打店在采购表指定件的 Ø2.50 侧导孔攻 M3×0.5 内螺纹，清屑，'
                '不要给 D 孔攻牙。D 面对正后，从侧孔拧入表中长度的平端无头钉，轻抵轴的平面。螺钉必须埋入外轮廓，'
                '试拉不能脱出，做位置标记，空转后检查回松。未固定不能开机。</div>')
    return step(6, '按顺序合装', 'assemble')+f'''
{gallery([('drive', '传动组件'), ('layout', '电器相对位置，非接线图'), ('exploded', '整套分解')])}
<p>先干装，不要急着上胶。电机座预留单边约 0.275 mm，确认转向、轴肩和线位后，用薄绝缘垫补侧隙并在固定壳接缝少量点粘。胶不得进入轴、散热口和电池包。D 孔以平面对准、能传力且不能轻易拔下为准；可拔脱须重新校孔。自攻钉用短柄手拧，对角逐步收紧，到贴合为止。</p>
{lock}<ol class="steps">{cards}</ol></section>'''+step(7, '空场操作与验收', 'operate')+f'''
<div class="tip"><b>操作</b>{detail['use']}</div>
<p>先隔开旋转区，检查脱离接头。由短到长做 5 秒、30 秒、完整工作段测试；先停机再测温。任何异常先拨总开关到断开位，确认静止，拆电再排障。不要用手捏住转轴制造堵转。</p>
<div class="flex"><h3>需要你实际完成的检查</h3><output id="done"></output></div>{checklist}
<p class="sub">勾选只在本页临时显示，不是检测记录。<a download href="试装记录.csv">下载空白试装记录</a>，把测量值、条件和处理方法记下来。</p>
<div class="warn"><b>排障</b>{detail['fault']}</div>
<p>清洁前断电，干布清灰，切勿浸水。每次试车后收好绳、软标和小件。此表只能帮助你筛查机械问题，不能替代防夹、防吞、防缠绕、电池及长期可靠性测试。</p></section>'''


def plot(folder):
    with (folder/'trace.csv').open(encoding='utf-8-sig') as f:
        rows = csv.reader(f)
        xlab, ylab = next(rows)
        x, y = np.array(list(rows), dtype=float).T
    low, high = min(0., y.min()), max(0., y.max())
    coords = ' '.join(f'{83+600*(a-x.min())/(x.max()-x.min()):.2f},{214-169*(b-low)/(high-low):.2f}'
                      for a, b in zip(x, y))
    lines = ''.join(f'<line x1="83" y1="{214-169*i}" x2="686" y2="{214-169*i}" stroke="#dbe2e3"/>'
                    f'<text x="72" y="{219-169*i}" text-anchor="end">{low+(high-low)*i:.3g}</text>'
                    for i in (0, .25, .5, .75, 1))
    ticks = ''.join(f'<text x="{83+600*i}" y="241" text-anchor="middle">{x.min()+(x.max()-x.min())*i:.3g}</text>'
                    for i in (0, .25, .5, .75, 1))
    return f'''<svg class="plot" role="img" aria-label="{ylab} 随 {xlab} 变化" viewBox="0 0 730 285">
<text x="83" y="22">{ylab} · 标称计算</text>{lines}{ticks}
<polyline fill="none" stroke="var(--dark)" stroke-width="2.4" stroke-linejoin="round" points="{coords}"/>
<text x="384" y="271" text-anchor="middle">{xlab}</text></svg>'''


def evidence(folder, info, report):
    metrics = ''.join(f'<div class="box"><span>{k}</span><b>{v:g}</b></div>' for k, v in report['metrics'].items())
    ratios = [[name]+[f'{a:g}' for a in row] for name, row in report['ratios'].items()]
    dims = [(label, cases, f'{dist:.3f}', f'{test:g}',
             f'{dist-.2:.3f}' if dist > .20 else f'{dist-.2:.3f} · 可能干涉')
            for label, cases, dist, test in info['sweeps']]
    ranges = [(key, f'{lo:g} 至 {hi:g}', f'{(lo+hi)/2:g}',
               str(report['fault'].get(key, '同标称'))) for key, (lo, hi) in report['ranges'].items()]
    n, pairs = info['checked']
    return step(8, '机械稳定性 · 计算证据', 'test')+f'''
<p><b>这些是设计筛选，不是实物通过证书。</b>外观图没有公差、材料试验、负载和电机曲线。本节使用下表假设；拿到实物后先对照各项范围，超出时不适用。没有做有限元、实物疲劳、跌落、堵转或宠物安全认证。</p>
<h3>网格与间隙</h3>
<p>对本款 {len(info['parts'])} 种 STL 导出后回读，核验单个封闭正体积、法线一致、没有零面积面、尺寸与落床高度。对 {n} 个打印件和采购件实体做初始位置包围盒筛选，{pairs} 对候选做实体求交，未发现体积超过 0.02 mm³ 的非预期重叠。装饰、线束、软附件及部分紧固件不在该结论内。</p>
{tab(['实际模型扫掠项', '姿态数', '最小间隙 mm', '筛选下限 mm', '两面各多 0.10 后'], dims)}
<p class="sub">最后一列是简单的敏感性检查：两个相对面都向间隙内偏 0.10 mm，不是成型公差保证。只查表内离散姿态；未模拟整机所有柔性件、装入路径和动态变形。螺钉按光杆或螺纹小径包络表示，未计算牙纹强度。</p>
<h3>受力与运动</h3><p>{report['note']}</p>
<div class="three">{metrics}</div>{plot(folder)}
<p>随机范围内 <b>{report['passed']} / {report['n']}</b> 组达标；所有输入上下限的组合中 <b>{report['edge_pass']} / {report['corners']}</b> 组达标。
每个输入独立均匀抽样，固定种子 {report['seed']}。另外故意设置 1 组越界条件，观察何时会失败。抽样达标率不是产品成功概率。</p>
{tab(['判据', '标称比值', '范围内最小', '越界工况', '范围内未达标数'], ratios)}
<p>比值是能力除以需求（或上限除以计算值）。≥1 才满足对应筛选条件；越界列小于 1 的项目表示失效风险。最小值越接近 1，实物校准越重要。扭矩指带负载可持续提供的转矩，而非堵转数字。</p>
{tab(['影响量', '假设范围', '标称', '越界输入'], ranges)}
<div class="aside-links"><a download href="load_cases.csv">每组输入及结果 CSV</a><a download href="trace.csv">曲线原始点</a>
<a href="bench.json">计算摘要</a><a href="assembly.json">几何记录</a><a href="../source/bench.py">仿真源码</a></div></section>'''


def guide(n, folder, scratch):
    info = json.loads((folder/'assembly.json').read_text(encoding='utf-8'))
    report = json.loads((folder/'bench.json').read_text(encoding='utf-8'))
    encode_scene(folder, info, scratch)
    title, category, slug, dark, pale = TITLES[n-1]
    detail = DETAILS[n]
    count = sum(v['count'] for v in info['parts'].values())
    rows = materials(n)
    price = sum(r[3] for r in rows)
    save_csv(folder/'采购清单.csv', HEAD, rows)
    save_csv(folder/'接线表.csv', ['起点', '终点', '说明'], wiring(n))
    save_csv(folder/'试装记录.csv', ['日期', '项目', '实测或观察', '处理 / 复验', '验收人'],
             (['', a, '', '', ''] for a in ['尺寸样片', '紧固防脱与防夹', '空载电流与转向', *detail['checks'],
                                             '连续运行、表面温升与磨耗', '断电后复查']))
    nav = [('全部款式', '../index.html'), ('三维', '#model'), ('采购', '#buy'), ('打印', '#print'),
           ('接线', '#wire'), ('组装', '#assemble'), ('操作', '#operate'), ('仿真', '#test')]
    page = header(title+' · '+category, nav, '../', f'--dark:#{dark};--pale:#{pale}')+f'''
<div class="hero"><div><div class="eyebrow">0{n} / {slug} · R1</div><h1>{title}<span>{category}</span></h1>
<p>{detail['scale']}<br>{len(info['parts'])} 种 · 共 {count} 件打印件　/　散件约 ¥{price}</p>
<span class="pill">{detail['level']}</span> <span class="pill">台架试制</span>
<div class="actions"><a class="btn primary" href="#video">看操作视频</a><a class="btn" href="#model">旋转拆看</a></div>
<div class="aside-links"><a href="STL.zip" download>打印包</a><a href="{folder.name}.blend" download>Blender</a>
<a href="采购清单.csv" download>采购表</a><a href="main.py" download>程序</a></div></div>
<a href="preview.png"><img alt="{category} 三维装配渲染" src="preview.png"></a></div>
<div class="warn"><b>本版只用于无人、无宠物的隔离台架，由成人看护。</b> {detail['risks']}
照片没有标尺和拆机证据，尺寸是按可采购件反推的设计值。未实物试印、试装或带电测试。</div>
{video(n, detail)}{viewer(info)}{purchasing(n, rows, price)}{printing(n, info, detail)}{electronics(n)}
{assembly(n, detail)}{evidence(folder, info, report)}
</main><footer><div class="flex"><a href="../index.html">← 七款目录</a>
<a href="../重建说明.txt">工程与复算说明</a><button onclick="print()">打印 / 存为 PDF</button>
<a href="../{KITS[n%7]}/说明书.html">下一款 · {TITLES[n%7][0]} →</a></div>
PAW LAB　/　{slug}　·　R1　　打印版不含视频与交互，保留整个目录可离线播放。</footer>
<script src="../viewer.js"></script><script src="model.js"></script></body></html>'''
    (folder/'说明书.html').write_text(page, encoding='utf-8')
    card = f'''<a class="card" style="--dark:#{dark};--pale:#{pale}" href="{folder.name}/说明书.html">
<img src="{folder.name}/preview.png" alt="{category}" width="400" height="400" style="height:auto">
<div><small>0{n} / {slug}</small><h3>{title}</h3><p>{category}</p><p class="sub">{detail['scale']}</p>
<div class="flex"><span class="pill">{detail['level']}</span><strong>{count} 件 · ¥{price} →</strong></div></div></a>'''
    return card, [(category, *r) for r in rows], (f'<a href="{folder.name}/说明书.html#test">{category}</a>',
                    sum(a[1] for a in info['sweeps']), report['passed'], report['edge_pass'],
                    min(v[1] for v in report['ratios'].values()),
                    '、'.join(k for k, v in report['ratios'].items() if v[2] < 1))


def build(scratch):
    cards, rows, results = [], [], []
    for n, key in enumerate(KITS, 1):
        tile, costs, stats = guide(n, ROOT/key, scratch)
        cards.append(tile)
        rows.extend(costs)
        results.append(stats)
    save_csv(ROOT/'采购总表.csv', ['产品', *HEAD], rows)
    page = header('七款逗猫玩具试制手册', [('选款', '#kits'), ('第一次做', '#first'), ('仿真总览', '#bench'),
                                        ('工程说明', '重建说明.txt')])+f'''
<div class="intro"><div class="eyebrow">Paw Lab / Prototype series 01–07</div>
<h1>七款逗猫玩具<br>从一块试孔片开始。</h1>
<p>先选一款，拖动三维模型看清零件，再对照视频、采购表和接线图动手。每份说明书都能离线使用。第一次建议从「云轨」的无动力辅轮开始，不用先接电。</p>
<div class="actions"><a class="btn primary" href="01_moving_line/说明书.html">从云轨开始 →</a>
<a class="btn" download href="00_fit.stl">下载试孔片</a><a class="btn" download href="采购总表.csv">七款采购表</a></div></div>
<div class="warn"><b>工程原型，不是已验证成品。</b>根据 30 张参考图与七份介绍做比例重建；没有原厂尺寸、拆机或测力数据。下列为设计和仿真，不代表实物可用。只在隔离台架试制，不要直接给猫玩，更不能无人值守。</div>
<div class="grid" id="kits">{''.join(cards)}</div>
<section id="first"><div class="eyebrow">First build</div><h2>先少买，先少印</h2>
<div class="three"><div class="box"><b>01　先试孔</b>把试孔片交给代打店，先配合实际电机、螺钉和轴承。试片不算进套件数量。</div>
<div class="box"><b>02　再打样</b>每款有独立编号、摆正的 STL、颜色和建议方向。按毫米 100% 导入，先打一套传动副。</div>
<div class="box"><b>03　最后通电</b>让维修店复核选型和接线。先不装绳、毛球、杆，低速短时间运行。保留实测记录，超限先停机。</div></div>
<p>共 43 种生产 STL，按数量打印 61 件。各款预算已经计入估计耗材分摊，购齐七款约 ¥{sum(x[4] for x in rows)}，不是购买建议或实时报价。电机、传感器、插座和电池包按外形包络建模，先向卖家索要尺寸图。</p>
<p>六款用受保护成品电池包配主控 Type-C；抓地鼠款用三节 AA。甜筒只放软线，滚动球为差速双半球加尾舱，门夹仅低位试块，猫头仅水平吸附。这些是为可装配和风险控制做的改动。</p></section>
<section id="bench"><div class="eyebrow">Bench / Calculations</div><h2>哪些地方最值得先测</h2>
<p>每款 512 组独立抽样，另取所有参数端点组合，以及一个标称和一个故意越界的反例。临界比值越接近 1，估算裕量越小。点击产品读假设和逐组数据。</p>
{tab(['产品', '扫掠姿态', '抽样达标', '端点达标', '最小比值', '越界时失效项'], results)}
<p>汇总：{sum(r[1] for r in results)} 个扫掠姿态；{sum(r[2] for r in results)} / 3584 组抽样、{sum(r[3] for r in results)} / 1408 组端点满足所列计算判据。此处不含实测，不能换算成故障率。重点试配：甜筒止挡已增加 0.5 mm 让位，14 mm 行程内最小间隙由 0.15 提至 0.325 mm。云轨要实测绳的中垂，红豆要实测胎面抓地与制动。</p>
</section></main><footer><div class="flex"><span>PAW LAB　/　七款试制手册 · R1</span><a href="重建说明.txt">重新生成和复算</a></div>
完整解压后打开本页。视频为自建三维模型的操作示意，非实物演示。参考图与原有工程均未改动。</footer></body></html>'''
    (ROOT/'index.html').write_text(page, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('scratch', type=Path)
    build(parser.parse_args().scratch.resolve())
