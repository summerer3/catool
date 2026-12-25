"""
UFO 逗猫玩具 (转塔版) - 3D 打印模型生成脚本 (Blender Python, 单位 mm)

运行:  blender -b -P ufo_cat_toy.py      或   python ufo_cat_toy.py (pip 安装 bpy 后)

机构: 中心 1 个 28BYJ-48 步进电机带动转台, 转台上 1 个 SG90 舵机 + 曲柄 + 滑块,
      转台随机转到某个出口 -> 舵机把毛刷推出去 -> 缩回藏好 -> 转到下一个出口。

输出 (print/ 目录, 已按打印方向摆好, 每个打印 1 件):
  base.stl     下壳 (电机座/理线圈/防压托环/限位柱/卡扣)
  lid.stl      上壳
  dome.stl     灯罩 (透明 PETG/PLA)
  turret.stl   转台 (舵机座/滑轨/灯柱/电路板平台)
  crank.stl    曲柄 (底面凹槽粘 SG90 单臂舵盘)
  slider.stl   滑块 + 毛刷杆
  led_tray.stl 灯环托盘
"""
import math
import os

import bpy  # 必须先于 bmesh 导入 (pip 版 bpy)
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "print")
IMG = os.path.join(HERE, "images")
os.makedirs(OUT, exist_ok=True)
os.makedirs(IMG, exist_ok=True)

SEG = 160
CLR = 0.3

# ---------------- 步进电机 28BYJ-48 (原点 = 输出轴) ----------------
FLOOR = 3.0
ST_OFF = 8.0                  # 机身中心偏离输出轴
ST_R, ST_TOP = 14.1, 22.0     # 机身半径 / 顶面高度 (底在 FLOOR)
ST_EAR_Y = 17.5               # 安装耳孔
SHAFT_TOP = 33.0              # 输出轴顶

# ---------------- 转台 ----------------
PLATE_Z0, PLATE_Z1 = 27.0, 30.0
PLATE_R = 86.0
S = 40.0                      # 舵机输出轴到中心距离
R = 22.0                      # 曲柄半径 -> 行程 44
IN_DEG, OUT_DEG = 175.0, 5.0

# SG90 (以安装耳底面为基准; 舵机 "轴朝内" 倒挂在转台开口里, 耳朵搭在转台顶面)
SV_L, SV_W = 22.5, 12.2
EAR_L, EAR_T = 32.5, 2.5
EAR_TO_BOTTOM, EAR_TO_TOP, EAR_TO_BOSS, EAR_TO_SHAFT = 16.0, 6.7, 10.7, 13.9
SHAFT_OFF = 5.35
EAR_HOLE = 27.2
HORN_PLATE = 12.8

CRANK_T, PIN_D, PIN_H, GAP_Z = 5.0, 5.0, 8.5, 3.5
ROD = 10.0
Z_EAR = PLATE_Z1
Z_CRANK = Z_EAR + HORN_PLATE
E = Z_CRANK + CRANK_T + GAP_Z + ROD / 2        # 毛刷杆中心高度 = 赤道 = 上下壳分界
BODY_C = S + SHAFT_OFF                         # 舵机机身中心 (轴朝内, 机身朝外)
BAR_TIP = 39.0                                 # 销子 -> 杆头
CAR_X0, CAR_X1 = -5.0, 16.0                    # 滑块前后范围 (相对销子)
CAR_Y0, CAR_Y1 = -6.5, 28.5
RAIL_X0, RAIL_X1 = 14.0, 78.0
LIP_X1 = 52.0                                  # 唇边终点
POST_TOP = 63.0                                # 灯柱肩部高度

# ---------------- 外壳 ----------------
R_OUT, WALL = 100.0, 3.0
LID_TOP = E + 33.0
DOME_R, DOME_H = 60.0, 28.0
HOLE_R, CB_R, CB_D = 56.0, 60.3, 3.0
N = 6
PHI = [math.radians(60 * k) for k in range(N)]
GAP = [math.radians(30 + 60 * k) for k in range(N)]
A_USB = GAP[0]                                 # 电源线孔
A_STOP = GAP[5]                                # 归零限位柱 (330 度)
CHAN_W = 18.0                                  # 出口通道宽 (给步进电机齿轮间隙留余量)


