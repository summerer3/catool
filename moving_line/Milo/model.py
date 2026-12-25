"""Blender 5: blender -b --python-exit-code 1 -P model.py"""
import bpy
import bmesh
import math
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parent
out = root / 'STL'
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
s = bpy.context.scene
s.unit_settings.system = 'METRIC'
s.unit_settings.scale_length = .001
s.unit_settings.length_unit = 'MILLIMETERS'
blue = (.29,.52,.88,1)
white = (.98,.94,.85,1)
dark = (.09,.15,.23,1)

def box(x,y,z,w,d,h,r=0):
    bpy.ops.mesh.primitive_cube_add(location=(x,y,z))
    a = bpy.context.object
    a.dimensions = w,d,h
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if r:
        b=a.modifiers.new('Soft','BEVEL')
        b.width=r
        b.segments=8
        bpy.ops.object.modifier_apply(modifier=b.name)
    return a

def cyl(x,y,z,r,h):
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=r,depth=h,location=(x,y,z))
    return bpy.context.object

def cut(a,b,op='DIFFERENCE'):
    bpy.context.view_layer.objects.active=a
    m=a.modifiers.new('Fit','BOOLEAN')
    m.operation=op
    m.object=b
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(b,do_unlink=True)

def paint(a,name,color):
    a.name=name
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=color
    mat.use_nodes=True
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=color
    a.data.materials.clear()
    a.data.materials.append(mat)
    return a

def export(a,name,color):
    paint(a,name,color)
    bpy.ops.object.select_all(action='DESELECT')
    a.select_set(True)
    bpy.context.view_layer.objects.active=a
    bpy.ops.object.transform_apply(location=True,rotation=False,scale=False)
    bm=bmesh.new()
    bm.from_mesh(a.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    assert all(e.is_manifold and e.is_contiguous for e in bm.edges),name
    assert bm.calc_volume(signed=True)>0 and min(f.calc_area() for f in bm.faces)>0,name
    print('CHECK',name,tuple(round(v,2) for v in a.dimensions),round(bm.calc_volume()/1000,2),'cm3')
    bm.free()
    bpy.ops.wm.stl_export(filepath=str(out/(name+'.stl')),export_selected_objects=True)
    return a

def shell(main):
    w,d=(92,84) if main else (62,62)
    name='A' if main else 'B'
    # Fillet vertical edges only by trimming a taller rounded blank.
    def blank(width,depth,height,r,z):
        a=box(0,0,z,width,depth,height+2*r+2,r)
        cut(a,box(0,0,z,width+4,depth+4,height),'INTERSECT')
        return a
    a=blank(w,d,41,9,23.5)
    cut(a,blank(w-5,d-5,40,6.5,20))
    base=blank(w,d,3,9,1.5)
    cut(base,cyl(0,0,2,2.25,8))
    for x in (-w/2+8,w/2-8):
        for y in (-d/2+8,d/2-8):
            cut(a,cyl(x,y,22,4.8,38),'UNION')
            cut(a,cyl(x,y,8,1.25,14))
            cut(base,cyl(x,y,2,1.75,8))
    if main:
        cut(a,box(0,10,27,17,15,28),'UNION')
        cut(a,box(0,10,25,12.4,10.4,30))
        cut(a,cyl(0,10,42,3.5,8))
        cut(a,cyl(0,-24,42,3.65,8))
        cut(a,box(-45,-12,9,10,16,16))
    else:
        cut(a,cyl(0,0,42,2.2,8))
    export(a,name+'_shell',blue)
    export(base,name+'_floor',white)
    return a,base

def wheel(main):
    profile=[(21,0),(22,1),(22,2),(18,6),(18,8),(22,12),(22,13),(21,14)]
    if not main:
        profile.extend([(6.58,14),(6.58,9),(4.7,9),(4.7,5),(6.58,5),(6.58,0)])
    verts=[]
    faces=[]
    prev=[]
    for r,z in profile:
        ring=[]
        for i in range(96):
            t=math.tau*i/96
            ring.append(len(verts))
            verts.append((r*math.cos(t),r*math.sin(t),z))
        if prev:
            for i in range(96):
                faces.append((prev[i-1],prev[i],ring[i],ring[i-1]))
        elif main:
            faces.append(tuple(reversed(ring)))
        prev=ring
    if main:
        faces.append(tuple(prev))
    else:
        for i in range(96):
            faces.append((prev[i-1],prev[i],i,(i-1)%96))
    mesh=bpy.data.meshes.new('Drum')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    a=bpy.data.objects.new('Drum',mesh)
    s.collection.objects.link(a)
    if main:
        shaft=cyl(0,0,4,1.59,10)
        cut(shaft,box(0,3.08,4,6,4,12))
        cut(a,shaft)
    return export(a,'A_drive' if main else 'B_roller',white)

def module(main,x,y):
    parts=list(shell(main))
    rotor=wheel(main)
    rotor.location=(0,10 if main else 0,45)
    parts.append(rotor)
    parts.append(paint(cyl(0,0,-6,24,4),'Suction reference',white))
    if main:
        parts.append(paint(cyl(0,-24,45,5,3),'Button',white))
        parts.append(paint(box(0,10,27.5,12,10,25),'N20',dark))
    else:
        parts.append(paint(cyl(0,0,61,3.5,4),'M4',dark))
    for a in parts:
        a.location+=Vector((x,y,0))
    return parts

module(True,-57,-42)
slave=module(False,45,-42)
for x in (-57,45):
    for obj in slave:
        clone=obj.copy()
        s.collection.objects.link(clone)
        clone.location+=Vector((x-45,87,0))

def aim(obj):
    obj.rotation_euler=(Vector((-6,0,17))-obj.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.object.camera_add(location=(175,-370,325))
s.camera=bpy.context.object
aim(s.camera)
s.camera.data.type='ORTHO'
s.camera.data.ortho_scale=300
s.camera.data.clip_end=2000
s.render.engine='CYCLES'
s.cycles.samples=6
s.render.resolution_x=1080
s.render.resolution_y=840
s.render.resolution_percentage=100
s.world=bpy.data.worlds.new('Studio')
s.world.color=(.65,.73,.86)
paint(box(0,0,-10,1500,1500,4),'Stage',(.79,.84,.9,1))
bpy.ops.object.light_add(type='AREA',location=(-160,-150,300))
light=bpy.context.object
light.data.energy=1450000
light.data.size=200
aim(light)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_distance=300
        area.spaces.active.shading.color_type='MATERIAL'
s.render.filepath=str(root/'Milo.png')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Milo.blend'))
bpy.ops.render.render(write_still=True)
