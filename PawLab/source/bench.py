"""Deterministic, reduced-order mechanical tests. Nothing here is a hardware measurement."""
import json
import math
from itertools import product

import numpy as np
import trimesh

from motion import belt_path, travel
from parts import ROOT, KITS, save_csv, spin

G = 9.81
N = 512
SEED = 47325


def inertia(folder, code):
    mesh = trimesh.load_mesh(folder/'STL'/(code+'.stl'))
    # mm^5 to kg m^2, homogeneous PETG at 1270 kg/m^3; all rotors print on axis.
    return mesh.moment_inertia[2, 2]*1.27e-12


def cases(ranges, fault):
    rng = np.random.default_rng(SEED)
    values = {}
    corners = np.array(list(product(*ranges.values())))
    for i, (name, (lo, hi)) in enumerate(ranges.items()):
        mid = .5*(lo+hi)
        values[name] = np.r_[mid, rng.uniform(lo, hi, N), corners[:, i], fault.get(name, mid)]
    return values


def col(x):
    return x[:, None]


def track(folder):
    spans = {}
    for n in (2, 3, 4):
        points = [(0, 0), (800, 0), (800, 600), (0, 600)][:n]
        spans[n] = float(np.linalg.norm(np.diff(belt_path(points), axis=0), axis=1).sum())
    ranges = {'预紧N': (.30, .48), '摩擦系数': (.38, .65), '单辅轮阻力矩mNm': (.12, .29),
              '布标g': (.35, .75), '轴加速时间s': (.38, .64), '杯抗拔N': (7, 13),
              '可用扭矩mNm': (10, 16)}
    fault = {'摩擦系数': .095, '预紧N': .15, '单辅轮阻力矩mNm': .85, '杯抗拔N': 1.5}
    p = cases(ranges, fault)
    t = np.linspace(0, 4.8, 481)
    vel = .19*np.clip(t/col(p['轴加速时间s']), 0, 1)*np.clip((4.8-t)/.55, 0, 1)
    acc = np.gradient(vel, t, axis=1)
    equiv = (.74*(inertia(folder, 'A3_drum')/.0225**2+3*inertia(folder, 'B3_drum')/.0155**2)
             +.00185*spans[4]/1000+p['布标g']/1000)
    drag = 3*p['单辅轮阻力矩mNm']/15.5+.018
    demand = col(drag)+acc*col(equiv)
    peak = abs(demand).max(axis=1)
    tension = p['预紧N']
    pull = 2*tension*np.tanh(p['摩擦系数']*math.pi/4)
    sag = (1.85*G*.8**2/8+p['布标g']*G*.8/4)/tension
    checks = {'轮槽不滑': pull/peak, '电机扭矩': p['可用扭矩mNm']/(peak*22.5),
              '中垂≤10mm': 10/sag, '抗掀': p['杯抗拔N']*.012/((1.415*tension+peak)*.062)}
    metrics = {'峰值牵引 N': peak, '可用牵引 N': pull, '中垂 mm': sag, '驱动峰值 mN·m': peak*22.5}
    note = ('矩形 800×600 mm，四轮外公切线，主轮保守取 90° 包角；轮子取实心惯量的 74%，'
            '绳 1.85 g/m，最高 0.19 m/s。牵引上限 2T·tanh(μθ/2)，惯性含 I/r²；'
            '中垂按均布自重和跨中软标叠加。吸盘有效力臂假定 12 mm，拉力高 62 mm。'
            '两点间距 800、再加直角边 600、再闭合为矩形时，绳中心线工作长度分别约 '
            + ' / '.join(f'{s:.1f}' for s in spans.values())+' mm；不是无张力裁绳长度。')
    return ranges, fault, p, checks, metrics, ('时间 s', t, '牵引力 N', demand[0]), note


