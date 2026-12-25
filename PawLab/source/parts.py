"""Solids in mm. One coordinate system for manufacturing, animation and tests."""
import csv
import json
import math
from collections import Counter
from itertools import combinations, product
from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection as CS, Manifold as M, Mesh64, OpType

ROOT = Path(__file__).resolve().parents[1]
KITS = ('01_moving_line', '02_burrow', '03_sundae', '04_comet',
        '05_bounce', '06_perch', '07_mimi')
CREAM, MILK, INK = 'FFFAEF', 'FCFCFF', '223142'
MINT, CORAL, SUN, SKY = 'ACDFCA', 'FF969B', 'FF962B', '78CDF6'
STEEL, GOLD, TEAL, RED = 'AFBCC9', 'D7A452', '247B75', 'E72C49'
BLUE, ORANGE, CLEAR = '0B98E0', 'FF9213', 'BDE7F0'
ZERO = (0, 0, 0)
RX, RY, FLIP = (90, 0, 0), (0, 90, 0), (180, 0, 0)


def union(items):
    return M.batch_boolean(list(items), OpType.Add)


def cut(part, items):
    return M.batch_boolean([part, *items], OpType.Subtract)


def place(part, pos, rot=ZERO):
    return part.rotate(rot).translate(pos)


def cyl(r, a, b, x=0, y=0, n=64):
    return M.cylinder(b-a, r, r, n).translate((x, y, a))


def axle(r, a, b, y=0, z=0, n=64):
    return place(cyl(r, a, b, n=n), (0, y, z), RY)


def drum(r, a, b, x=0, z=0, n=64):
    return place(cyl(r, a, b, n=n), (x, 0, z), (-90, 0, 0))


def ann(r, bore, a, b, n=96):
    return cyl(r, a, b, n=n) - cyl(bore, a-1, b+1, n=n)


def ring(radius, tube, z, n=96):
    return CS.circle(tube, 16).translate((radius, z)).revolve(n)


def roundrect(w, d, r):
    return CS.square((w-2*r, d-2*r), True).offset(r, quality=48)


def slab(w, d, a, b, r=0, x=0, y=0):
    profile = roundrect(w, d, r) if r else CS.square((w, d), True)
    return profile.extrude(b-a).translate((x, y, a))


def box(x, y, z, w, d, h, r=0):
    if not r:
        return M.cube((w, d, h), True).translate((x, y, z))
    assert min(w, d, h) >= 2*r
    ball = M.sphere(r, 24)
    return M.batch_hull([ball.translate((x+i, y+j, z+k)) for i, j, k in
                         product(*[(-a/2+r, a/2-r) for a in (w, d, h)])])


def egg(pos, sizes, n=48):
    return M.sphere(1, n).scale(sizes).translate(pos)


def lathe(points, n=128):
    area2 = sum(x*v-y*u for (x, y), (u, v) in zip(points, points[1:]+points[:1]))
    return CS([points if area2 > 0 else points[::-1]]).revolve(n)


def profiled(sections):
    # Keep matching vertices joined across angles, even on non-planar cam faces.
    v = np.array(sections, dtype='f8')
    i = np.arange(v.shape[0]*v.shape[1]).reshape(v.shape[:2])
    j = np.roll(i, -1, axis=0)
    a, b = np.roll(i, -1, axis=1), np.roll(j, -1, axis=1)
    f = np.stack((i, j, b, i, b, a), axis=2).astype('uint64')
    return M(Mesh64(v.reshape(-1, 3), f.reshape(-1, 3)))


def arc(x, y, r, start, end, n=10):
    return [(x+r*math.cos(a), y+r*math.sin(a))
            for a in np.linspace(math.radians(start), math.radians(end), n+1)]


def radial(dist, angle, z=0):
    return (dist*math.cos(math.radians(angle)), dist*math.sin(math.radians(angle)), z)


def spin(solid, angle):
    return solid.rotate((0, 0, angle))


def xz(profile, y0, y1):
    return place(profile.extrude(y1-y0), (0, y1, 0), RX)


def rod(a, b, r, n=24):
    v = np.subtract(b, a)
    angle = math.degrees(math.atan2(v[1], v[0]))
    tilt = math.degrees(math.atan2(math.hypot(*v[:2]), v[2]))
    return place(cyl(r, 0, np.linalg.norm(v), n=n), a, (0, tilt, angle))


def pipe(points, r, n=12):
    balls = [M.sphere(r, n).translate(p) for p in points]
    return union(M.batch_hull([a, b]) for a, b in zip(balls, balls[1:]))


