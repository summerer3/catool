"""Differential hollow rolling drums around a fixed centre keel."""
import math
import numpy as np

from parts import (Kit, RED, CLEAR, INK, MILK, RY, cyl, box, slab, lock_flat,
                   CS, ring, radial, profiled, dshaft, bridge, xiao, push,
                   slide, n20, battery, axle, drum, ann, pipe, egg)


def tread():
    sections = []
    for angle in np.arange(0, 360, 1.25):
        bump = .84*(.5+.5*math.cos(math.radians(48*angle)))**2
        contour = [(35, 3.7), (37.5, 3.7), (38.5+bump, 4.6), (38.5+bump, 8),
                   (36.55, 8.35), (36.55, 12.65), (37.9+bump, 13)]
        for x in (15, 17, 20, 23, 26, 28.5, 31):
            contour.append((math.sqrt(40**2-x*x)+bump, x))
        contour.extend([(24.3, 31.7), (5, 31.7), (5, 29.5), (23.5, 29.5),
                        (26.6, 27), (30.8, 22), (33.65, 16), (34.5, 13.2),
                        (34.5, 8), (35, 7)])
        sections.append([radial(r, angle, z) for r, z in contour])
    return (profiled(sections)+cyl(6.4, 29, 38.5))-dshaft(28, 40)