def contact_check():
    from followers import burrow
    kit = burrow()
    cam, side, pin = [kit.shapes[kit.prints[n]['index']] for n in ('B5_cam', 'B6_slide', 'B7_lifter')]
    largest = 0
    for vertical, part in ((False, side), (True, pin)):
        for a in range(-32, 33):
            target = float(travel(a, vertical))
            track = spin(cam, (45 if vertical else 0)-a)
            # Bracket the actual contact of the faceted solids instead of assuming a point follower.
            lo, hi = target-.10, target+.10
            for _ in range(7):
                pos = .5*(lo+hi)
                follower = part.translate((0, 0, pos) if vertical else (pos-13, 0, 0))
                if (track ^ follower).volume() > 1e-6:
                    lo = pos
                else:
                    hi = pos
            if hi >= target+.099 or lo <= target-.099:
                raise ValueError(('cam contact outside tolerance', vertical, a))
            largest = max(largest, abs(hi-target))
    return largest


def burrow(folder):
    deviation = contact_check()
    ranges = {'转速rpm': (9, 16), '横簧N每mm': (.011, .017), '竖簧N每mm': (.009, .013),
              '初压N': (.045, .075), '导轨阻力N': (.009, .023), '接触摩擦': (.09, .19),
              '可用扭矩mNm': (32, 46)}
    fault = {'导轨阻力N': .082, '接触摩擦': .43, '可用扭矩mNm': 16}
    p = cases(ranges, fault)
    angle = np.arange(0, 360, .5)
    omega = col(p['转速rpm']*math.pi/30)
    total = np.full((len(omega), len(angle)), 2.2)+1000*inertia(folder, 'B5_cam')*omega/.42
    margin = np.full(len(omega), np.inf)
    for i in range(8):
        vert = i % 2 == 1
        x = travel(angle-45*i, vert)
        v = np.gradient(x, np.radians(angle))
        a = np.gradient(v, np.radians(angle))*omega**2
        normal = col(p['初压N'])+x*col(p['竖簧N每mm' if vert else '横簧N每mm'])
        resist = col(p['导轨阻力N'])+.0035*np.abs(a)/1000
        margin = np.minimum(margin, (normal/resist).min(axis=1))
        force = normal+resist+(.0035*G if vert else 0)
        radius = 58 if vert else 31+x
        total += force*(np.abs(v)+col(p['接触摩擦'])*(radius+v**2/radius))
    peak = total.max(axis=1)
    checks = {'电机扭矩': p['可用扭矩mNm']/peak, '弹簧可靠跟随': margin}
    metrics = {'峰值 mN·m': peak, '回位力比': margin}
    note = (f'实心 B5 惯量，0.42 s 加速，底环等损耗 2.2 mN·m。8 根从动件各按 3.5 g；'
            '半余弦轮廓，横程 13、竖程 12 mm，45° 交错。逐项累加 |F·ds/dθ| 和接触摩擦，'
            '回程不抵消；用预压对比导轨阻力与惯性。另在升程前后对实体二分求接触点 130 次，'
            f'相对圆头包络的最大偏差 {deviation:.3f} mm。没有验证绒毛堵孔或磨耗。')
    return ranges, fault, p, checks, metrics, ('凸轮角度 °', angle, '阻力矩 mN·m', total[0]), note


def sundae(folder):
    ranges = {'绳径mm': (.68, .86), '导线摩擦N': (.025, .09), '压簧N每mm': (.010, .016),
              '软头g': (1.5, 3.5), '排线填充率': (.44, .66), '压并高mm': (2.55, 3.05),
              '可用扭矩mNm': (6, 9), '收绳mm': (400, 500)}
    fault = {'压并高mm': 4.0, '导线摩擦N': .46, '收绳mm': 2900, '排线填充率': .35, '绳径mm': .98}
    p = cases(ranges, fault)
    progress = np.linspace(0, 1, 351)
    length = col(p['收绳mm'])*progress
    r = np.sqrt(5.8**2+(length+120)*col(p['绳径mm']**2/(4*8.8*p['排线填充率'])))
    squeeze = np.maximum(0, 14-(col(p['收绳mm'])-length))
    line_force = col(p['导线摩擦N']+.001*G*p['软头g'])+col(p['压簧N每mm'])*(squeeze+1)
    torque = r*line_force+.35+inertia(folder, 'I5_spool')*45*1000
    peak = torque.max(axis=1)
    checks = {'轮缘留2mm': 13/r[:, -1], '未压并': 3.5/p['压并高mm'], '回收力矩': p['可用扭矩mNm']/peak}
    metrics = {'满卷半径 mm': r[:, -1], '峰值 mN·m': peak, '压簧增能 mJ': p['压簧N每mm']*112}
    note = ('手持向下、软头受重力牵引；Ø11.6 芯、8.8 mm 宽、轮缘半径 15 mm，留底线 120 mm。'
            '按绳截面积与排线率积分卷径；末段人工限位 14 mm，初压 1 mm，压缩后空间 3.5 mm。'
            '扭矩含 0.35 mN·m 摩擦和 45 rad/s² 加速；不模拟抛射，不假定能自动识别收满。')
    return ranges, fault, p, checks, metrics, ('回收进度 %', progress*100, '收线矩 mN·m', torque[0]), note