def coil(radius, length, turns, wire, z=0):
    return pipe([(radius*math.cos(a), radius*math.sin(a), z+s*length)
                 for s in np.linspace(0, 1, int(14*turns)+1)
                 for a in [2*math.pi*s*turns]], wire, 8)


def dshaft(a, b, fit=.08):
    return cyl(1.5+fit, a, b) - box(0, 3+fit, (a+b)/2, 6, 4, b-a+2)


def lock_flat(kit, blank, z, length, radius, delta, motion, pos=ZERO, rot=ZERO):
    # An M3 tapped cross-hole restrains the shaft axially. CAD shows the thread core only.
    hole = drum(1.25, 0, radius+2, 0, z)
    if radius > length+3:
        hole += drum(1.86, length+1.6, radius+2, 0, z)
    screw = drum(1.19, 1, 1+length, 0, z)-drum(.86, length-.38, length+2, 0, z, 6)
    kit.buy(f'M3×{length} 平端止付', place(screw, pos, rot), INK, delta, 'rotor', motion)
    return place(blank-hole, pos, rot)


def post(x, y, bottom, top, depth=9, r=4):
    return cyl(r, bottom, top, x, y) - cyl(1.22, bottom-1, bottom+depth, x, y)


def screw_hole(x, y, bottom, top, sunk=0):
    hole = cyl(1.77, bottom-1, top+1, x, y)
    if sunk:
        hole += cyl(3.35, bottom-1, bottom+sunk, x, y)
    return hole


def ensure_mesh(name, shape):
    if shape.is_empty() or shape.volume() <= 0:
        raise ValueError(f'{name}: {shape.status()} / empty or inverted')
    mesh = shape.to_mesh64()
    return np.asarray(mesh.vert_properties[:, :3]), np.asarray(mesh.tri_verts)


def write_stl(folder, code, solid, orientation):
    v, f = ensure_mesh(code, solid.rotate(orientation))
    center = (v.max(axis=0)+v.min(axis=0))/2
    center[2] = v[:, 2].min()
    mesh = trimesh.Trimesh(v-center, f, process=False)
    path = folder / (code+'.stl')
    mesh.export(path)
    actual = trimesh.load_mesh(path, process=True)
    contact = actual.area_faces[actual.triangles[:, :, 2].max(axis=1) < .02].sum()
    if not (actual.is_volume and actual.body_count == 1 and
            actual.area_faces.min() > 0 and abs(actual.bounds[0, 2]) < .001 and contact >= 6 and
            np.max(abs(actual.extents-mesh.extents)) < .002 and
            abs(actual.volume-solid.volume()) < .0002*solid.volume()):
        raise ValueError((code, 'STL validation failed', actual.is_volume, actual.body_count,
                          actual.area_faces.min(), actual.extents, actual.volume, contact))
    return dict(size=actual.extents.round(2).tolist(), triangles=len(actual.faces),
                cc=round(actual.volume/1000, 3), area=round(actual.area/100, 2),
                bed_mm2=round(float(contact), 2))


