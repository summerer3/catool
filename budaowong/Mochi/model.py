"""Blender 4.2+ : blender -b -t 4 --python-exit-code 1 -P model.py"""
from math import cos, sin, sqrt, radians, pi
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

root = Path(__file__).resolve().parent
out = root / "STL"
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.unit_settings.system = 'METRIC'
s.unit_settings.scale_length = .001
s.unit_settings.length_unit = 'MILLIMETERS'
bpy.context.preferences.filepaths.save_version = 0
cream = (.97, .85, .66, 1)
sage = (.35, .63, .53, 1)


def turn(name, profile, color, ribs=False):
    n = 576 if ribs else 192
    verts, faces, prev = [], [], []
    for r, z in profile:
        ring = []
        for i in range(n if r else 1):
            a = 2*pi*i/n
            d = .68*cos(72*a)*max(0, (r-14)/43) if ribs else 0
            ring.append(len(verts))
            verts.append(((r+d)*cos(a), (r+d)*sin(a), z))
        if prev:
            for j in range(n):
                if len(prev) == 1:
                    faces.append((prev[0], ring[j], ring[j-1]))
                elif not r:
                    faces.append((prev[j-1], prev[j], ring[0]))
                else:
                    faces.append((prev[j-1], prev[j], ring[j], ring[j-1]))
        prev = ring
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    if profile[0] == profile[-1]:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.0001)
        bm.to_mesh(mesh)
        bm.free()
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(ob)
    ob.color = color
    return ob


def rod(name, a, r, z, slope, radius, length, color):
    x, y = sin(radians(a)), -cos(radians(a))
    v = Vector((x, y, -slope)).normalized()
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=length,
        location=(r*x, r*y, z), rotation=v.to_track_quat('Z', 'Y').to_euler())
    ob = bpy.context.object
    ob.name, ob.color = name, color
    return ob


def cut(ob, tool):
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("Bore", 'BOOLEAN')
    m.operation, m.solver, m.object = 'DIFFERENCE', 'EXACT', tool
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def box(name, size, center, color):
    bpy.ops.mesh.primitive_cube_add(location=center)
    ob = bpy.context.object
    ob.name, ob.dimensions, ob.color = name, size, color
    return ob


def export(ob, floor):
    path = str(out / (ob.name + ".stl"))
    clean = bmesh.new()
    clean.from_mesh(ob.data)
    bmesh.ops.remove_doubles(clean, verts=list(clean.verts), dist=.001)
    clean.to_mesh(ob.data)
    clean.free()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    ob.location.z = -floor
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, use_scene_unit=False)
    ob.location.z = 0
    bpy.ops.wm.stl_import(filepath=path, use_scene_unit=False)
    check = bpy.context.object
    bm = bmesh.new()
    bm.from_mesh(check.data)
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges), ob.name
    assert all(v.is_manifold for v in bm.verts)
    assert min(f.calc_area() for f in bm.faces) > 0 and bm.calc_volume(signed=True) > 0
    assert abs(min(v.co.z for v in bm.verts)) < .001
    seen, todo = set(), [next(iter(bm.verts))]
    while todo:
        v = todo.pop()
        if v not in seen:
            seen.add(v)
            todo.extend(e.other_vert(v) for e in v.link_edges)
    assert len(seen) == len(bm.verts)
    print("CHECK", ob.name, tuple(round(d, 2) for d in check.dimensions),
          len(bm.faces), "triangles", round(bm.calc_volume()/1000, 2), "cm3")
    bm.free()
    bpy.data.objects.remove(check, do_unlink=True)


arc = [(55*sin(radians(a)), 55-55*cos(radians(a))) for a in range(8, 91, 2)]
base = turn("01_Bowl", [(0, 0), (5, 0)] + arc + [
    (48, 55), (48, 64), (47, 65), (43, 65), (43, 55), (50, 48),
    (49, 39), (46, 32), (41, 24), (34, 17), (30.7, 17),
    (30.7, 13), (0, 13)], cream)
body = turn("02_Lantern", [(48.45, 55), (54.8, 55), (54.8, 58),
    (54, 66), (52, 74), (48, 84), (46, 93), (46, 111),
    (45, 114), (41, 118), (37, 118), (39, 111), (39, 94),
    (43, 90), (45, 83), (49, 73), (50, 68), (48.45, 66),
    (48.45, 55)], cream)
hat = turn("03_Parasol", [(0, 118), (56, 118), (57, 119), (57, 120)] +
    [(r, 120+22*(1-(r/57)**1.8)) for r in range(56, 8, -1)] +
    [(8, 142), (7, 144), (5, 146), (3, 147), (0, 147.4)], sage, True)
for a in (90, 180, 270):
    cut(base, rod("Pilot", a, 46, 60, 0, 1.25, 12, cream))
    cut(body, rod("Clearance", a, 52, 60, 0, 1.8, 12, cream))

lamps = []
for i in range(7):
    angle = (i-3)*20
    cut(body, rod("Optic", angle, 46, 101, .7, 2.85, 24, cream))
    lamps.append(rod("GP%d" % (i+2), angle, 42, 103.8, .7, 2.5, 7.6, (.93,.12,.06,1)))

steel = turn("Steel 60x20", [(0,13.4),(30,13.4),(30,33.4),(0,33.4)], (.28,.32,.36,1))
cells = box("3 AAA", (55, 39, 15), (0,0,42), (.12,.15,.17,1))
pico = box("Pico", (51,21,5), (0,0,114), (.04,.35,.21,1))
for part, z in [(base,0), (body,55), (hat,118)]:
    export(part, z)

s.render.engine = 'BLENDER_WORKBENCH'
s.render.resolution_x = s.render.resolution_y = 1000
s.render.resolution_percentage = 100
s.display.shading.color_type = 'OBJECT'
s.display.shading.show_cavity = True
s.display.shading.cavity_type = 'BOTH'
s.view_settings.view_transform = 'Standard'
s.render.film_transparent = True
bpy.ops.object.camera_add()
cam = s.camera = bpy.context.object
cam.data.type = 'ORTHO'


def photo(name, height, span):
    cam.data.ortho_scale = span
    cam.location = (160, -440, height+145)
    cam.rotation_euler = (Vector((0,0,height))-cam.location).to_track_quat('-Z','Y').to_euler()
    s.render.filepath = str(root / (name+".png"))
    bpy.ops.render.render(write_still=True)


for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.shading.color_type = 'OBJECT'
        area.spaces.active.region_3d.view_distance = 280
        area.spaces.active.region_3d.view_location = (0,0,74)
photo("Mochi", 74, 186)
bpy.ops.wm.save_as_mainfile(filepath=str(root/"Mochi.blend"))
for ob, dz in [(steel,58),(cells,71),(body,87),(pico,111),(hat,129)]:
    ob.location.z += dz
for ob in lamps:
    ob.location.z += 87
photo("Assembly", 139, 318)