def comet(folder):
    ranges = {'整机kg': (.132, .187), '速度m每s': (.095, .165), '检测m': (.085, .135),
              '延时s': (.062, .130), '制动m每s2': (.60, 1.1), '质心后偏mm': (8, 15),
              '胎摩擦': (.49, .7), '托脚摩擦': (.065, .119), '可用扭矩mNm': (14, 21)}
    fault = {'速度m每s': .22, '检测m': .03, '延时s': .2, '胎摩擦': .24, '托脚摩擦': .36}
    p = cases(ranges, fault)
    t = np.linspace(0, .75, 751)
    v = col(p['速度m每s'])
    coast = np.clip(t-col(p['延时s']), 0, v/col(p['制动m每s2']))
    d = np.minimum(t, col(p['延时s']))*v+coast*v-.5*col(p['制动m每s2'])*coast**2
    mass = p['整机kg']
    rear = p['质心后偏mm']/52
    resistance = p['托脚摩擦']*rear*mass*G+.012
    yaw = .052*resistance+.042**2*mass*7
    fw = .5*(resistance+.045*mass*G+.55*mass)
    force = np.maximum(fw, yaw/.021)
    tau = force*40.6+inertia(folder, 'C4_wheel')*1000*.55/.0406
    checks = {'停车余量10mm': p['检测m']/(d[:, -1]+.01), '转向抓地': .5*p['胎摩擦']*mass*G*(1-rear)/force,
              '单轮扭矩': p['可用扭矩mNm']/tau, '前翻边界': p['质心后偏mm']*G/(40.6*p['制动m每s2'])}
    metrics = {'停止距离 mm': d[:, -1]*1000, '单轮峰值 mN·m': tau, '停车净余 mm': 1000*(p['检测m']-d[:, -1])}
    note = ('从传感头到平直白墙，感应与输出延迟后匀减速。轮距 21、托脚距轴 52、胎半径 40.6 mm。'
            '按质心后偏分配法向力；偏航回转半径 42 mm，目标角加速度 7 rad/s²，起步 0.55 m/s²，'
            '滚阻系数 0.045、拖尾 0.012 N。转向需左右轮反转，干涉检查每个 7.5° 重复纹距取 15 姿态。'
            '制动和转向是试验要求，不是实测值；未模拟沙发、台阶、背面障碍、黑镜面或转弯轨迹。')
    return ranges, fault, p, checks, metrics, ('时间 s', t, '前进距离 mm', d[0]*1000), note


