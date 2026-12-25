"""Two cam tracks and a captive, low-force line dispenser."""
import math
import numpy as np

from motion import lift
from parts import (CS, Kit, CREAM, MILK, INK, STEEL, GOLD, SKY, RX, RY, FLIP,
                   cyl, ann, axle, arc, slab, box, lathe, drum, egg, spin, pipe,
                   radial, union, coil, place, dshaft, post, screw_hole, sleeve, n20,
                   push, slide, xiao, battery, bridge, profiled)


def cam():
    face = profiled([[radial(r, a, z) for r, z in ((52, 8.5), (64, 8.5), (64, h), (52, h))]
                     for a in range(360) for h in (10+12*lift(a),)])
    profile = [radial(31+13*lift(angle), angle)[:2] for angle in range(360)]
    radial_cam = CS([profile]).extrude(30).translate((0, 0, 8.5))-cyl(17.5, 8, 40)
    base = cyl(65, 5, 9, n=180)+cyl(7, 8, 13.3)
    for i in range(8):
        base -= spin(cyl(5.7, 4, 10, 40, 0), i*45+22.5)
    return (base+face+radial_cam)-place(dshaft(0, 10.95), (0, 0, 16.5), FLIP)


def burrow():
    k = Kit(2, (0, 0, 27), 266, 25, 27)
    matcha = 'BACE86'
    sole = lathe([(0, 0), (97, 0), (100, 1), (101.5, 3.2), (0, 3.2)], 192)
    rim = lathe([(97.5, 3.2), (101.5, 3.2), (102.7, 6), (104, 18.6),
                 (103, 21), (100, 24), (80.65, 25), (80.65, 21.8),
                 (97.5, 21)], 224)
    fin = CS([[(81, 24), (100, 23.4), (99, 24.6), (81, 30.5)]])
    fin = fin.extrude(1.5).rotate(RX).translate((0, .75, 0))
    rim += union(spin(fin, j*90+a) for j in range(4) for a in np.linspace(13, 77, 28))
    lid = lathe([(77, 24), (80, 24), (80, 44), (79.6, 47), (76.2, 52.5),
                 (74.6, 53.4), (55, 54.5), (45, 54), (36, 52.4), (0, 52.4),
                 (0, 49.4), (36, 49.4), (46, 50.6), (72.7, 50),
                 (77, 44.5)], 192)
    for a in range(0, 360, 90):
        x, y, _ = radial(70.6, a+23)
        lid += post(x, y, 3.2, 51, r=3.9)
        sole -= screw_hole(x, y, 0, 3.2)
        u, v, _ = radial(94, a+14)
        rim += post(u, v, 3.2, 22.3)
        sole -= screw_hole(u, v, 0, 3.2)
        arch = box(79, 0, 26.5, 13, 21, 28, 5)
        lid -= spin(arch, a)
        groove = pipe([radial(58, t, 54.32) for t in np.linspace(a-14, a+14, 18)], 1.08)
        lid -= groove
        # Enclosed straight guide with the spring between the square shoulder and the stop.
        rail = box(61, 0, 39.5, 30, 13, 23)
        rail = rail-box(57, 0, 34, 26, 8.65, 8.65)-axle(2.8, 69, 77, 0, 34)
        lid += spin(rail, a)
        b = a+45
        boss = cyl(11.6, 33, 51.2, 58)
        lid += spin(boss, b)
        cone = place(lathe([(0, 29), (4.08, 29), (4.08, 46), (11.25, 52.5),
                            (11.85, 55.5), (0, 55.5)]), (58, 0, 0))
        lid -= spin(cone, b)
    for a in (45, 135, 225):
        # Three individual AA holders outside the cam perimeter.
        cradle = slab(60, 20, 3, 6.5, 1, 0, -84)-slab(57.5, 17.8, 2.5, 7, 1, 0, -84)
        sole += spin(cradle ^ cyl(97, 2.5, 7, n=180), a+90)
        k.buy('单节 AA 座', spin(box(0, -84, 4.5, 57, 17, 1.8), a+90), INK, (0, 0, -15), 'circuit')
        k.buy('5 号电池', spin(axle(7.25, -25.25, 25.25, -84, 12.7), a+90),
              '81A0B3', (0, 0, -15), 'circuit')
        k.detail('电池正端', spin(axle(7.3, 17, 25, -84, 12.7), a+90), GOLD, (0, 0, -15), 'circuit')
    rim -= push(k, (0, -103.9, 13), RX, matcha, (0, -12, 0), 'case')
    rim -= slide(k, (103.7, 0, 12), (90, 0, 90), (18, 0, 0), depth=6.8)
    xiao(k, spin_point((-9, -95, 7), 45), (0, 0, 45), (0, -23, -8), wall=2)
    bridge(k, spin_point((14, -82, 7), 45), (0, 0, 135), (24, -8, -8))
    k.buy('稳压模块 5V', box(-82, 0, 7, 16, 21, 5, .8), '3A7A8C', (-29, 0, -6), 'circuit')
    for x in (-13, 13):
        lid += post(x, 0, 44.6, 50, 6, 3.5)
    mount = place(sleeve(26, 2.5), (0, 0, 16.5), FLIP)
    mount += slab(33, 8, 42, 44.6, 2.8)-slab(13, 8.5, 41, 45)
    for x in (-13, 13):
        mount -= cyl(1.72, 41, 46, x)
    n20(k, (0, 0, 16.5), FLIP, (0, 0, 21))
    k.part('B1_chassis', '带电池定位底盘', sole, MILK, (0, 0, -27), 'base')
    k.part('B2_fins', '放射齿裙边', rim, MILK, (0, 0, 2), 'case',
           note='齿向上，内挑檐下局部支撑')
    hood = k.part('B3_eight', '八口导向盖', lid, matcha, (0, 0, 76), 'cover',
                  note='顶面朝上，四柱落床加帽檐；内顶和横槽用可拆支撑')
    cup = k.part('B4_saddle', '倒挂电机座', mount, MILK, (0, 0, 12), 'drive',
                 note='小轴孔朝下，耳片下支撑')
    k.buy('PTFE 止推环', ann(21, 15, 3.2, 5), CREAM, (0, 0, -6), 'base')
    rotor = k.part('B5_cam', '双轨凸轮', cam(), 'F3AC5E', (0, 0, 4), 'rotor',
                   motion='cam', note='平底向下；两条轨道不可留支撑痕')
    slider = cyl(3.95, 30.1, 37.9, 34.95)+box(42, 0, 34, 14, 7.9, 7.8)
    slider = slider+axle(2.5, 48.8, 77, 0, 34)-axle(1.18, 69, 78, 0, 34)
    pin = lathe([(0, 10), *arc(0, 13.6, 3.6, -86, 0), (3.6, 14), (5.85, 14),
                 (5.85, 16.3), (3.73, 16.3), (3.73, 40), (1.35, 40), (1.35, 32),
                 (0, 32)], 64).translate((58, 0, 0))
    for i in range(4):
        a = i*90
        b = a+45
        offset = 13 if not i else 0
        shift = radial(12, a, 37)
        rise = radial(6, b, 32)
        k.part('B6_slide', '横向推杆', spin(slider.translate((offset, 0, 0)), a),
               MILK, shift, 'rotor', motion='side'+str(i), note='方块平贴，细杆下局部支撑')
        k.part('B7_lifter', '竖直顶杆', spin(pin, b), MILK, rise, 'rotor', FLIP,
               'lift'+str(i), '软标孔向下，加帽檐；肩部留支撑')
        k.buy('横回位簧', spin(place(coil(3.12, 20.5-offset, 8, .175),
                                    (49.25+offset, 0, 34), RY), a), STEEL, shift,
              'rotor', 'springH'+str(i))
        k.buy('竖回位簧', spin(place(coil(4.65, 16.2, 8, .16), (58, 0, 16.55)), b),
              STEEL, rise, 'rotor', 'springV'+str(i))
        k.lure('软羽片', spin(egg((90+offset, 0, 34), (15, 4, 3.3)), a), CREAM,
               shift, 'side'+str(i))
        k.lure('顶孔软标', spin(egg((58, 0, 46), (2.9, 2.9, 7)), b), CREAM, rise, 'lift'+str(i))
    k.sweep('凸轮 / 固定盖及电机座', (spin(rotor, a) for a in range(0, 360, 3)), hood+cup, .55)
    k.sweep('横推杆 / 导轨全程', (slider.translate((s, 0, 0)) for s in np.linspace(0, 13, 27)),
            hood, .25)
    k.sweep('顶杆 / 导管全程', (spin(pin.translate((0, 0, s)), 45) for s in np.linspace(0, 12, 25)),
            hood, .25)
    return k