def comet():
    k = Kit(4, (0, 15, -3), 191, 59, 29)
    # In the axle frame +Y is aft; both wheels and their shafts turn independently.
    keel = CS([[(-47, -8), (-20, -19), (-17, -29.6), (18, -29.6), (24, -14),
                (42.7, -10), (42.7, 6), (27, 8), (-23, 8), (-46, 5)]])
    keel = keel.extrude(5.4).translate((0, 0, -2.7)).rotate((90, 0, 90))
    pedal = box(0, 50, -10.5, 13, 12, 5)
    pedal += box(0, 52, -23.8, 5, 11, 25.5, 1.8)
    pedal += box(0, 52, -34, 9, 13, 6, 2)
    k.buy('PTFE 圆滑托脚', egg((0, 52, -38.8), (4.2, 6.1, 1.8)), MILK, (0, 0, -17), 'base')
    tray = slab(55, 29, -12, 10, 5, 0, 55)-box(0, 55, 3, 49, 23.8, 24, 1.4)
    tray -= xiao(k, (-10, 69.5, .5), (0, 0, 180), (-9, 12, 17), wall=3.2)
    tray -= slide(k, (10, 69.5, -.8), (-90, 0, 0), (15, 15, 18))
    tray += box(-11, 56, -5.85, 15, 17, 6.7, .6)
    cap = slab(55, 29, 10, 11.5, 5, 0, 55)+box(0, 55, 11.65, 52, 26, 2.9, 1.4)
    cap -= push(k, (11, 50.5, 13), color=RED, delta=(0, 0, 31))
    for x in (-23.3, 23.3):
        for y in (45.2, 64.8):
            tray += cyl(3.7, -10, 10, x, y)
            tray -= cyl(1.22, 2.5, 11, x, y)
            cap -= cyl(1.73, 9, 14, x, y)
            k.buy('上盖螺钉头', cyl(2.7, 13.2, 14.5, x, y), MILK, (0, 0, 24), 'cover')
    tray += box(0, 73, -7.5, 14, 12, 8, 2)-cyl(2.85, -13, 2, 0, 74.4)
    keel = keel+pedal+(tray-box(0, 37, 0, 60, 8.6, 30))
    keel -= box(0, 41, -2.6, 3.2, 9, 6)
    keel -= box(2, 27.8, -2.5, 2, 31, 5.5)
    for y in (12, -12):
        keel -= axle(2, -5, 5, y, -2)
    nose = box(0, -47.8, -1, 21, 12, 16, 2)-box(0, -50.8, -1, 16.8, 13, 11.6)
    keel = (keel+nose)-box(0, -49.3, -1, 16.8, 10, 11.6)
    keel -= box(0, -32, 0, 3.2, 25, 4)
    k.buy('红外反射模块', box(0, -46.8, -1, 16, 4, 10, .5), INK, (0, -25, 4), 'circuit')
    for x in (-3.6, 3.6):
        k.buy('红外对管', drum(2.55, -53.6, -48.8, x, -1),
              '6A2243' if x < 0 else '91D7EF', (0, -25, 4), 'circuit')
    bridge(k, (7, 0, -18.5), RY, (18, 0, -15))
    battery(k, (-7.5, 0, -18.35), (90, 0, 90), (-20, 0, -15))
    for side in (-1, 1):
        rot = (0, side*90, 0)
        n20(k, (side*27.75, 0, 0), rot, (side*16, 0, 0))
        mount = slab(14.9, 13, 2, 26, 1.8)-slab(12.55, 10.55, 1, 28, .5)
        mount -= box(0, -6, 5, 7, 4, 8)
        keel += mount.rotate(rot)
    arm = ann(45.5, 41.5, -5, 5, 180) ^ box(40, 20, 0, 26, 40, 20)
    arm += axle(20, 40, 43.5)-axle(17, 41.9, 44.5)
    tab = box(29.8, 39, 0, 7, 13, 10, 1.4)
    tab -= box(24, 44, 0, 7.7, 8, 13)
    arm += tab-axle(1.76, 22, 35, 44, 0)
    keel -= axle(1.2, -34, -21, 44, 0)+axle(1.2, 21, 34, 44, 0)
    spine = k.part('C1_keel', '固定龙骨和尾舱', keel, CLEAR, (0, 0, -4), 'case',
                   (0, 90, 0), note='侧放，支撑电机座、尾舱和脚；去除所有线槽支撑')
    k.part('C2_lid', '尾舱盖', cap, CLEAR, (0, 0, 24), 'cover')
    wheel = tread()
    for side in (1, -1):
        yoke = k.part('C3_yoke', '透明侧护架', arm.rotate((0, 180 if side == -1 else 0, 0)),
                      CLEAR, (side*57, 0, 4), 'cover', (0, -90, 0),
                      note='侧耳平面落床，帽檐 8 mm，圆盘和悬弧下树支撑')
        rot = (0, side*90, 0)
        motion = 'right' if side > 0 else 'left'
        drum_shell = lock_flat(k, wheel, 34.7, 5, 6.4, (side*34, 0, 0), motion, rot=rot)
        wheel_part = k.part('C4_wheel', '纵纹空心半球', drum_shell, RED,
                            (side*34, 0, 0), 'rotor', (0, side*90, 0), motion,
                            '开口向上，中心轴套周围支撑，内孔禁支撑；侧孔 Ø2.5 攻 M3×0.5')
        tire = k.buy('硅胶胎圈', ring(38.6, 2, 10.5, 144).rotate(rot), RED, (side*34, 0, 0),
                     'rotor', motion)
        enclosed = [k.shapes[j] for j, node in enumerate(k.nodes)
                    if node['group'] == 'circuit' and node['check']]
        k.sweep(motion+' 半球 / 龙骨、电装与护架',
                ((wheel_part+tire).rotate((a, 0, 0)) for a in np.arange(0, 7.5, .5)),
                spine+yoke+sum(enclosed[1:], enclosed[0]), .36)
    tail = [(0, 74, -7), (-3, 80, -20), (-13, 85, -34), (-23, 95, -38),
            (-36, 100, -38), (-52, 99, -38), (-73, 95, -38), (-81, 98, -38),
            (-90, 108, -38), (-92, 120, -38), (-88, 130, -38), (-76, 137, -38)]
    k.lure('短编织尾', pipe(tail, 2.5, 16), RED, (0, 23, 0), 'tail')
    return k