def bounce(folder):
    ranges = {'夹簧工作拉力N': (19, 24), '垫摩擦': (.48, .69), '整机kg': (.222, .313),
              '弹绳N每m': (1.1, 1.75), '绳端g': (3.6, 6.3), '阻尼Ns每m': (.018, .032),
              '可用扭矩mNm': (6, 12)}
    fault = {'夹簧工作拉力N': 9, '垫摩擦': .19, '整机kg': .36, '阻尼Ns每m': .004, '弹绳N每m': .28}
    p = cases(ranges, fault)
    dt = .002
    t = np.arange(0, 24, dt)
    rpm = np.interp(t, np.arange(0, 25, 2), [0, 48, 65, 32, 49, 66, 0, 0, 61, 31, 59, 45, 0])
    phase = np.cumsum(rpm)*dt*math.pi/30
    path = np.sqrt(.032**2+.011**2-.000704*np.sin(phase))
    rate = np.gradient(path, dt)
    mass, k = .001*p['绳端g'], p['弹绳N每m']
    x0 = mass*G/k
    x, v = x0.copy(), np.zeros_like(x0)
    high, low = x.copy(), x.copy()
    peak = np.zeros_like(x)
    trace = []
    for a, b in zip(path, rate):
        load = np.maximum(0, k*(x+a-path[0])+p['阻尼Ns每m']*(v+b))
        v += (G-load/mass)*dt
        x += v*dt
        high, low = np.maximum(x, high), np.minimum(x, low)
        peak = np.maximum(peak, load)
        trace.append(1000*(x[0]-x0[0]))
    holding = 2*p['垫摩擦']*p['夹簧工作拉力N']*67/169
    tau = 11*peak+1.2+inertia(folder, 'D4_crank')*4000
    checks = {'垂直夹持含1.5倍裕量': holding/(1.5*(G*p['整机kg']+peak)),
              '曲柄力矩': p['可用扭矩mNm']/tau, '摆幅上限55mm': .055/(high-low)}
    metrics = {'软端峰峰 mm': 1000*(high-low), '最大绳力 N': peak, '估算摩擦保持 N': holding}
    note = ('仅竖夹 54 mm 厚低位试块，夹簧力臂 67、垫中心距轴 169 mm，载荷加 1.5 倍系数。'
            '11 mm 偏心、32 mm 出绳导距；弹绳只受拉。用半隐式欧拉法积分 m·x″=mg−max(0,k·伸长+c·速度)，'
            '2 ms 步长、24 s 变速 0–66 rpm；力矩另计 1.2 mN·m 阻力及盘惯量。'
            '不含横夹倾覆、挂钩疲劳、冲击和塑料蠕变。不能据此悬挂在人或宠物上方。')
    return ranges, fault, p, checks, metrics, ('时间 s', t[::8], '绳端位移 mm', np.asarray(trace)[::8]), note


def perch(folder):
    ranges = {'预紧N': (45, 63), '整机kg': (.32, .49), '载荷N': (.12, .35),
              '模量MPa': (920, 1550), '摩擦系数': (.42, .67), '绒球g': (3.2, 6.8),
              '可用扭矩mNm': (9, 15)}
    fault = {'预紧N': 11, '载荷N': 2.5, '摩擦系数': .14, '绒球g': 32}
    p = cases(ranges, fault)
    thick = np.arange(10, 61, 1)
    f = p['预紧N']
    resist = col(f)*(.012+col(p['摩擦系数'])*thick/1000)
    moment = p['整机kg']*G*.05+p['载荷N']*.273
    stress = 2.4*6*f*35/(45*14**2)
    deflect = f*35**3/(3*p['模量MPa']*45*14**3/12)
    torque = .001*G*(29.8*p['绒球g']+15*7)+1.5+inertia(folder, 'E7_hub')*12000
    checks = {'防翻力矩含1.5倍裕量': resist.min(axis=1)/(1.5*moment),
              '梁应力限值7MPa': 7/stress, '挠度限值0.35mm': .35/deflect,
              '转臂扭矩': p['可用扭矩mNm']/torque}
    metrics = {'最薄桌抗翻 N·m': resist[:, 0], '根部弯应力 MPa': stress, '挠度 mm': deflect,
               '转臂峰值 mN·m': torque}
    note = ('桌厚每毫米取样。夹持正压力需实测，假定法向力中心最多错开 12 mm；桌缘到重心、外载分别按 50、273 mm。'
            '根部简化为 45×14 mm 有效梁，长 35 mm，应力集中系数假设 2.4；7 MPa 是筛选值而非材料保证。'
            '软棒 7 g，臂偏角 12°，重力臂 29.8 mm；附加损耗 1.5 mN·m。未计桌板变形、螺母压溃和长期蠕变。')
    return ranges, fault, p, checks, metrics, ('桌厚 mm', thick, '抗翻裕量比', resist[0]/(1.5*moment[0])), note