def spin_point(p, angle):
    x, y, z = p
    return radial(math.hypot(x, y), angle+math.degrees(math.atan2(y, x)), z)


def sundae():
    k = Kit(3, (0, 0, 113), 269, 28, 16)
    blush = 'FF8895'
    shell = lathe([(19.8, 3.2), (20.4, 4), (22.8, 98), (23.4, 102), (25, 105),
                   (28.6, 107), (33, 109.5), (36, 113), (37.5, 117), (38.1, 122),
                   (38.1, 148), (39.9, 149.6), (40.4, 152.3), (39.8, 154), (38.8, 155),
                   (35.2, 155), (35.2, 120), (33.9, 116), (31, 112), (0, 112), (0, 108),
                   (18.8, 108), (20, 98), (17.8, 3.2)])
    shell -= cyl(4.1, 106, 115, 0, 9)
    texture = union(CS.circle(.88, 16).translate((20.52, 0)).extrude(87, 48, twist, (1.106, 1.106))
                    .rotate((0, 0, i*36)).translate((0, 0, 11))
                    for twist in (145, -145) for i in range(10))
    shell += texture-box(0, -23, 83, 14, 10, 43, 2.7)
    foot = lathe([(0, 0), (18, 0), (19.1, .6), (19.8, 1.8), (19.8, 3.2), (0, 3.2)])
    for x in (-15, 15):
        shell += post(x, 0, 3.2, 14, 9)
        foot -= screw_hole(x, 0, 0, 3.2)
    foot -= xiao(k, (0, -7.6, 0), RX, (0, -12, -18), 3.5)
    foot -= slide(k, (0, 6.5, 0), FLIP, (0, 9, -19), depth=3.5)
    battery(k, (8.7, 0, 47), RY, (28, 0, -26))
    bridge(k, (-9, 0, 45), RY, (-26, 0, -26))
    for z in (72, 92):
        y = -22.3 if z == 72 else -22.85
        shell -= push(k, (0, y, z), RX, SKY, (0, -23, 0), 'case', False)
        cap = box(0, y-2.28, z, 7.5, 3.6, 14.8, 1.75)
        cap += drum(2.9, y-1.1, y-.4, 0, z)
        k.part('I2_paddle', '蓝色按键帽', cap, SKY, (0, -23, 0), 'case', (-90, 0, 0),
               note='背面小圆台朝下，圆边支撑')
    # The motor slides in after the spool. The far cheek limits axial drift.
    stand = place(sleeve(21, 2.15), (-6, -8, 132), RY)
    stand += box(-15, -8, 118.3, 18, 14, 12, 1)
    stand += box(11, -8, 123, 3, 16, 22, 1)
    stand += slab(41, 25, 112, 114.8, 2, -7, -6) ^ cyl(30, 111, 116)
    pegs = [(-18, 3), (-7, 3)]
    for x, y in pegs:
        stand -= cyl(1.72, 111, 116, x, y)
        shell += cyl(3.65, 102.5, 109, x, y)
        shell -= cyl(1.22, 103, 113, x, y)
    n20(k, (-6, -8, 132), RY, (-28, 0, 16))
    reel = lathe([(0, -3), (14.5, -3), (15, -2.5), (15, -1.5),
                  (5.8, -1.5), (5.8, 7.3), (15, 7.3), (15, 8.3),
                  (14.5, 8.8), (0, 8.8)], 96)
    reel = place(reel-dshaft(-4, 5.7)-cyl(.85, 6, 10, 9), (0, -8, 132), RY)
    # A captive nozzle, not a free projectile. Spring is installed from below.
    top = lathe([(35.6, 155), (36, 157), (35.4, 162), (33.3, 167),
                 (29.5, 172), (24, 176.7), (18, 180), (11, 182), (0, 182.8),
                 (0, 178.8), (10, 178.8), (17, 176.5), (23, 173.6),
                 (28, 169.1), (31.7, 163), (33.1, 155)])
    cx = 2.65
    top += cyl(9.4, 157.5, 181.6, cx)
    top = top-cyl(6.95, 153, 178.5, cx)-cyl(4.19, 175, 190, cx)
    seat = slab(37, 16, 155, 157.5, 4.5, cx)-cyl(1.7, 154, 159, cx)
    for s in (-1, 1):
        x = cx+s*13.7
        top += post(x, 0, 157.5, 178.75, 10, 4.7)
        top -= cyl(1.22, 157, 167, x)
        seat -= cyl(1.72, 154, 158, x)
    for a in (10, 130, 250):
        x, y, _ = radial(31, a)
        shell += post(x, y, 143, 155, 1, 4.7)+spin(box(33, 0, 149, 6, 7, 12), a)
        shell -= cyl(1.22, 145, 157, x, y)
        top += cyl(4.4, 155, 161, x, y)
        top = top-cyl(1.75, 153, 180, x, y)-cyl(3.33, 159.2, 180, x, y)
        k.buy('罩内低头螺钉', cyl(3, 159.2, 161, x, y), blush, (0, 0, 68), 'cover')
    # Follow the dome, not a flat decal.
    swirl = []
    for t in np.linspace(0, 1, 80):
        radius = 12+14*t
        z = np.interp(radius, [11, 18, 24, 29.5], [182, 180, 176.7, 172])
        swirl.append(radial(radius, 65+t*455, z+.41))
    top += pipe(swirl, 1.37, 16)
    guide = lathe([(1.4, 175), (6.46, 175), (6.46, 177.85), (3.86, 177.85),
                   (3.86, 203), (5, 203), (5, 205), (4.2, 205.6), (1.4, 205.6)], 80)
    guide = guide.translate((cx, 0, 0))
    body = k.part('I1_waffle', '菱纹蛋筒杯', shell, CREAM, (0, 0, -11), 'case',
                  note='握柄底朝下，加 8 mm 帽檐；肩部与内平台支撑')
    k.part('I3_port', '底部接口板', foot, CREAM, (0, 0, -32), 'base')
    frame = k.part('I4_cradle', '卷扬支架', stand, MILK, (0, 0, 13), 'drive',
                   note='脚板向下，电机横孔可拆支撑')
    bobbin = k.part('I5_spool', '带穿线孔卷筒', reel, SKY, (24, 0, 18), 'rotor', (0, -90, 0),
                    'reel', '轴孔向下，轮缘下支撑')
    dome = k.part('I6_cream', '草莓旋纹罩', top, blush, (0, 0, 68), 'cover',
                  note='开口朝下，内部树支撑，导筒清空')
    k.part('I7_eye', '止挡及穿线座', seat, MILK, (0, 0, 29), 'drive')
    slider = k.part('I8_tip', '防脱伸缩嘴', guide, SKY, (0, 0, 51), 'rotor',
                    motion='tip', note='大法兰向下，孔内禁支撑')
    k.buy('低力压簧', coil(5.05, 17, 7, .17, 157.75).translate((cx, 0, 0)),
          STEEL, (0, 0, 38), 'rotor', 'pop')
    k.detail('卷线示意', place(ann(9, 5.9, -1.35, 7.2), (0, -8, 132), RY), SKY, (24, 0, 18),
             'rotor', 'reel')
    k.lure('软线', pipe([(cx, 1, 132), (cx, 0, 154), (cx, 0, 214)], .42), SKY, (0, 0, 51), 'thread')
    k.lure('无硬芯绒球', egg((cx, 0, 220), (14, 14, 14)), SKY, (0, 0, 52), 'puff')
    k.sweep('卷筒 / 框架与壳', (place(bobbin.translate((0, 8, -132)), (0, -8, 132), (a, 0, 0))
                            for a in range(0, 360, 4)), frame+body, .55)
    k.sweep('喷嘴回程 / 罩内壁', (slider.translate((0, 0, -s)) for s in np.linspace(0, 14, 29)),
            dome, .30)
    return k
