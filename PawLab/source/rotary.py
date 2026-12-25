"""Guide drums and the balanced cat-head rotor."""
import math
import numpy as np

from motion import belt_path, CENTRES
from parts import (Kit, M, CS, CREAM, MILK, MINT, STEEL, RX, FLIP, ZERO, cyl,
                   box, ann, lock_flat, drum, egg, lathe, arc, union, spin, pipe, radial,
                   slab, place, dshaft, post, screw_hole, n20, sleeve, push, pir,
                   slide, xiao, bridge, battery, suction)


def dcase(r, front, corner, inset):
    circles = [CS.circle(r-inset, 112)]
    circles.extend(CS.circle(corner-inset, 48).translate((x, -front+corner))
                   for x in (-r+corner, r-corner))
    return CS.batch_hull(circles)


def drum_case(k, main, i):
    r, front, corner = (39, 59, 10) if main else (28, 41, 8)
    code = 'A' if main else 'B'
    blue = '93B6EA'
    well = 30 if main else 21.5
    def layer(inset, z, h):
        return dcase(r, front, corner, inset).extrude(h).translate((0, 0, z))
    outer = M.batch_hull([layer(1.4, 3.2, .3), layer(0, 5.5, 35),
                          layer(1.6, 44.5, .4), layer(2.5, 45.2, .3)])
    shell = outer-layer(2.7, 0, 40)-cyl(well, 43, 48, n=112)
    bottom = layer(.65, 0, 3.2)-suction(k, 0, 0, 22 if main else 18)
    for x, y in [(u*(r-7), -front+7) for u in (-1, 1)]+[
            radial(r-6, t)[:2] for t in (49, 131)]:
        shell += post(x, y, 3.2, 41)
        bottom -= screw_hole(x, y, 0, 3.2)
    if main:
        shell = (shell+sleeve(19, 1).translate((0, 0, 40)))-cyl(3.5, 39, 46)
        n20(k, (0, 0, 40))
        shell -= push(k, (0, -45, 45.5), color=MILK)
        shell -= cyl(1.3, 39, 48, 0, -36)
        k.buy('状态灯', cyl(1.1, 36, 45.2, 0, -36), '44C2BC', (0, 0, 18), 'cover')
        shell -= xiao(k, (-16, -59, 20), delta=(-18, -26, -6), wall=3.3)
        shell -= slide(k, (14, -59, 16), RX, (24, -20, -9))
        battery(k, (0, -24, 8), delta=(0, -20, -16))
        bridge(k, (19, -21, 24), delta=(26, 0, 0))
        bottom += (slab(37.8, 24.7, 3, 6.5, 2, 0, -24)-slab(34.9, 22, 2, 7, 1, 0, -24))
        bottom += box(-16, -45, 10, 15, 15, 13.8, .7)
        bottom += box(24, -21, 12.15, 8, 10, 18.5, .6)
    else:
        shell -= cyl(2.22, 39, 46)
    base = k.part(code+'1_sole', '主机底托' if main else '辅机底托', bottom, MILK,
                  (0, 0, -17), 'base')
    housing = k.part(code+'2_shell', '主机蓝壳' if main else '辅机蓝壳', shell, blue,
                     (0, 0, 8), 'case', FLIP, note='蓝壳倒放；沉台、柱头与侧孔局部支撑')
    move = 'pulley'+str(i)
    if main:
        path = [(0, 44), (27, 44), (28.5, 45.5), (28.5, 48.5), (27.8, 49.5),
                (21.4, 52), (20.5, 52), (20.5, 58), (21.4, 58), (21.4, 61),
                (22, 63), (24.8, 65.5), (29.7, 67.8), (31, 69),
                *arc(29.5, 70, 1.7, -25, 120), (25.7, 69.4), (21, 66.8),
                (16.6, 65.4), (11, 65.3), (8.1, 66.1), (5.3, 67.5), (2, 68.3), (0, 68.4)]
        wheel = lock_flat(k, lathe(path)-dshaft(43, 51.4), 47, 10, 29, (0, 0, 26), move)
        k.buy('成品硅胶平圈', ann(21.5, 20.5, 52.15, 57.85, 128), CREAM,
              (0, 0, 35), 'rotor', move)
    else:
        path = [(6.59, 44), (19.4, 44), (20.3, 45), (20.3, 47),
                (19.5, 48), (14.5, 52), (14.5, 59), (15.4, 61),
                (19.9, 63.6), *arc(20.1, 65, 1.45, -55, 124),
                (16.2, 64.1), (10.5, 62.35), (6.59, 62), (6.59, 57),
                (4.65, 57), (4.65, 49), (6.59, 49)]
        wheel = lathe(path)
        for z in (44, 57):
            k.buy('624ZZ', ann(6.5, 2, z, z+5), STEEL, (0, 0, z-29), 'rotor')
        for a, b in ((43, 44), (49, 57), (62, 63)):
            k.buy('内圈隔套', ann(3, 2.1, a, b), STEEL, (0, 0, a-29), 'rotor')
        k.buy('M4×28 低头轴栓', cyl(1.96, 35, 63)+cyl(3.8, 63, 65.5),
              MILK, (0, 0, 49), 'rotor')
        k.buy('防松螺母', cyl(4, 35, 40, n=6)-cyl(2.04, 34, 41), STEEL, (0, 0, -3))
    wheel = k.part(code+'3_drum', '主动杯轮' if main else '双轴承导轮', wheel,
                   MILK, (0, 0, 26), 'rotor', motion=move,
                   note='喇叭口向上，底部孔内禁支撑，外翻边树支撑'+
                   ('；侧孔深处 Ø2.5 攻 M3×0.5' if main else ''))
    if i < 2:
        k.sweep(code+' 杯轮转一周 / 蓝壳', (spin(wheel, a) for a in range(0, 360, 5)),
                housing, .89)
        k.gap(code+' 底托 / 杯轮', base, wheel, 19)