def mimi(folder):
    ranges = {'头端g': (1.7, 3.3), '双端质量差g': (0, .4), '杆径mm': (1.75, 1.86),
              '弹性模量GPa': (1.25, 2.1), '转速rpm': (26, 51), '单杯剪切N': (1.2, 2.7),
              '可用扭矩mNm': (11, 20)}
    fault = {'头端g': 9, '双端质量差g': 5, '杆径mm': 1.35, '转速rpm': 90, '单杯剪切N': .12}
    p = cases(ranges, fault)
    t = np.linspace(0, 5, 1001)
    speed = np.interp(t, [0, .45, 1.72, 2.17, 2.46, 2.91, 4.55, 5], [0, 1, 1, 0, 0, -1, -1, 0])
    omega = col(p['转速rpm']*math.pi/30)*speed
    total = inertia(folder, 'F3_turntable')+inertia(folder, 'F4_smile')
    total += 2*(p['头端g']*.001*.175**2+.00062*.115**2)
    torque = np.gradient(omega, t, axis=1)*col(total)*1000+np.sign(omega)*2.4
    peak = abs(torque).max(axis=1)
    bend = (.001*p['头端g']+.00024)*G*.144**3/(3*p['弹性模量GPa']*1e9*math.pi*(p['杆径mm']*.001)**4/64)
    lateral = .001*p['双端质量差g']*.175*(omega**2).max(axis=1)
    checks = {'末端离地≥35mm': (.124-.017-.035)/bend,
              '吸盘抗剪': 2*p['单杯剪切N']/(lateral+peak/24), '启停扭矩': p['可用扭矩mNm']/peak}
    metrics = {'估算下垂 mm': bend*1000, '换向峰值 mN·m': peak, '偏心横力 N': lateral}
    note = ('仅水平釉面试验；双头中心半径 175 mm，柔杆等效悬长 144 mm，按小挠度梁估静垂。'
            '双端等重近似求惯量，质量差另求离心不平衡。取 F3、F4 实心惯量，0.45 s 升降速，'
            '另加 2.4 mN·m 损耗，双杯中心距 48 mm。大挠度越界仅标风险，不预测真实位移。'
            '无玻璃立吸、碰撞和软杆疲劳结论。')
    return ranges, fault, p, checks, metrics, ('时间 s', t, '换向扭矩 mN·m', torque[0]), note


def run():
    for key, model in zip(KITS, (track, burrow, sundae, comet, bounce, perch, mimi)):
        folder = ROOT/key
        ranges, fault, inputs, checks, metrics, trace, note = model(folder)
        margin = np.array(list(checks.values()))
        corners = 2**len(ranges)
        if not np.isfinite(margin).all() or margin.shape != (len(checks), N+corners+2):
            raise ValueError((key, 'invalid result', margin.shape))
        passed = margin.min(axis=0) >= 1
        labels = ['标称']+[f'抽样{i+1}' for i in range(N)]+[f'边界{i+1}' for i in range(corners)]+['越界']
        columns = {**inputs, **metrics, **checks}
        save_csv(folder/'load_cases.csv', ['工况', *columns, '是否全达标'],
                 ([name, *(round(float(a[i]), 6) for a in columns.values()), '是' if passed[i] else '否']
                  for i, name in enumerate(labels)))
        xname, x, yname, y = trace
        save_csv(folder/'trace.csv', [xname, yname], np.stack([x, y], axis=1).round(6))
        results = dict(seed=SEED, n=N, passed=int(passed[1:N+1].sum()), nominal=bool(passed[0]),
                       corners=corners, edge_pass=int(passed[N+1:-1].sum()),
                       ranges=ranges, fault=fault, note=note,
                       metrics={k: round(float(v[0]), 4) for k, v in metrics.items()},
                       ratios={k: [round(float(v[0]), 4), round(float(min(v[1:-1])), 4),
                                   round(float(v[-1]), 4), int(sum(v[1:-1] < 1))]
                               for k, v in checks.items()})
        print(key, results['passed'], results['ratios'], results['metrics'])
        (folder/'bench.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        if not passed[0] or passed[-1]:
            raise AssertionError((key, 'check nominal design and adverse control', passed[0], passed[-1]))


if __name__ == '__main__':
    run()
