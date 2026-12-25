"""Pivot clamp with a captive crank, and a table clamp with an angled ferrule."""
import numpy as np

from parts import (Kit, CS, CREAM, MILK, BLUE, ORANGE, INK, STEEL, GOLD, RX, RY, FLIP,
                   ZERO, axle, lock_flat, arc, battery, box, bridge, coil, cyl, drum, dshaft,
                   egg, lathe, n20, pipe, pir, place, push, radial, ring, rod, slab,
                   slide, sleeve, spin, union, xiao, xz)


def bowed_arm():
    points = []
    for controls in (((20, 27), (49, 42), (57, 70), (38, 99)),
                     ((38, 99), (55, 125), (53, 153), (36, 169))):
        a, b, c, d = np.array(controls)
        points.extend((1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
                      for t in np.linspace(0, 1, 22))
    disks = [CS.circle(8, 40).translate(p) for p in points]
    curve = CS.batch_hull(disks[:2])
    for first, second in zip(disks[1:], disks[2:]):
        curve += CS.batch_hull([first, second])
    curve += CS.circle(39.8, 120)
    curve += CS.batch_hull([CS.circle(6, 40).translate((x, 67)) for x in (33, 44)])
    curve -= CS.circle(32.54, 120)+CS.circle(2.3, 44).translate((33, 67))
    arm = xz(curve, -12.25, -.35)
    arm += box(40.5, -2.25, 168.6, 13.5, 20, 20, 3)
    arm -= box(31.5, -3, 169, 7, 27, 31)
    arm -= cyl(1.65, -42, -31, 0, -6.3)
    return arm-axle(1.22, 33, 44, 0, 169)


def bounce():
    k = Kit(5, (0, 0, 48), 346, 24, 11)
    hy = (-90, 0, 0)
    barrel = place(lathe([(29, -13), (32, -13), (32, 12.7), (35, 12.7),
                          (35, 15.4), (29, 15.4)]), ZERO, hy)
    barrel += drum(30, 11, 13.6)
    barrel += place(sleeve(20, 2.6), (0, 11, 0), hy)
    barrel -= drum(3.5, 9, 15)
    barrel -= drum(2.6, 9, 15, 0, 23)
    barrel -= cyl(1.15, -35, -28.9, 0, -6.3)
    n20(k, (0, 11, 0), hy, (0, -18, 0))
    battery(k, (-17.4, -6.9, -.6), (90, 0, 90), (-15, -24, 0))
    bridge(k, (18, -3, 0), RY, (17, -26, 0))
    front = place(lathe([(0, -29), (30, -29), *arc(30, -24, 5, -85, 0),
                         (35, -13), (30.1, -13), (30.1, -25.7), (0, -25.7)]), ZERO, hy)
    front -= xiao(k, (0, -29, 14), delta=(0, -47, 0), wall=3.6)
    front -= slide(k, (0, -29, -21.8), RX, (0, -47, 0), depth=3.7)
    front -= push(k, (0, -29, -10), RX, BLUE, (0, -47, 0))
    front += ring(6.4, .63, 29).rotate(RX).translate((0, 0, -10))
    back = place(lathe([(29.8, 15.4), (35, 15.4), (35, 28.6),
                        *arc(30.5, 28.6, 4.5, 0, 90), (0, 33.1), (0, 29.5),
                        (29.8, 29.5)]), ZERO, hy)
    for a in (42, 138, 222, 318):
        x, z, _ = radial(25.8, a)
        barrel += drum(3.86, -20, 22, x, z)
        barrel = barrel-drum(1.22, -21, -9, x, z)-drum(1.22, 11, 23, x, z)
        front = front-drum(1.74, -32, -23, x, z)-drum(3.25, -31, -27.3, x, z)
        back = back-drum(1.74, 27, 37, x, z)-drum(3.25, 31.4, 37, x, z)
        k.buy('前端低头螺钉', drum(3, -28.95, -27.32, x, z), BLUE, (0, -47, 0), 'cover')
        k.buy('后端低头螺钉', drum(3, 31.42, 33, x, z), BLUE, (0, 55, 0), 'cover')
    back -= cyl(2, -39, -26, 0, 24.7)
    flutes = union(spin(box(12.5, 0, 33, 18.5, 1.45, 1.6, .66), a) for a in range(0, 360, 24))
    back += flutes.rotate(hy)
    axle_housing = k.part('D1_pivot', '承轴电机筒', barrel, ORANGE, ZERO, 'case', hy,
                          note='电机开口向上，柱端及环肩支撑')
    front_cap = k.part('D2_panel', '蓝色充电端盖', front, BLUE, (0, -47, 0), 'cover', hy,
                       note='开口向下，平环落床，内顶和开关孔支撑')
    rear_cap = k.part('D3_flute', '放射纹曲柄罩', back, BLUE, (0, 55, 0), 'cover', hy,
                      note='外侧向下，筋纹之间留支撑')
    crank = cyl(14.7, 14.6, 21.7)-dshaft(14, 22)-cyl(1.2, 13, 23, 11)
    crank = lock_flat(k, crank, 18, 10, 14.7, (0, 19, 0), 'crank', rot=hy)
    wheel = k.part('D4_crank', '偏心盘', crank, CREAM, (0, 19, 0),
                   'rotor', RX, 'crank', '平面贴床；径向侧孔 Ø2.5 攻 M3×0.5，不是偏心孔')
    swivel = k.buy('带转环的 M2 肩轴', drum(1, 15, 25, 11)+drum(2, 22, 26.6, 11),
                   STEEL, (0, 21, 0), 'rotor', 'crank')
    arm = bowed_arm()
    pad = box(32.5, 0, 169, 5, 35, 33, 2.3)-axle(1.75, 29, 36, 0, 169)
    pad -= axle(3.25, 29, 32.4, 0, 169)
    rubber = box(28.5, 0, 169, 3, 33, 31, 1.25)
    for i in (0, 180):
        sign = 1 if not i else -1
        k.part('D5_wave', '双弧夹臂', spin(arm, i), ORANGE, (sign*12, -sign*30, 21),
               'base', RX, note='宽面贴床，保持层线沿长臂，端部局部支撑')
        k.part('D6_shoe', '浮动夹鞋', spin(pad, i), BLUE, (sign*6, -sign*30, 40),
               'base', RY, note='胶垫面朝上')
        k.buy('防滑软垫', spin(rubber, i), INK, (-sign*6, -sign*30, 40), 'base')
    spring = coil(4.2, 48, 19, .54).rotate(RY).translate((-24, 0, 67))
    for side in (-1, 1):
        spring += pipe([(side*23.5, 0, 63.3), (side*33, 0, 67),
                        (side*33, -side*13.3, 67), (side*37, -side*13.3, 67)], .7)
    k.buy('两端挂钩拉簧示意', spring, STEEL, (0, -52, 4), 'base', check=False)
    k.lure('曲柄引绳', rod((11, 24.7, 0), (0, 24.7, -32), .9), ORANGE, (0, 24, 0), 'crank_line')
    k.lure('弹绳 · 短样', rod((0, 24.7, -32), (0, 24.7, -84), .9), ORANGE, (0, 24, 0), 'hang')
    for i in range(-1, 2):
        k.lure('软绒带', pipe([(0, 24.7, -84), (3*i, 24.7, -97),
                              (11*i, 22, -109), (13*i, 19, -112)], 1.5),
               'FF8B27', (0, 24, 0), 'tassel')
    k.sweep('偏心盘和转环 / 端盖', ((wheel+swivel).rotate((0, a, 0))
                            for a in range(0, 360, 3)), rear_cap+axle_housing, .81)
    k.sweep('夹臂摆角 / 壳与肩部', (arm.rotate((0, a, 0)) for a in np.linspace(-4, 5, 37)),
            axle_housing+front_cap+rear_cap, .35)
    k.gap('左右臂 / 中央隔隙', arm, spin(arm, 180), .65)
    return k


def perch():
    k = Kit(6, (60, 0, 32), 433, 34, 14)
    # Waist of the C maintains the load path down to the embedded nut.
    core = CS.circle(66, 144).translate((0, 78))
    core += CS([(-65, 0), (87, 0), (87, 51), (61, 69), (0, 75), (-65, 14)])
    mouth = CS.square((83, 73)).translate((-83, 14))
    core -= mouth
    core = core.offset(-2.3).offset(2.3)
    main = xz(core, -25, 25)
    orange = 'FF9046'
    # The face plates cover the lightening pockets; the rectangular load-bearing web stays solid.
    medallion = CS.circle(55, 128).translate((0, 78))-CS.square((76, 90)).translate((-73, 0))
    medallion = medallion.offset(-1.8).offset(1.8)
    pocket = medallion.offset(-5.2)
    main -= xz(pocket, -29, 18)
    lid = xz(medallion, -28.3, -25)
    rim = medallion.offset(-4)-medallion.offset(-5.7)
    lid += xz(rim, -29.1, -28)
    fix = [(-36, 99), (-7, 117), (32, 104), (37, 76), (19, 47)]
    for x, z in fix:
        main += drum(4.3, -25, 20, x, z)
        main -= drum(1.22, -26, -14, x, z)
        lid = lid-drum(1.74, -31, -24, x, z)-drum(3.27, -31, -26.55, x, z)
    # Gear cavity opens on the front and communicates with the electronics bay.
    main -= box(61, -5, 27, 47, 44, 41, 2)
    main -= box(41, -4, 44, 29, 12, 6)
    main -= axle(3.5, 80, 91, 0, 29)
    main += place(sleeve(10, 2.5), (84.5, 0, 29), RY)
    main -= place(slab(12.55, 10.55, -29, 0, .45), (84.5, 0, 29), RY)
    n20(k, (84.5, 0, 29), RY, (0, -30, 0))
    main -= pir(k, (51.5, 0, 0), FLIP, (0, 0, -28))
    main -= slide(k, (68, 0, 0), FLIP, (0, 0, -28), depth=7)
    # Flat service panel between the medallion and the drive boss.
    chin = box(63, -26.6, 25.8, 47.7, 3.2, 51.1, 1.4)
    chin -= drum(60, -31, -22, 0, 78)
    for x, z in ((78, 4), (81, 46.5), (43, 4), (68, 46.5)):
        main += drum(3.5, -25, -12, x, z)
        main -= drum(1.22, -27, -15, x, z)
        chin -= drum(1.74, -30, -23, x, z)
        k.buy('检修螺钉头', drum(2.9, -29.9, -28.25, x, z), CREAM,
              (0, -38, 0), 'cover')
    chin -= xiao(k, (59, -28.2, 18.5), delta=(0, -36, -15), wall=3.6)
    for x, z in fix:
        k.buy('面板螺钉头', drum(3, -28.25, -26.56, x, z), orange, (0, -42, 0), 'cover')
    # Mode switch in the crown, with an orange gripped slider.
    main -= slide(k, (5, 0, 143.8), ZERO, (0, 0, 28), True, 4.4, orange)
    main -= box(5, 0, 131, 20.5, 9, 17)
    grip = box(5, 0, 146.8, 17, 21, 3.6, 1.7)-box(5, 0, 145.4, 3.3, 2.8, 2.6)
    for x in (0, 5, 10):
        grip += box(x, 0, 148.65, 2, 15, 1.25, .59)
    battery(k, (-15, 6.7, 105.5), ZERO, (-30, -10, 6))
    bridge(k, (19, -6, 85), RX, (0, -21, 4))
    main += box(19, 8, 85, 18, 21, 11, 1.5)
    main -= cyl(5.55, -5, 20, -35)
    main -= cyl(10.12, 5.7, 19, -35, 0, 6)
    k.buy('M10 六角螺母', cyl(9.8, 5.7, 13.7, -35, 0, 6)-cyl(5.03, 5, 15, -35), STEEL,
          (0, 0, 6), 'base')
    k.buy('M10 调节螺杆', cyl(4.55, -43, 47, -35), STEEL, (0, 0, -36), 'base')
    helix = [(x-35, y, -40+t*82) for t in np.linspace(0, 1, 540)
             for x, y, _ in (radial(4.6, t*360*82/1.5),)]
    k.detail('螺纹示意', pipe(helix, .42, 8), STEEL, (0, 0, -36), 'base')
    knob = cyl(15.5, -55, -42.8, -35, 0, 12)-cyl(10.15, -51.5, -42, -35, 0, 6)
    knob -= cyl(5.4, -56, -51, -35)
    k.buy('螺栓头', cyl(9.8, -49.4, -43, -35, 0, 6), STEEL, (0, 0, -36), 'base')
    foot = cyl(16.2, 43, 49.5, -35)-cyl(5.38, 42, 47.4, -35)
    k.buy('压盘软垫', cyl(15.5, 49.5, 51.5, -35), INK, (0, 0, 10), 'base')
    k.buy('上夹面软垫', box(-32, 0, 86, 49, 40, 2, .8), INK, (0, 0, -10), 'base')
    ferrule = lathe([(0, 88.2), (6.6, 88.2), (7.5, 90), (7.5, 98.5),
                     (6.2, 104), (5, 106), (0, 106)], 72)
    ferrule = lock_flat(k, ferrule-dshaft(87, 95.4), 92, 6, 7.5, (28, 0, 0), 'wand', (0, 0, 29), RY)
    socket = place(cyl(1.72, -1, 14), (97.8, 0, 29), (0, 78, 0))
    ferrule -= socket
    body = k.part('E1_arch', 'C 形承力壳', main, CREAM, ZERO, 'case', (-90, 0, 0),
                  note='大背面贴床，力臂在层内；腔内可拆支撑，螺母孔留净')
    k.part('E2_apricot', '橙色装饰面盖', lid, orange, (0, -42, 0), 'cover', (-90, 0, 0))
    k.part('E3_hatch', '驱动检修盖', chin, CREAM, (0, -38, 0), 'cover', (-90, 0, 0))
    k.part('E4_knob', '防滑手拧帽', knob, CREAM, (0, 0, -36), 'base')
    k.part('E5_pad', '夹紧压盘', foot, CREAM, (0, 0, 10), 'base', FLIP)
    k.part('E6_switch', '三档滑钮', grip, orange, (0, 0, 30), 'cover')
    socket = k.part('E7_hub', '偏角旋套', ferrule, orange, (28, 0, 0), 'rotor',
                    (0, -90, 0), 'wand', 'D 孔向下，斜孔不支撑；侧孔 Ø2.5 攻 M3×0.5')
    k.sweep('偏角臂 / 壳体', (place(socket.translate((0, 0, -29)), (0, 0, 29), (a, 0, 0))
                         for a in range(0, 360, 4)), body, 1)
    k.sweep('10–60 mm 夹距 / 压盘', (foot.translate((0, 0, 33.5-t)) for t in range(10, 61)),
            body, 1.7)
    k.lure('插杆芯', rod((98, 0, 29), (107, 0, 30.92), 1.48), INK, (28, 0, 0), 'wand')
    k.lure('柔性护管', rod((106.8, 0, 30.88), (142, 0, 38.4), 2.9), INK, (28, 0, 0), 'wand')
    k.lure('弹性软棒', rod((141.5, 0, 38.3), (245, 0, 60.3), 2.2), orange, (28, 0, 0), 'wand')
    k.lure('端头', egg((245, 0, 60.3), (3.4, 3.4, 3.4)), orange, (28, 0, 0), 'wand')
    k.lure('悬线', rod((238, 0, 58.8), (238, 0, -32), .7), GOLD, (28, 0, 0), 'pendant')
    k.lure('软接头', egg((238, 0, -23), (4.4, 4, 10)), INK, (28, 0, 0), 'pendant')
    k.lure('蓝绒球', egg((238, 0, -48), (18, 18, 18)), '1DADDE', (28, 0, 0), 'pendant')
    for x in (232, 244):
        k.lure('刺绣眼白', egg((x+2, -16, -46), (5.2, 2.7, 5.2)), MILK, (28, 0, 0), 'pendant')
        k.lure('刺绣瞳孔', egg((x+2, -18, -46), (2.4, 1.5, 2.6)), INK, (28, 0, 0), 'pendant')
    for i in range(-1, 2):
        k.lure('绒带', pipe([(238, 0, -59), (237+i*4, 0, -76), (234+i*11, 0, -111)], 1.55),
               '51C8EB' if not i else 'FAD9B8', (28, 0, 0), 'pendant')
    return k
