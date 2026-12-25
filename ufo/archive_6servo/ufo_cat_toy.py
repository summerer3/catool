"""
UFO 逗猫玩具 - 3D 打印模型生成脚本 (Blender Python, 单位 mm)

运行:  blender -b -P ufo_cat_toy.py      或   python ufo_cat_toy.py (pip 安装 bpy 后)

输出 (print/ 目录, 已按打印方向摆好):
  base.stl   x1  下壳 (托架/导轨/卡扣/电源孔一体)
  lid.stl    x1  上壳 (圆润肩部, 卡扣槽)
  dome.stl   x1  透明灯罩 (建议透明 PETG/PLA)
  bar.stl    x6  毛刷滑杆
  crank.stl  x6  曲柄 (底面凹槽粘舵机单臂舵盘, 顶部带销)
  ufo_cat_toy.blend  装配预览 (含舵机/电路板假体)
  images/*.png       预览图

机构: 每个口 1 个 SG90 舵机 + 曲柄 + 滑杆 (苏格兰轭/Scotch yoke)。
曲柄转 170 度, 销子在滑杆的横向槽里滑动, 把转动变成 44mm 直线伸缩。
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

# ---------------- 外形参数 (mm) ----------------
SEG = 160                     # 回转体圆周分段数 (越大越光滑)
R_OUT = 100.0                 # 最大半径 -> 直径 200
E = 47.0                      # 赤道高度 = 上下壳分界 = 滑杆中心高度
FLOOR = 3.0                   # 底板厚
WALL = 3.0                    # 下壳壁厚
LID_TOP = 80.0                # 上壳顶面高度
DOME_R, DOME_H = 60.0, 28.0   # 灯罩
HOLE_R = 56.0                 # 上壳中心孔
CB_R, CB_D = 60.3, 3.0        # 灯罩沉台

# ---------------- 机构参数 ----------------
N = 6
PHI = [math.radians(60 * k) for k in range(N)]       # 6 个口
GAP = [math.radians(30 + 60 * k) for k in range(N)]  # 口与口之间 (卡扣位置)
S_U = 60.0                    # 舵机输出轴所在半径
R = 22.0                      # 曲柄半径 -> 行程 44
IN_DEG, OUT_DEG = 175.0, 5.0  # 舵机角度: 缩回 / 伸出

# SG90 (以安装耳底面为基准)
SV_L, SV_W = 22.5, 12.2       # 机身
EAR_L, EAR_T = 32.5, 2.5      # 安装耳总长 / 厚
EAR_TO_BOTTOM = 16.0          # 耳底 -> 机身底
EAR_TO_TOP = 6.7              # 耳底 -> 机身顶
EAR_TO_BOSS = 10.7            # 耳底 -> 齿轮凸台顶
EAR_TO_SHAFT = 13.9           # 耳底 -> 输出轴顶
SHAFT_OFF = 5.35              # 输出轴偏离机身中心
EAR_HOLE = 27.2               # 两个耳孔间距
HORN_PLATE = 12.8             # 耳底 -> 舵盘臂底面 (曲柄底面)

CRANK_T = 5.0
PIN_D, PIN_H = 5.0, 8.5
GAP_Z = 3.5                   # 曲柄顶面与滑杆轭板之间的间隙
ROD = 10.0                    # 滑杆截面 10x10
YOKE_T = 4.5                  # 轭板厚
BAR_TIP = 57.0                # 销子中心 -> 滑杆头

Z_EAR = E - ROD / 2 - GAP_Z - CRANK_T - HORN_PLATE   # 托架顶面 ~20.7
Z_CRANK = Z_EAR + HORN_PLATE                           # 曲柄底面 ~33.5
BODY_C = S_U - SHAFT_OFF                               # 舵机机身中心半径
GUIDE_R0 = S_U + R + 5.5 + 1.0                         # 导轨起点 (伸出时轭板外侧 +1)
CLR = 0.3                     # 通用配合间隙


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


def box_rz(name, r0, r1, w, z0, z1, phi=0.0, y=0.0):
    """径向盒子: 半径 r0..r1, 切向宽 w (中心偏 y), 高 z0..z1, 绕 Z 转 phi。"""
    return make_box(name, ((r0 + r1) / 2, y, (z0 + z1) / 2), (r1 - r0, w, z1 - z0), phi)


def make_cyl(name, c, r, h, axis='Z', phi=0.0, n=64):
    x, y = rot(c[0], c[1], phi)
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=(x, y, c[2]))
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = (0, math.pi / 2, phi) if axis == 'X' else (0, 0, phi)
    return _bake(o)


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
    """profile: [(r,z)...] 绕 Z 轴旋转成封闭实体。
    closed=False: 首尾点在轴上 (r=0); closed=True: 环形截面, 不碰轴, 末点连回首点。"""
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


def prism_rz(name, pts, w, phi):
    """(r,z) 平面多边形沿切向拉伸 w, 再绕 Z 转 phi。"""
    k = len(pts)
    verts = []
    for y in (-w / 2, w / 2):
        for r, z in pts:
            x, yy = rot(r, y, phi)
            verts.append((x, yy, z))
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    faces += [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    return mesh_obj(name, verts, faces)


def stadium(name, r0, r1, w, h, zc, phi):
    """横向跑道形 (宽 w, 高 h) 沿径向 r0..r1。"""
    rr, n = h / 2, 24
    yz = []
    for s in (1, -1):                       # 右半圆, 再左半圆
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


# ---------------- 零件 ----------------

def build_base():
    # 外轮廓: 下半个椭圆 (a=22,b=47), 底部在 45 度处截平 -> 打印无悬空
    a, b = R_OUT - 78.0, E
    t45 = math.degrees(math.atan(b / a))  # 斜率 = 1 的位置
    lo = ellipse_pts(78.0, E, a, b, -t45, 0, 40)
    r_bot = lo[0][0] - lo[0][1]
    outer = revolve("base", [(0, 0), (r_bot, 0)] + lo + [(0, E)])

    inner = ellipse_pts(78.0, E, a - WALL, b - FLOOR, -90, 0, 40)
    cav = revolve("cav", [(0, FLOOR)] + inner + [(R_OUT - WALL, E + 1), (0, E + 1)])

    # 留在空腔里的实体: 舵机托架 / 导轨块 / 卡扣根部 / 电源座加厚
    for phi, g in zip(PHI, GAP):
        cut(cav,
            box_rz("cradle", BODY_C - EAR_L / 2 - 2, BODY_C + EAR_L / 2 + 2, SV_W + 2 * CLR + 4,
                   FLOOR - 1, Z_EAR, phi),
            box_rz("guide", GUIDE_R0, R_OUT - 2.2, 32, FLOOR - 1, E + 2, phi),
            prism_rz("clip_root", [(89, 40), (97.8, 33), (97.8, E + 2), (89, E + 2)], 12, g))
    cut(cav, box_rz("jack_boss", 90, R_OUT, 16, FLOOR - 1, 28, GAP[0]))
    cut(outer, cav)

    for phi in PHI:
        cut(outer,
            # 舵机槽 (机身从上方放入, 耳朵搭在托架顶面)
            box_rz("pocket", BODY_C - SV_L / 2 - 0.35, BODY_C + SV_L / 2 + 0.35, SV_W + 2 * CLR,
                   FLOOR, Z_EAR + 1, phi),
            # 舵机线出口 (两端都开, 兼容不同出线方向)
            box_rz("wire_a", BODY_C - EAR_L / 2 - 3, BODY_C - SV_L / 2, 7, FLOOR, FLOOR + 9, phi),
            box_rz("wire_b", BODY_C + SV_L / 2, BODY_C + EAR_L / 2 + 3, 7, FLOOR, FLOOR + 9, phi),
            # 耳孔 (舵机自带自攻螺丝)
            make_cyl("ear1", (BODY_C - EAR_HOLE / 2, 0, Z_EAR - 4), 0.9, 8.2, phi=phi, n=16),
            make_cyl("ear2", (BODY_C + EAR_HOLE / 2, 0, Z_EAR - 4), 0.9, 8.2, phi=phi, n=16),
            # 滑杆导槽 (下半)
            box_rz("chan", GUIDE_R0 - 1, R_OUT + 6, ROD + 2 * CLR, E - ROD / 2 - CLR, E + 1, phi),
            # 外观: 跑道形凹口
            stadium("mouth", R_OUT - 4, R_OUT + 6, 30, 16, E, phi))

    for g in GAP:
        # 卡扣臂 + 卡钩 (上下都是 45 度斜面: 压下即扣, 用力上拔可取下)
        add(outer, prism_rz("clip", [(89.3, E - 0.5), (90.9, E - 0.5), (90.9, 56), (91.8, 56.9),
                                     (91.8, 58.1), (90.9, 59), (90.9, 63), (89.3, 63)], 10, g))

    # 电源插座孔 Ø8.2 (DC5.5 面板母座)
    cut(outer, make_cyl("jack", (95, 0, 16), 4.1, 20, axis='X', phi=GAP[0]))
    return outer


def build_lid():
    shoulder = ellipse_pts(63.3, E, R_OUT - 63.3, LID_TOP - E, 0, 90, 60)
    # 环形截面: 外肩 -> 顶面 -> 灯罩沉台 -> 中心孔 -> 内锥面 (悬空角 <52 度, 无需支撑) -> 底面
    # 灯罩座: 3mm 竖边 + 45 度锥面 (灯罩自定心, 无悬空)
    prof = shoulder + [(CB_R, LID_TOP), (CB_R, LID_TOP - CB_D),
                       (HOLE_R, LID_TOP - CB_D - (CB_R - HOLE_R)), (90, E)]
    outer = revolve("lid", prof, closed=True)
    for phi in PHI:
        cut(outer,
            box_rz("chan", 80, R_OUT + 6, ROD + 2 * CLR, E - 1, E + ROD / 2 + CLR, phi),
            stadium("mouth", R_OUT - 4, R_OUT + 6, 30, 16, E, phi))
    for g in GAP:
        cut(outer,
            box_rz("clip_pocket", 87.6, 91.2, 11, E - 1, 64.5, g),
            box_rz("clip_recess", 91.1, 92.2, 10.4, 55.6, 59.4, g))
    return outer


def build_dome():
    z0 = LID_TOP - CB_D                       # 灯罩坐在沉台上的高度
    seat = CB_R - HOLE_R                      # 45 度锥面高度
    top = ellipse_pts(0, z0, DOME_R, DOME_H, 0, 90, 48)
    prof = [(0, z0 - seat - 2.7), (HOLE_R - CLR, z0 - seat - 2.7), (HOLE_R - CLR, z0 - seat),
            (DOME_R, z0 - CLR)] + top[1:-1] + [(0, z0 + DOME_H)]
    return revolve("dome", prof)


def build_crank():
    """原点 = 舵机输出轴, z=0 为曲柄底面, 曲柄指向 +X。"""
    c = make_cyl("crank", (0, 0, CRANK_T / 2), 6.5, CRANK_T)
    add(c,
        make_box("c_arm", (R / 2, 0, CRANK_T / 2), (R, 10, CRANK_T)),
        make_cyl("c_tip", (R, 0, CRANK_T / 2), 5.5, CRANK_T),
        make_cyl("c_pin", (R, 0, CRANK_T + PIN_H / 2 - 0.01), PIN_D / 2, PIN_H + 0.02, n=32))
    cut(c,
        make_cyl("c_hole", (0, 0, CRANK_T / 2), 3.0, CRANK_T + 2, n=32),
        # 底部凹槽: 放 SG90 单臂舵盘 (长了就剪短)
        make_cyl("h_hub", (0, 0, 0.9), 4.1, 1.8 + 0.02, n=32),
        make_box("h_arm", (8, 0, 0.9), (16, 6.8, 1.82)),
        make_cyl("h_end", (16, 0, 0.9), 3.4, 1.82, n=32))
    return c


def build_bar():
    """原点 = 销子位置 (滑杆中心高度), +X 朝外伸出。"""
    b = make_box("bar", (BAR_TIP / 2, 0, 0), (BAR_TIP, ROD, ROD))
    y0, y1 = -0.8, R + 0.8          # 销子中心可活动范围
    w = PIN_D + 0.4
    add(b, make_box("yoke", (0, (y0 + y1) / 2, -ROD / 2 + YOKE_T / 2),
                    (w + 6, (y1 - y0) + w + 6, YOKE_T)))
    cut(b,
        make_box("slot", (0, (y0 + y1) / 2, 0), (w, y1 - y0, ROD + 4)),
        make_cyl("s0", (0, y0, 0), w / 2, ROD + 4, n=32),
        make_cyl("s1", (0, y1, 0), w / 2, ROD + 4, n=32),
        make_cyl("sock", (BAR_TIP - 7, 0, 0), 3.1, 15.02, axis='X', n=32))   # 插毛刷/羽毛
    return b


# ---- 只用于预览与干涉检查的假体 ----

def build_servo_dummy():
    s = box_rz("servo", BODY_C - SV_L / 2, BODY_C + SV_L / 2, SV_W,
               Z_EAR - EAR_TO_BOTTOM + 0.05, Z_EAR + EAR_TO_TOP)
    add(s,
        box_rz("ears", BODY_C - EAR_L / 2, BODY_C + EAR_L / 2, SV_W, Z_EAR + 0.05, Z_EAR + EAR_T),
        make_cyl("boss", (S_U, 0, Z_EAR + (EAR_TO_TOP + EAR_TO_BOSS) / 2), 5.8,
                 EAR_TO_BOSS - EAR_TO_TOP + 0.02),
        make_cyl("shaft", (S_U, 0, Z_EAR + (EAR_TO_BOSS + EAR_TO_SHAFT) / 2), 2.4,
                 EAR_TO_SHAFT - EAR_TO_BOSS + 0.02))
    return s


def build_electronics():
    pca = make_box("PCA9685", (0, 0, FLOOR + 0.05 + 11), (62.5, 25.4, 22))
    nano = box_rz("Nano", 34, 77, 18, FLOOR + 0.05, FLOOR + 12, math.radians(90))
    zl = LID_TOP - CB_D - (CB_R - HOLE_R) - 2.7 - 1.7   # 粘在灯罩底面
    led = make_cyl("LED_ring", (0, 0, zl), 18.5, 3.2)
    cut(led, make_cyl("led_in", (0, 0, zl), 11.5, 6))
    return [pca, nano, led]


# ---------------- 检查 ----------------

def report(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    d = obj.dimensions
    print(f"[{obj.name}] {d.x:.1f} x {d.y:.1f} x {d.z:.1f} mm, 非流形边 {bad}")
    return bad


def overhang(obj, limit_deg=55):
    """统计悬空角 > limit_deg (相对竖直) 且不贴床的下表面面积 (按当前摆放)。"""
    me = obj.data
    zmin = min((obj.matrix_world @ v.co).z for v in me.vertices)
    thr = -math.sin(math.radians(limit_deg))
    area = 0.0
    for p in me.polygons:
        n = (obj.matrix_world.to_3x3() @ p.normal).normalized()
        c = obj.matrix_world @ p.center
        if n.z < thr and c.z > zmin + 0.05:
            area += p.area
    return area


def pose(k, deg, crank, bar):
    phi, th = PHI[k], math.radians(deg)
    sx, sy = rot(S_U, 0, phi)
    crank.matrix_world = Matrix.Translation((sx, sy, Z_CRANK)) @ Matrix.Rotation(phi + th, 4, 'Z')
    px, py = rot(S_U + R * math.cos(th), 0, phi)
    bar.matrix_world = Matrix.Translation((px, py, E)) @ Matrix.Rotation(phi, 4, 'Z')


def tree_of(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def real_overlap(a, b):
    """BVH 粗筛会误报 (大三角面相邻但不相交), 用布尔求交确认真实重叠体积。"""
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


def check(cranks, bars, statics):
    hits = set()
    s_trees = {o.name: tree_of(o) for o in statics}
    s_objs = {o.name: o for o in statics}
    movers = cranks + bars

    def run(tag, deg):
        trees = {o.name: tree_of(o) for o in movers}
        for i, a in enumerate(movers):
            for b in movers[i + 1:]:
                if trees[a.name].overlap(trees[b.name]) and real_overlap(a, b):
                    hits.add((tag, a.name, b.name, deg))
            for name, t in s_trees.items():
                if trees[a.name].overlap(t) and real_overlap(a, s_objs[name]):
                    hits.add((tag, a.name, name, deg))

    steps = list(range(int(OUT_DEG), int(IN_DEG) + 1, 5)) + [int(IN_DEG)]
    for deg in steps:                      # A: 6 个同时动
        for k in range(N):
            pose(k, deg, cranks[k], bars[k])
        run("all", deg)
    for deg in steps:                      # B: 只有 1 个动, 其余缩回 (实际工作方式)
        for k in range(N):
            pose(k, deg if k == 0 else IN_DEG, cranks[k], bars[k])
        run("one", deg)
    return hits


# ---------------- 预览图 ----------------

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


# ---------------- 主流程 ----------------

def export(obj, name, dz):
    p = clone(obj, "exp_" + name)
    p.matrix_world = Matrix.Translation((0, 0, dz)) @ obj.matrix_world
    _bake(p)
    try:
        bpy.ops.wm.stl_export(filepath=os.path.join(OUT, name + ".stl"), export_selected_objects=True)
    except AttributeError:
        bpy.ops.export_mesh.stl(filepath=os.path.join(OUT, name + ".stl"), use_selection=True)
    oh = overhang(p)
    print(f"    -> {name}.stl  悬空(>55°)面积 {oh:.0f} mm²")
    bpy.data.objects.remove(p, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"托架顶面 z={Z_EAR:.1f}, 曲柄底面 z={Z_CRANK:.1f}, 导轨起点 r={GUIDE_R0:.1f}")

    base, lid, dome = build_base(), build_lid(), build_dome()
    crank_m, bar_m = build_crank(), build_bar()
    bad = 0
    for o in (base, lid, dome, crank_m, bar_m):
        bad += report(o)

    export(base, "base", 0)
    export(lid, "lid", -E)
    export(dome, "dome", -(LID_TOP - CB_D - (CB_R - HOLE_R) - 2.7))
    export(crank_m, "crank", 0)
    export(bar_m, "bar", ROD / 2)

    servo_m = build_servo_dummy()
    servos = [servo_m] + [clone(servo_m, f"servo_{k}") for k in range(1, N)]
    for k, s in enumerate(servos):
        s.name = f"servo_{k}"
        s.matrix_world = Matrix.Rotation(PHI[k], 4, 'Z')
    elec = build_electronics()
    cranks = [clone(crank_m, f"crank_{k}") for k in range(N)]
    bars = [clone(bar_m, f"bar_{k}") for k in range(N)]
    bpy.data.objects.remove(crank_m, do_unlink=True)
    bpy.data.objects.remove(bar_m, do_unlink=True)

    hits = check(cranks, bars, [base, lid, dome] + servos + elec)
    if hits:
        print(f"!! 干涉 {len(hits)} 处:")
        for h in sorted(hits)[:30]:
            print("   ", h)
    else:
        print("干涉检查通过: 单个/全部舵机 5~175 度全程无碰撞")
    if bad:
        print(f"!! 非流形边合计 {bad}")

    # 颜色
    col = {"base": (0.93, 0.93, 0.95, 1), "lid": (0.97, 0.97, 0.99, 1), "dome": (0.55, 0.45, 0.95, 1)}
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        o.color = col.get(o.name, (0.9, 0.9, 0.9, 1))
        if o.name.startswith("bar"):
            o.color = (1.0, 0.55, 0.15, 1)
        elif o.name.startswith("crank"):
            o.color = (0.2, 0.55, 0.95, 1)
        elif o.name.startswith("servo"):
            o.color = (0.15, 0.3, 0.8, 1)
        elif o.name in ("PCA9685", "Nano"):
            o.color = (0.1, 0.5, 0.2, 1)
        elif o.name == "LED_ring":
            o.color = (0.1, 0.1, 0.1, 1)

    # 预览: 0 号口伸出, 其余缩回
    for k in range(N):
        pose(k, OUT_DEG if k == 0 else IN_DEG, cranks[k], bars[k])
    render(os.path.join(IMG, "exterior.png"), (-260, -330, 260))
    render(os.path.join(IMG, "inside.png"), (-150, -230, 330), target=(0, 0, 20),
           hide=("lid", "dome"))
    render(os.path.join(IMG, "top_inside.png"), (0, 0, 420), target=(0, 0, 0),
           hide=("lid", "dome", "LED_ring"))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ufo_cat_toy.blend"))
    print("完成:", OUT)


if __name__ == "__main__":
    main()