def moving_line():
    k = Kit(1, (0, -6, 30), 422, 21, 32)
    for i, (x, y) in enumerate(CENTRES):
        start = len(k.nodes)
        drum_case(k, i == 0, i)
        for j in range(start, len(k.nodes)):
            k.shapes[j] = spin(k.shapes[j], 0 if i < 2 else 180).translate((x, y, 0))
    path = belt_path()
    k.lure('示意闭环 · 展示缩距', pipe(path, 1), 'FFF7E7', (0, 0, 26))
    k.lure('布绒标', egg((0, -94.99, 55), (8, 8, 8)), 'FFAF52', (0, 0, 26), 'flag')
    return k


def flower(shape):
    def warp(v):
        pts = np.copy(v)
        rad = np.hypot(v[:, 0], v[:, 1])
        depth = np.clip((rad-39)/10, 0, 1)
        pts[:, :2] *= (1+.042*depth*np.cos(6*np.arctan2(v[:, 1], v[:, 0])))[:, None]
        return pts
    return shape.warp_batch(warp)


def mimi():
    k = Kit(7, (0, 0, 59), 335, 43, 26)
    pink = 'FFADB2'
    lower = flower(lathe([(0, 0), (48, 0), (51, 1.3), (52, 3.2), (0, 3.2)], 216))
    outer = flower(lathe([(0, 3.2), (52, 3.2), (53, 4.8), (53.3, 12),
                          (52.5, 17), (51, 22), (48.8, 26.3), (46, 30), (42, 33.6),
                          (37, 36.4), (33, 37.4), (19, 38.5), (0, 38.5)], 216))
    inner = lathe([(0, 0), (47, 0), (47, 19), (43, 25), (36, 30), (29, 32),
                   (18, 32), (18, 29), (0, 29)])
    shell = outer-inner
    shell = shell+sleeve(20, 1.3).translate((0, 0, 30))-slab(12.55, 10.55, 8, 30, .45)
    shell = shell-cyl(3.48, 29, 34)-cyl(16.13, 32.5, 42)
    for x in (-24, 24):
        lower -= suction(k, x, 0, 20)
    for x in (-31, 31):
        for y in (-25, 25):
            shell += post(x, y, 3.2, 29.8)
            lower -= screw_hole(x, y, 0, 3.2)
    # Flat insert at the nose for the USB socket, sensor and slide.
    shell = (shell+box(0, -46.9, 13.1, 49.5, 9.2, 19.5, 2.3))-box(0, -57.6, 12, 60, 12, 30)
    shell -= box(0, -41.2, 13.5, 48.5, 10.8, 22)
    shell -= xiao(k, (-14.6, -51.5, 13), delta=(-24, -22, 0), wall=5.3)
    shell -= pir(k, (0, -51.5, 13), RX, (0, -26, 0))
    shell -= slide(k, (14.6, -51.5, 13), RX, (25, -20, 0), depth=5.3)
    lower += box(-14.6, -35.5, 6.45, 15, 16, 6.8, .5)
    battery(k, (0, 27, 8), delta=(0, 26, -10))
    lower += slab(38, 25, 3, 6, 2, 0, 27)-slab(35, 22, 2, 7, 1, 0, 27)
    bridge(k, (13, -23, 6), delta=(14, -28, -8))
    n20(k, (0, 0, 30))
    k.part('F1_foot', '花瓣吸盘底板', lower, MINT, (0, 0, -16), 'base')
    base = k.part('F2_peony', '南瓜纹固定座', shell, MINT, ZERO, 'case', FLIP,
                  note='顶面朝下，曲面和探头口树支撑，轴承孔留净')
    k.buy('6804ZZ', ann(16, 10, 32.5, 39.5), STEEL, (0, 0, 13), 'rotor')
    hub = lathe([(0, 32.9), (9.92, 32.9), (9.92, 39.65), (11.3, 39.65),
                 (11.3, 40.55), (32.7, 40.55), (33.55, 41.5), (33.55, 44.2), (0, 44.2)])-dshaft(32, 41)
    contour = [(33.55, 44.2), (33.5, 51), (33.1, 56), (32.1, 61.2),
               (30.4, 65.2), (27.8, 69), (24, 72.5), (19, 75.3), (13, 77), (7, 78), (0, 78.3)]
    head = lathe(contour+[(0, 75.5), (12, 74), (21, 70.7), (26.7, 65),
                          (29.8, 58), (30.55, 51), (30.55, 44.2)])
    for side in (-1, 1):
        ear = M.batch_hull([egg((side*x, y, z), size, 32) for x, y, z in
                            [(15, 0, 72), (26.6, 0, 68), (21.7, -.3, 81.6)]
                            for size in [(4.4, 3.4, 3.5) if z < 80 else (2.6, 2.3, 2.7)]])
        head += ear
        for y in (-11, 11):
            head += post(24*side, y, 44.2, 66, 9.5, 3.9)
            hub -= screw_hole(24*side, y, 40.55, 44.2, 2.05)
        holder = box(0, side*23, 48.5, 11, 12, 10, 1.2)
        hub = (hub+holder)-drum(2.05, -31, 31, 0, 49)
        head -= drum(4.05, -39, 39, 0, 49)
        adapter = lathe([(1.88, 17.5), (1.88, 34), (3.65, 34), (3.65, 45),
                         (3.2, 46), (1.07, 46), (1.07, 17.5)], 64)
        # A separate socket screws into neither the stationary base nor the bearing.
        adapter = place(adapter, (0, 0, 49), (-90*side, 0, 0))
        k.part('F5_socket', '出杆护套', adapter, MINT, (0, side*25, 39), 'rotor',
               (-90*side, 0, 0), 'cat', '宽端向下，贯孔不支撑')
        pts = [(0, side*(18+157*t), 49+68*max(0, (t-.2)/.8)**1.7)
               for t in np.linspace(0, 1, 24)]
        k.lure('包覆柔杆', pipe(pts, .92), 'E7DEDF', (0, side*25, 39), 'cat')
        k.lure('短绒球', egg(pts[-1], (17, 17, 17)), 'FF9EBA' if side == -1 else 'FFE28C',
               (0, side*25, 39), 'cat')
    def face(x, z, off=.1):
        r = np.interp(z, [p[1] for p in contour], [p[0] for p in contour])
        return (x, -math.sqrt(r*r-x*x)-off, z)
    lines = [egg(face(0, 58.2), (1.75, .9, .92), 28)]
    for s in (-1, 1):
        lines.append(pipe([face(s*(7+9*t), 62.5+2.2*math.sin(math.pi*t))
                           for t in np.linspace(0, 1, 12)], .66))
        lines.append(pipe([face(s*3.5*t, 57.5-1.3*math.sin(math.pi*t))
                           for t in np.linspace(0, 1, 8)], .52))
        for j in (-1, 1):
            lines.append(pipe([face(s*(18+t*4), 58+j*(.7+.7*t)) for t in (0, .5, 1)], .42))
        lines.append(pipe([face(s*(5+t*23), 46+7*math.sqrt(t))
                           for t in np.linspace(0, 1, 17)], .61))
    head += union(lines)
    for x in (-5, 0, 5):
        head -= pipe([(x, y, 78.45-.009*x*x-.012*y*y) for y in range(-12, 9, 2)], .97)
    hub = k.part('F3_turntable', '双臂转盘', hub, pink, (0, 0, 26), 'rotor',
                 motion='cat', note='轴套朝下，盘底树支撑；D 孔清空')
    head = k.part('F4_smile', '浮雕猫头', head, pink, (0, 0, 58), 'cover',
                  motion='cat', note='开口朝下，耳尖朝上；内部和横孔树支撑')
    k.sweep('双臂转盘 / 固定座', (spin(hub, a) for a in range(0, 360, 4)), base, .3)
    k.gap('猫头 / 薄荷座', head, base, 5)
    return k