# ---------------- 小工具 ----------------

def rot(x, y, phi):
    c, s = math.cos(phi), math.sin(phi)
    return (x * c - y * s, x * s + y * c)


def _activate(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def _bake(o):
    _activate(o)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def make_box(name, c, size, phi=0.0):
    x, y = rot(c[0], c[1], phi)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, c[2]))
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    o.rotation_euler = (0, 0, phi)
    return _bake(o)


def box(name, x0, x1, y0, y1, z0, z1, phi=0.0):
    return make_box(name, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), phi)


def box_rz(name, r0, r1, w, z0, z1, phi=0.0):
    return box(name, r0, r1, -w / 2, w / 2, z0, z1, phi)


def make_cyl(name, c, r, h, axis='Z', phi=0.0, n=64):
    x, y = rot(c[0], c[1], phi)
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=(x, y, c[2]))
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = (0, math.pi / 2, phi) if axis == 'X' else (0, 0, phi)
    return _bake(o)


def cyl(name, x, y, r, z0, z1, n=64):
    return make_cyl(name, (x, y, (z0 + z1) / 2), r, z1 - z0, n=n)


def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return o


def revolve(name, prof, n=SEG, closed=False):
    """profile [(r,z)]: closed=False 时首尾点在轴上; closed=True 为环形截面。"""
    verts, rings = [], []
    for r, z in prof:
        if r < 1e-6:
            rings.append([len(verts)])
            verts.append((0.0, 0.0, z))
        else:
            ring = []
            for j in range(n):
                a = 2 * math.pi * j / n
                ring.append(len(verts))
                verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(ring)
    pairs = list(zip(rings[:-1], rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    faces = []
    for a, b in pairs:
        if len(a) == 1:
            faces += [(a[0], b[j], b[(j + 1) % n]) for j in range(n)]
        elif len(b) == 1:
            faces += [(a[j], a[(j + 1) % n], b[0]) for j in range(n)]
        else:
            faces += [(a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]) for j in range(n)]
    return mesh_obj(name, verts, faces)


def _extrude(name, pts, along, a0, a1, phi=0.0):
    """二维多边形沿某轴拉伸。along='y': pts 为 (r,z); along='x': pts 为 (y,z)。"""
    k = len(pts)
    verts = []
    for t in (a0, a1):
        for u, z in pts:
            x, y = (u, t) if along == 'y' else (t, u)
            x, y = rot(x, y, phi)
            verts.append((x, y, z))
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    faces += [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    return mesh_obj(name, verts, faces)


def prism_rz(name, pts, w, phi):
    return _extrude(name, pts, 'y', -w / 2, w / 2, phi)


def prism_x(name, pts_yz, x0, x1):
    return _extrude(name, pts_yz, 'x', x0, x1)


def stadium(name, r0, r1, w, h, zc, phi):
    rr, n = h / 2, 24
    yz = []
    for s in (1, -1):
        cy = s * (w / 2 - rr)
        for i in range(n + 1):
            a = -math.pi / 2 + math.pi * i / n
            yz.append((cy + s * rr * math.cos(a), zc + s * rr * math.sin(a)))
    k = len(yz)
    verts = []
    for r in (r0, r1):
        for y, z in yz:
            x, yy = rot(r, y, phi)
            verts.append((x, yy, z))
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    faces += [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    return mesh_obj(name, verts, faces)


def bool_op(target, tool, op):
    _activate(target)
    m = target.modifiers.new("bool", 'BOOLEAN')
    m.object = tool
    m.operation = op
    m.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    return target


def cut(target, *tools):
    for t in tools:
        bool_op(target, t, 'DIFFERENCE')
    return target


def add(target, *tools):
    for t in tools:
        bool_op(target, t, 'UNION')
    return target


def clone(obj, name):
    c = obj.copy()
    c.data = obj.data.copy()
    c.name = name
    bpy.context.collection.objects.link(c)
    return c


def ellipse_pts(rc, zc, a, b, t0, t1, n):
    return [(rc + a * math.cos(math.radians(t0 + (t1 - t0) * i / n)),
             zc + b * math.sin(math.radians(t0 + (t1 - t0) * i / n))) for i in range(n + 1)]


# ---------------- 外壳 ----------------

def build_base():
    a, b = R_OUT - 78.0, E
    t45 = math.degrees(math.atan(b / a))
    lo = ellipse_pts(78.0, E, a, b, -t45, 0, 48)
    r_bot = lo[0][0] - lo[0][1]
    outer = revolve("base", [(0, 0), (r_bot, 0)] + lo + [(0, E)])
    inner = ellipse_pts(78.0, E, a - WALL, b - FLOOR, -90, 0, 48)
    cav = revolve("cav", [(0, FLOOR)] + inner + [(R_OUT - WALL, E + 1), (0, E + 1)])

    # 理线圈: 把电源线/电机线的余量圈在里面, 不会被舵机刮到
    fence = revolve("fence", [(33, FLOOR - 1), (35, FLOOR - 1), (35, 12), (33, 12)], closed=True)
    cut(fence, box_rz("fence_gap", 25, 45, 12, 0, 20, A_USB))
    cut(cav,
        fence,
        # 防压托环: 猫压毛刷时托住转台, 保护步进电机 (下面 45 度斜面, 免支撑)
        revolve("ledge", [(80, 24.5), (101, 3.5), (101, 26.5), (80, 26.5)], closed=True),
        box_rz("stop", PLATE_R + 0.8, 101, 6, 18, 33, A_STOP),
        cyl("post1", -ST_OFF, ST_EAR_Y, 3.5, FLOOR - 1, ST_TOP - 1),
        cyl("post2", -ST_OFF, -ST_EAR_Y, 3.5, FLOOR - 1, ST_TOP - 1))
    for g in GAP:
        cut(cav, prism_rz("clip_root", [(89, E - 7), (97.8, E - 14), (97.8, E + 2), (89, E + 2)], 12, g))
    cut(outer, cav)

    for phi in PHI:
        cut(outer,
            box_rz("chan", 85, R_OUT + 6, CHAN_W, E - ROD / 2 - 0.6, E + 1, phi),
            stadium("mouth", R_OUT - 4, R_OUT + 6, 30, 16, E, phi))
    cut(outer,
        make_cyl("usb", (95, 0, 8), 3.2, 20, axis='X', phi=A_USB),
        cyl("ph1", -ST_OFF, ST_EAR_Y, 1.3, ST_TOP - 9, ST_TOP),
        cyl("ph2", -ST_OFF, -ST_EAR_Y, 1.3, ST_TOP - 9, ST_TOP))
    for g in GAP:
        add(outer, prism_rz("clip", [(89.3, E - 0.5), (90.9, E - 0.5), (90.9, E + 9), (91.8, E + 9.9),
                                     (91.8, E + 11.1), (90.9, E + 12), (90.9, E + 16), (89.3, E + 16)], 10, g))
    return outer


def build_lid():
    shoulder = ellipse_pts(63.3, E, R_OUT - 63.3, LID_TOP - E, 0, 90, 60)
    prof = shoulder + [(CB_R, LID_TOP), (CB_R, LID_TOP - CB_D),
                       (HOLE_R, LID_TOP - CB_D - (CB_R - HOLE_R)), (90, E)]
    lid = revolve("lid", prof, closed=True)
    for phi in PHI:
        cut(lid,
            box_rz("chan", 80, R_OUT + 6, CHAN_W, E - 1, E + ROD / 2 + 0.6, phi),
            stadium("mouth", R_OUT - 4, R_OUT + 6, 30, 16, E, phi))
    for g in GAP:
        cut(lid,
            box_rz("clip_pocket", 87.6, 91.2, 11, E - 1, E + 17.5, g),
            box_rz("clip_recess", 91.1, 92.2, 10.4, E + 8.6, E + 12.4, g))
    return lid


def build_dome():
    z0 = LID_TOP - CB_D
    seat = CB_R - HOLE_R
    top = ellipse_pts(0, z0, DOME_R, DOME_H, 0, 90, 48)
    prof = [(0, z0 - seat - 2.7), (HOLE_R - CLR, z0 - seat - 2.7), (HOLE_R - CLR, z0 - seat),
            (DOME_R, z0 - CLR)] + top[1:-1] + [(0, z0 + DOME_H)]
    return revolve("dome", prof)


# ---------------- 转台及运动件 (转台坐标: 毛刷朝 +X) ----------------

def build_turret():
    t = box("turret", -62, 80, -24, 48, PLATE_Z0, PLATE_Z1)
    cut(t, revolve("trim", [(PLATE_R, 20), (200, 20), (200, 40), (PLATE_R, 40)], closed=True))
    z0 = PLATE_Z1 - 0.5
    L = [(-10, z0), (-7, z0), (-7, E + 1.5), (-10, E + 1.5)]
    Rr = [(29, z0), (32, z0), (32, E + 1.5), (29, E + 1.5)]
    # 防脱唇边只做在内段; 外段敞开, 滑块在 "伸出" 位置从上方放入 (此时杆头已被出口通道夹住)
    lip_l = [(-7.5, E - 0.5), (-5.5, E - 0.5), (-5.5, E + 1.3), (-7.5, E + 1.3)]
    lip_r = [(27.5, E - 0.5), (29.5, E - 0.5), (29.5, E + 1.3), (27.5, E + 1.3)]
    add(t,
        cyl("hub", 0, 0, 8, PLATE_Z1 - 0.5, SHAFT_TOP),
        cyl("post", 0, 0, 4, SHAFT_TOP - 0.5, POST_TOP, n=32),
        cyl("pin", 0, 0, 2.5, POST_TOP - 0.5, POST_TOP + 5, n=32),
        prism_x("rail_l", L, RAIL_X0, RAIL_X1),
        prism_x("rail_r", Rr, RAIL_X0, RAIL_X1),
        prism_x("lip_l", lip_l, RAIL_X0 + 0.2, LIP_X1),
        prism_x("lip_r", lip_r, RAIL_X0 + 0.2, LIP_X1),
        box("tab", PLATE_R - 2, PLATE_R + 3, -3, 3, PLATE_Z0 + 0.3, PLATE_Z1 + 1))
    dcut = cyl("d_round", 0, 0, 2.6, PLATE_Z0 - 1, SHAFT_TOP, n=32)
    bool_op(dcut, box("d_flat", -1.6, 1.6, -3, 3, PLATE_Z0 - 2, SHAFT_TOP + 1), 'INTERSECT')
    cut(t,
        dcut,
        box("sv_cut", BODY_C - SV_L / 2 - 0.35, BODY_C + SV_L / 2 + 0.35, -SV_W / 2 - CLR, SV_W / 2 + CLR,
            PLATE_Z0 - 1, PLATE_Z1 + 1),
        box("sv_wire", BODY_C - SV_L / 2 - 4.5, BODY_C - SV_L / 2, -3.5, 3.5, PLATE_Z0 - 1, PLATE_Z1 + 1),
        cyl("ear1", BODY_C - EAR_HOLE / 2, 0, 0.9, PLATE_Z0 - 1, PLATE_Z1 + 1, n=16),
        cyl("ear2", BODY_C + EAR_HOLE / 2, 0, 0.9, PLATE_Z0 - 1, PLATE_Z1 + 1, n=16),
        cyl("cable", -6, -17, 5, PLATE_Z0 - 1, PLATE_Z1 + 1, n=32))
    return t


def build_crank():
    """原点 = 舵机输出轴, z=0 为曲柄底面, 指向 +X。"""
    c = make_cyl("crank", (0, 0, CRANK_T / 2), 6.5, CRANK_T)
    add(c,
        make_box("c_arm", (R / 2, 0, CRANK_T / 2), (R, 10, CRANK_T)),
        make_cyl("c_tip", (R, 0, CRANK_T / 2), 5.5, CRANK_T),
        make_cyl("c_pin", (R, 0, CRANK_T + PIN_H / 2 - 0.01), PIN_D / 2, PIN_H + 0.02, n=32))
    cut(c,
        make_cyl("c_hole", (0, 0, CRANK_T / 2), 3.0, CRANK_T + 2, n=32),
        make_cyl("h_hub", (0, 0, 0.9), 4.1, 1.82, n=32),
        make_box("h_arm", (8, 0, 0.9), (16, 6.8, 1.82)),
        make_cyl("h_end", (16, 0, 0.9), 3.4, 1.82, n=32))
    return c


def build_slider():
    """原点 = 销子位置, z=0 为毛刷杆中心。下部是在滑轨里走的滑块, 上部是毛刷杆。"""
    b = make_box("slider", ((CAR_X0 + BAR_TIP) / 2, 0, 0), (BAR_TIP - CAR_X0, ROD, ROD))
    add(b, box("carriage", CAR_X0, CAR_X1, CAR_Y0, CAR_Y1, -ROD / 2, -1.0))
    y0, y1, w = -0.8, R + 0.8, PIN_D + 0.4
    cut(b,
        box("slot", -w / 2, w / 2, y0, y1, -ROD, ROD),
        make_cyl("s0", (0, y0, 0), w / 2, 2 * ROD, n=32),
        make_cyl("s1", (0, y1, 0), w / 2, 2 * ROD, n=32),
        make_cyl("sock", (BAR_TIP - 7, 0, 0), 3.1, 15.02, axis='X', n=32))
    return b


def build_tray():
    t = cyl("led_tray", 0, 0, 20, POST_TOP, POST_TOP + 2)
    cut(t, cyl("tray_hole", 0, 0, 2.75, POST_TOP - 1, POST_TOP + 3, n=32),
        box("tray_wire", -21, -16, -2.5, 2.5, POST_TOP - 1, POST_TOP + 3))
    return t


# ---- 假体 (预览 + 干涉检查) ----

def build_servo_dummy():
    s = box("servo", BODY_C - SV_L / 2, BODY_C + SV_L / 2, -SV_W / 2, SV_W / 2,
            Z_EAR - EAR_TO_BOTTOM, Z_EAR + EAR_TO_TOP)
    add(s,
        box("ears", BODY_C - EAR_L / 2, BODY_C + EAR_L / 2, -SV_W / 2 + 0.01, SV_W / 2 - 0.01,
            Z_EAR + 0.05, Z_EAR + EAR_T),
        cyl("boss", S, 0, 5.8, Z_EAR + EAR_TO_TOP - 0.01, Z_EAR + EAR_TO_BOSS),
        cyl("shaft", S, 0, 2.4, Z_EAR + EAR_TO_BOSS - 0.01, Z_EAR + EAR_TO_SHAFT))
    return s


def build_stepper_dummy():
    s = cyl("stepper", -ST_OFF, 0, ST_R, FLOOR + 0.05, ST_TOP)
    add(s,
        box("st_ears", -ST_OFF - 3.5, -ST_OFF + 3.5, -21, 21, ST_TOP - 1 + 0.05, ST_TOP),
        box("st_box", -ST_OFF - ST_R - 3.5, -ST_OFF - ST_R + 3, -8.5, 8.5, FLOOR + 0.05, ST_TOP - 3),
        cyl("st_boss", 0, 0, 4.5, ST_TOP - 0.01, ST_TOP + 1.5),
        cyl("st_shaft", 0, 0, 1.5, ST_TOP + 1.49, SHAFT_TOP))
    return s


def build_deck_dummies():
    bb = box("Breadboard_Nano", -60, -13, -24, 11, PLATE_Z1 + 0.05, PLATE_Z1 + 25)
    uln = box("ULN2003", -50, -15, 13, 45, PLATE_Z1 + 0.05, PLATE_Z1 + 26)
    ring = cyl("LED_ring", 0, 0, 18.5, POST_TOP + 2.05, POST_TOP + 5.2)
    cut(ring, cyl("ring_in", 0, 0, 11.5, POST_TOP, POST_TOP + 6))
    return [bb, uln, ring]


# ---------------- 检查 ----------------

def nonmanifold(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return bad


def report(obj):
    bad = nonmanifold(obj)
    d = obj.dimensions
    print(f"[{obj.name}] {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm, 非流形边 {bad}")
    return bad


def overhang(obj, limit_deg=55):
    me = obj.data
    zmin = min((obj.matrix_world @ v.co).z for v in me.vertices)
    thr = -math.sin(math.radians(limit_deg))
    area = 0.0
    for p in me.polygons:
        n = (obj.matrix_world.to_3x3() @ p.normal).normalized()
        if n.z < thr and (obj.matrix_world @ p.center).z > zmin + 0.05:
            area += p.area
    return area


def tree_of(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def real_overlap(a, b):
    """BVH 粗筛会误报, 用布尔求交确认真实重叠体积。"""
    ta, tb = clone(a, "_ta"), clone(b, "_tb")
    ta.matrix_world, tb.matrix_world = a.matrix_world.copy(), b.matrix_world.copy()
    _bake(ta)
    _bake(tb)
    bool_op(ta, tb, 'INTERSECT')
    bm = bmesh.new()
    bm.from_mesh(ta.data)
    v = abs(bm.calc_volume()) if len(bm.faces) else 0.0
    bm.free()
    bpy.data.objects.remove(ta, do_unlink=True)
    return v > 0.01


def hit(a, b):
    return tree_of(a).overlap(tree_of(b)) and real_overlap(a, b)


class Rig:
    def __init__(self, rigid, crank, slider):
        self.rigid = rigid            # [(obj, 转台坐标下的矩阵)]
        self.crank, self.slider = crank, slider

    def pose(self, turret_deg, servo_deg):
        T = Matrix.Rotation(math.radians(turret_deg), 4, 'Z')
        for o, m in self.rigid:
            o.matrix_world = T @ m
        th = math.radians(servo_deg)
        self.crank.matrix_world = T @ Matrix.Translation((S, 0, Z_CRANK)) @ Matrix.Rotation(th, 4, 'Z')
        self.slider.matrix_world = T @ Matrix.Translation((S + R * math.cos(th), 0, E))

    def movers(self):
        return [o for o, _ in self.rigid] + [self.crank, self.slider]


def check(rig, statics):
    hits = []
    inner = [o for o, _ in rig.rigid]
    servo_steps = list(range(int(OUT_DEG), int(IN_DEG) + 1, 10)) + [int(IN_DEG)]
    # 1) 转台内部: 曲柄/滑块 与 转台/舵机/电路板/灯环
    for d in servo_steps:
        rig.pose(0, d)
        for m in (rig.crank, rig.slider):
            for o in inner + ([rig.slider] if m is rig.crank else []):
                if hit(m, o):
                    hits.append(("内部", m.name, o.name, d))
    # 2) 毛刷缩回时转台旋转一圈 (限位柱两侧各留 4 度)
    for a in range(-24, 325, 4):
        rig.pose(a, IN_DEG)
        for m in rig.movers():
            for s in statics:
                if hit(m, s):
                    hits.append(("旋转", m.name, s.name, a))
    # 3) 对准每个出口时伸出
    for k in range(N):
        for d in servo_steps:
            rig.pose(60 * k, d)
            for m in (rig.crank, rig.slider):
                for s in statics:
                    if hit(m, s):
                        hits.append((f"出口{k}", m.name, s.name, d))
    # 4) 限位: 转到 330 度时挡块必须碰到限位柱
    rig.pose(330, IN_DEG)
    tab_ok = real_overlap(rig.rigid[0][0], statics[0])
    return hits, tab_ok


# ---------------- 预览 ----------------

def render(path, cam_loc, target=(0, 0, 40), hide=()):
    s = bpy.context.scene
    s.render.engine = 'BLENDER_WORKBENCH'
    s.render.resolution_x, s.render.resolution_y = 1200, 900
    s.display.shading.light = 'STUDIO'
    s.display.shading.color_type = 'OBJECT'
    s.display.shading.show_cavity = True
    s.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        s.collection.objects.link(cam)
    s.camera = cam
    cam.location = Vector(cam_loc)
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_render = o.name in hide
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


def export(obj, name, dz):
    p = clone(obj, "exp_" + name)
    p.matrix_world = Matrix.Translation((0, 0, dz)) @ obj.matrix_world
    _bake(p)
    _activate(p)
    try:
        bpy.ops.wm.stl_export(filepath=os.path.join(OUT, name + ".stl"), export_selected_objects=True)
    except AttributeError:
        bpy.ops.export_mesh.stl(filepath=os.path.join(OUT, name + ".stl"), use_selection=True)
    print(f"    -> {name}.stl  悬空(>55°)面积 {overhang(p):.0f} mm²")
    bpy.data.objects.remove(p, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"赤道/毛刷高度 E={E:.1f}, 上壳顶 {LID_TOP:.1f}, 总高 {LID_TOP - CB_D + DOME_H:.1f}")

    base, lid, dome = build_base(), build_lid(), build_dome()
    turret, crank, slider, tray = build_turret(), build_crank(), build_slider(), build_tray()
    bad = sum(report(o) for o in (base, lid, dome, turret, crank, slider, tray))

    export(base, "base", 0)
    export(lid, "lid", -E)
    export(dome, "dome", -(LID_TOP - CB_D - (CB_R - HOLE_R) - 2.7))
    export(turret, "turret", -PLATE_Z0)
    export(crank, "crank", 0)
    export(slider, "slider", ROD / 2)
    export(tray, "led_tray", -POST_TOP)

    stepper = build_stepper_dummy()
    servo = build_servo_dummy()
    deck = build_deck_dummies()
    rigid = [(o, o.matrix_world.copy()) for o in [turret, servo, tray] + deck]
    rig = Rig(rigid, crank, slider)
    hits, tab_ok = check(rig, [base, lid, dome, stepper])
    if hits:
        print(f"!! 干涉 {len(hits)} 处:")
        for h in hits[:40]:
            print("   ", h)
    else:
        print("干涉检查通过: 转台 -24~324 度旋转 / 6 个出口伸缩 / 转台内部 全部无碰撞")
    print("限位挡块" + ("能碰到限位柱 (归零可用)" if tab_ok else " !! 碰不到限位柱"))
    if bad:
        print(f"!! 非流形边合计 {bad}")

    col = {"base": (0.93, 0.93, 0.95, 1), "lid": (0.97, 0.97, 0.99, 1), "dome": (0.55, 0.45, 0.95, 1),
           "turret": (0.95, 0.8, 0.3, 1), "crank": (0.2, 0.55, 0.95, 1), "slider": (1.0, 0.5, 0.15, 1),
           "led_tray": (0.95, 0.8, 0.3, 1), "servo": (0.15, 0.3, 0.8, 1), "stepper": (0.75, 0.75, 0.8, 1),
           "Breadboard_Nano": (0.1, 0.5, 0.2, 1), "ULN2003": (0.1, 0.35, 0.6, 1), "LED_ring": (0.1, 0.1, 0.1, 1)}
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.color = col.get(o.name, (0.9, 0.9, 0.9, 1))

    rig.pose(0, OUT_DEG)
    render(os.path.join(IMG, "exterior.png"), (260, -330, 270))
    render(os.path.join(IMG, "inside.png"), (150, -260, 300), target=(0, 0, 30), hide=("lid", "dome"))
    rig.pose(120, IN_DEG)
    render(os.path.join(IMG, "top_inside.png"), (0, 0, 440), target=(0, 0, 0), hide=("lid", "dome"))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ufo_cat_toy.blend"))
    print("完成:", OUT)


if __name__ == "__main__":
    main()