def save_csv(path, header, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


class Kit:
    def __init__(self, number, center, width, azimuth, elevation):
        self.key = KITS[number-1]
        self.dir = ROOT / self.key
        self.view = dict(center=center, width=width, az=azimuth, el=elevation)
        self.nodes = []
        self.shapes = []
        self.prints = {}
        self.gaps = []
        self.sweeps = []

    def _add(self, shape, label, color, delta, group, motion, kind, code, check):
        self.nodes.append(dict(label=label, color=color, delta=delta, group=group, motion=motion,
                               kind=kind, code=code, check=check))
        self.shapes.append(shape)
        return shape

    def part(self, code, label, shape, color, delta, group='case', rot=ZERO,
             motion='', note='平面贴床'):
        shape = shape.simplify(.0005).remove_degenerates()
        if len(shape.decompose()) != 1:
            raise ValueError((code, 'disconnected', [v.volume() for v in shape.decompose()]))
        if code in self.prints:
            before = self.shapes[self.prints[code]['index']]
            if abs(before.volume()-shape.volume()) > max(.05, shape.volume()*.0002):
                raise ValueError(f'non-identical copies of {code}')
        else:
            self.prints[code] = dict(index=len(self.nodes), label=label, color=color,
                                     rot=rot, note=note)
        return self._add(shape, label, color, delta, group, motion, 'print', code, True)

    def buy(self, label, shape, color, delta=ZERO, group='drive', motion='', check=True):
        return self._add(shape, label, color, delta, group, motion, 'buy', '', check)

    def detail(self, label, shape, color, delta=ZERO, group='drive', motion=''):
        return self._add(shape, label, color, delta, group, motion, 'detail', '', False)

    def lure(self, label, shape, color, delta=ZERO, motion=''):
        return self.buy(label, shape, color, delta, 'soft', motion, False)

    def gap(self, label, a, b, minimum):
        gap = a.min_gap(b, 20)
        if gap < minimum-0.001:
            raise ValueError(f'{label}: {gap:.4f} < {minimum}')
        self.gaps.append((label, round(gap, 3), minimum))

    def sweep(self, label, frames, stationary, minimum):
        vals = [moving.min_gap(stationary, 12) for moving in frames]
        if min(vals) < minimum-.001:
            raise ValueError(f'{label}: frame {np.argmin(vals)} = {min(vals):.4f} < {minimum}')
        self.sweeps.append((label, len(vals), round(min(vals), 3), minimum))

    def collisions(self):
        pairs = 0
        errors = []
        ids = [i for i, n in enumerate(self.nodes) if n['check']]
        boxes = {i: np.array(self.shapes[i].bounding_box()) for i in ids}
        for i, j in combinations(ids, 2):
            a, b = boxes[i], boxes[j]
            if np.any(np.minimum(a[3:], b[3:])-np.maximum(a[:3], b[:3]) < .001):
                continue
            pairs += 1
            overlap = self.shapes[i] ^ self.shapes[j]
            if overlap.volume() > .02:
                errors.append((self.nodes[i]['label'], self.nodes[j]['label'],
                               round(overlap.volume(), 3), np.round(overlap.bounding_box(), 2)))
        if errors:
            raise ValueError(f'{self.key} positive interference mm³: {errors}')
        return len(ids), pairs

    def save(self, scratch):
        folder = self.dir / 'STL'
        folder.mkdir(parents=True, exist_ok=True)
        counts = Counter(n['code'] for n in self.nodes)
        for code, row in self.prints.items():
            row.update(write_stl(folder, code, self.shapes[row['index']], row['rot']))
            row['count'] = counts[code]
        checks = self.collisions()
        data = {}
        for i, (n, shape) in enumerate(zip(self.nodes, self.shapes)):
            v, f = ensure_mesh(n['label'], shape)
            data[f'v{i}'] = v.astype('f4')
            data[f'f{i}'] = f.astype('i4')
        scratch.mkdir(parents=True, exist_ok=True)
        np.savez(scratch / (self.key+'.npz'), **data)
        summary = dict(view=self.view, nodes=self.nodes, parts=self.prints, gaps=self.gaps,
                       sweeps=self.sweeps, checked=checks)
        (self.dir/'assembly.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                              encoding='utf-8')
        save_csv(self.dir/'打印清单.csv', ['STL', '名称', '件数', '原色 HEX', '摆正后 XYZ mm',
                                       '单件实体 cm³', '近底接触 mm²', '三角面', '方向与支撑'],
                 ([key+'.stl', row['label'], row['count'], '#'+row['color'],
                   ' × '.join(map(str, row['size'])), row['cc'], row['bed_mm2'], row['triangles'], row['note']]
                  for key, row in self.prints.items()))
        print(self.key, 'STLs', len(self.prints), 'pieces', sum(counts[c] for c in self.prints),
              'solids/pairs', checks, 'gaps', self.gaps, 'sweeps', self.sweeps, flush=True)


def n20(k, face, rot=ZERO, delta=(0, 0, -22)):
    def at(s):
        return place(s, face, rot)
    body = slab(12, 10, -25, -9, 2)
    head = slab(12, 10, -9, 0, .6)
    k.buy('N20 电机', at(body), STEEL, delta)
    k.buy('减速箱', at(head), GOLD, delta)
    k.buy('轴肩与 D 轴', at(cyl(2.95, 0, 1.1)+dshaft(.9, 10, 0)), STEEL, delta)
    for z in (-7.2, -2.3):
        k.detail('齿箱接缝', at(slab(12.06, 10.06, z, z+.45, .55)), '88613C', delta)
    k.detail('端盖', at(slab(12.05, 10.05, -25.1, -22.9, 1.9)), INK, delta)
    return at(body+head)


def sleeve(length=19, roof=2.5):
    outer = slab(17, 15, -length, roof, 1.6)
    return outer-slab(12.55, 10.55, -length-1, 0, .45)-cyl(3.5, -2, roof+1)


def push(k, pos, rot=ZERO, color=MILK, delta=(0, 0, 18), group='cover', cap=True):
    def at(s):
        return place(s, pos, rot)
    k.buy('M7 常开按钮', at(cyl(3.45, -11, .4)), INK, delta, group)
    if cap:
        k.buy('按钮帽', at(lathe([(0, .4), (4.8, .4), (4.8, .9),
                                  (4.35, 1.5), (0, 1.65)], 56)), color, delta, group)
    return at(cyl(3.71, -12, 2))


def slide(k, pos, rot=ZERO, delta=ZERO, mode=False, depth=3.2, color=INK):
    def at(s):
        return place(s, pos, rot)
    k.buy('模式拨档' if mode else '电源拨档', at(box(0, 0, -depth-3.5, 19, 6, 7)),
          INK, delta, 'circuit')
    k.buy('拨杆', at(box(0, 0, 1-depth/2, 3, 2.5, 2+depth, .45)),
          color, delta, 'circuit')
    return at(slab(11.8, 3.8, -depth-1, 3, 1)+box(0, 0, -depth-4, 19.5, 6.6, 8))


def xiao(k, port, rot=ZERO, delta=ZERO, wall=3):
    # Local +Y points into the enclosure. The socket is recessed 1.6 mm from the PCB edge.
    def at(s):
        return place(s, port, rot)
    k.buy('XIAO ESP32C3', at(box(0, wall+10.6, -2, 17.8, 21, 1.1)), TEAL, delta, 'circuit')
    k.buy('USB-C 座', at(box(0, wall+2.25, .2, 9.3, 7.5, 3.3, .7)),
          STEEL, delta, 'circuit')
    k.buy('射频罩', at(box(0, wall+13, -.25, 13, 11, 2.4, .35)), STEEL, delta, 'circuit')
    k.detail('USB-C 内舌', at(box(0, wall-1.6, .2, 7.9, .3, 1.8, .1)), INK, delta, 'circuit')
    k.detail('焊盘', at(union(cyl(.7, -1.6, -1.29, x, wall+3+i*2.54, 12)
                              for i in range(7) for x in (-8.2, 8.2))), GOLD, delta, 'circuit')
    return at(box(0, 0, 0, 14.2, 2*wall+1, 8.2, 2))


def bridge(k, pos, rot=ZERO, delta=ZERO):
    def at(s):
        return place(s, pos, rot)
    k.buy('DRV8833 板', at(box(0, 0, -1.6, 20.4, 13, 1.2, .4)), '344357', delta, 'circuit')
    k.buy('H 桥', at(box(0, 0, .5, 7, 5, 3, .35)), INK, delta, 'circuit')
    k.detail('驱动焊盘', at(union(cyl(.72, -1.2, -.89, i*2.54, y, 12)
                                for y in (-5.5, 5.5) for i in np.arange(-3.5, 4))),
             GOLD, delta, 'circuit')


def battery(k, pos, rot=ZERO, delta=ZERO):
    k.buy('带保护成品电池包', place(box(0, 0, 0, 34, 21, 8, 1), pos, rot),
          '9DA8B6', delta, 'circuit')
    k.detail('包边', place(box(14.7, 0, 0, 4, 21.15, 8.15, 1), pos, rot), GOLD, delta, 'circuit')


def pir(k, pos, rot=ZERO, delta=ZERO):
    k.buy('AM312 探头', place(cyl(5, -13, .3)+egg((0, 0, 0), (5, 5, 4.3)), pos, rot),
          MILK, delta, 'circuit')
    return place(cyl(5.35, -14, 2), pos, rot)


def suction(k, x, y, r, delta=(0, 0, -26)):
    cup = lathe([(0, 0), (7, 0), (7, -2.2), (.75*r, -4.2), (r, -6.2),
                 (r, -7), (.9*r, -7), (.65*r, -5.6), (0, -4)])
    k.buy('M4 蘑菇吸盘', cup.translate((x, y, 0)), CLEAR, delta, 'base')
    k.buy('吸盘螺柱', cyl(2, 0, 9, x, y), STEEL, delta, 'base')
    k.buy('M4 螺母', cyl(4.04, 3.2, 6.8, x, y, 6)-cyl(2.1, 2, 8, x, y), STEEL, delta, 'base')
    return cyl(2.28, -2, 6, x, y)
