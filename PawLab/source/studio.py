"""Blender 5: assemble the exact solids, keyframe the mechanism and light the studio."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

SOURCE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE))
from motion import belt_path, CENTRES, RADII, travel

ROOT = SOURCE.parent
CLIP = 72
STEPS = ['外形与尺寸', '分件辨认', '底座与支承', '装传动', '布置电路', '检查行程', '合壳', '操作与停机']
GROUPS = {'case': '01 / Housing', 'base': '02 / Supports', 'drive': '03 / Motor',
          'rotor': '04 / Mechanism', 'circuit': '05 / Electronics',
          'cover': '06 / Covers', 'soft': '07 / Soft accessories'}
ORIGIN = (0, 0, 0)
TRACK = np.array(belt_path())
DIST = np.r_[0, np.linalg.norm(np.diff(TRACK, axis=0), axis=1).cumsum()]


def linear(code):
    rgb = [int(code[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x < .04045 else ((x+.055)/1.055)**2.4 for x in rgb)


def material(code, soft=False):
    name = ('Fibre ' if soft else 'Satin ')+code
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*linear(code), 1)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Roughness'].default_value = .64 if soft else .31
    bs.inputs['Coat Weight'].default_value = 0 if soft else .17
    if code in ('AFBCC9', 'D7A452'):
        bs.inputs['Metallic'].default_value = .65
    if code == 'BDE7F0':
        bs.inputs['Transmission Weight'].default_value = .54
        bs.inputs['Roughness'].default_value = .13
        mat.diffuse_color = (.44, .74, .8, 1)
    if soft:
        bs.inputs['Sheen Weight'].default_value = .35
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 116
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .45
        bump.inputs['Distance'].default_value = .18
        links.new(noise.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs['Normal'], bs.inputs['Normal'])
    return mat


def fluff(v, f):
    rng = np.random.default_rng(117)
    size = (v.max(axis=0)-v.min(axis=0))/2
    center = v.min(axis=0)+size
    n = 4400
    u = rng.normal(size=(n, 3))
    u /= np.linalg.norm(u, axis=1)[:, None]
    tangent = np.cross(u, [0, 0, 1])*.23
    bitangent = np.cross(tangent, u)
    tips = u*size*rng.uniform(1.04, 1.16, (n, 1))+tangent*2.2
    roots = u*size*.986
    fibers = np.stack([roots+tangent, roots-tangent, roots+bitangent, tips], axis=1)
    tris = np.arange(n)[:, None, None]*4+np.array([[[0, 1, 3], [2, 0, 3], [1, 2, 3]]])
    return np.vstack((v, center+fibers.reshape(-1, 3))), np.vstack((f, len(v)+tris.reshape(-1, 3)))


def objects(scene, folder, scratch, info):
    layers = {}
    for key, label in GROUPS.items():
        layer = bpy.data.collections.new(label)
        scene.collection.children.link(layer)
        layers[key] = layer
    archive = np.load(scratch/(folder.name+'.npz'))
    for i, node in enumerate(info['nodes']):
        v, f = archive['v'+str(i)], archive['f'+str(i)]
        if node['label'] in ('蓝绒球', '短绒球', '无硬芯绒球', '布绒标'):
            v, f = fluff(v, f)
        center = (v.min(axis=0)+v.max(axis=0))/2
        name = (node['code'] or node['kind'])+' · '+node['label']
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata((v-center).tolist(), [], f.tolist())
        mesh.update()
        mesh.polygons.foreach_set('use_smooth', np.ones(len(f), dtype=bool))
        mesh.set_sharp_from_angle(angle=.57)
        ob = bpy.data.objects.new(name, mesh)
        layers[node['group']].objects.link(ob)
        ob.data.materials.append(material(node['color'], node['group'] == 'soft'))
        ob.location = center
        ob.rotation_mode = 'QUATERNION'
        ob['category'] = node['kind']
        ob['part_number'] = node['code']
        ob['assembled_mm'] = list(map(float, center))
        node['object'] = ob
        node['home'] = Vector(center)
        node['sample'] = v[::max(1, len(v)//420)]
    archive.close()


def rotate(angle, axis, origin=ORIGIN):
    return Matrix.Translation(origin) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-Vector(origin))


def stretch(s, axis, origin):
    return Matrix.Translation(origin) @ Matrix.Scale(float(s), 4, axis) @ Matrix.Translation(-Vector(origin))


def action(tag, t):
    turn = 2*math.pi*t
    if tag.startswith('pulley'):
        i = int(tag[-1])
        return rotate(1.0*t*DIST[-1]/RADII[i], 'Z', (*CENTRES[i], 55))
    if tag == 'flag':
        p = (t*DIST[-1]+DIST[21]+96) % DIST[-1]
        xyz = [np.interp(p, DIST, a) for a in TRACK.T]
        return Matrix.Translation(Vector(xyz)-Vector((0, -94.99, 55)))
    if tag == 'cam':
        return rotate(turn, 'Z')
    if tag.startswith(('side', 'lift', 'springH', 'springV')):
        i = int(tag[-1])
        up = tag.startswith(('lift', 'springV'))
        a = 90*i+45*up
        disp = float(travel(t*360-a, up))
        direct = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        if tag.startswith('springH'):
            return stretch((20.5-disp)/(7.5 if not i else 20.5), direct, direct*69.75)
        if tag.startswith('springV'):
            return stretch(1-disp/16.2, (0, 0, 1), (0, 0, 32.75))
        return Matrix.Translation((0, 0, disp) if up else direct*(disp-(13 if not i else 0)))
    if tag in ('reel', 'tip', 'thread', 'pop', 'puff'):
        move = (1-math.cos(turn*2))/2
        compression = max(0, 1-5*move)
        if tag == 'reel':
            return rotate(-move*6, 'X', (0, -8, 132))
        if tag == 'thread':
            return stretch(1+(move*54-compression*14)/82, (0, 0, 1), (0, 0, 132))
        if tag == 'pop':
            return stretch(1-14*compression/17, (0, 0, 1), (0, 0, 157.75))
        return Matrix.Translation((0, 0, (54*move if tag == 'puff' else 0)-14*compression))
    if tag in ('left', 'right'):
        return rotate(turn*2 if tag == 'left' else turn*2+3*math.sin(turn), 'X')
    if tag == 'tail':
        return rotate(.22*math.sin(turn*3), 'Z', (0, 74, -7))
    if tag in ('crank', 'crank_line', 'hang', 'tassel'):
        angle = 4*turn
        if tag == 'crank':
            return rotate(angle, 'Y')
        v0 = Vector((11, 0, 32))
        v = Vector((11*math.cos(angle), 0, 32-11*math.sin(angle)))
        if tag == 'crank_line':
            anchor = Vector((0, 24.7, -32))
            return (Matrix.Translation(anchor) @ v0.rotation_difference(v).to_matrix().to_4x4()
                    @ Matrix.Scale(v.length/v0.length, 4) @ Matrix.Translation(-anchor))
        dz = v.length-v0.length
        if tag == 'hang':
            return stretch(1-dz/52, (0, 0, 1), (0, 0, -32))
        return Matrix.Translation((0, 0, dz))
    if tag == 'wand':
        return rotate(2.1*turn, 'X', (0, 0, 29))
    if tag == 'pendant':
        return Matrix.Translation((0, -29.8*math.sin(2.1*turn), 29.8*(math.cos(2.1*turn)-1)))
    if tag == 'cat':
        return rotate(turn+1.3*math.sin(1.5*turn), 'Z')
    if not tag:
        return Matrix.Identity(4)
    raise ValueError(tag)


def visible(num, node, chapter):
    group = node['group']
    if num == 1 and chapter in (3, 4, 5) and (node['home'].x > 0 or node['home'].y > 0):
        return False
    if chapter in (0, 7):
        return True
    if chapter in (1, 6):
        return group != 'soft'
    if chapter == 2:
        if num == 5:
            return group in ('base', 'case')
        if num in (3, 4):
            return group in ('base', 'case', 'cover')
        return group in ('case', 'base', 'cover') and node['motion'] == ''
    if chapter == 3:
        return group in ('drive', 'rotor')
    if chapter == 4:
        return group in ('circuit', 'drive') or '按钮' in node['label']
    if chapter == 5:
        if num == 4 and node['motion'] == 'right':
            return False
        if num == 6 and node['motion'] == 'wand':
            return True
        return group in ('drive', 'rotor', 'circuit') or (num == 5 and node['motion'] in ('crank_line', 'hang', 'tassel'))
    raise ValueError(chapter)


def view_angle(number, view, chapter, t):
    az, el = view['az'], view['el']
    if chapter in (1, 6):
        az, el = {3: (34, 14), 4: (146, 24), 5: (49, 14), 6: (50, 19)}.get(number, (az, 23))
    if chapter == 2:
        az, el = {1: (43, -24), 2: (30, 45), 3: (35, 45), 4: (68, 22),
                  5: (37, 13), 6: (32, -15), 7: (40, -18)}[number]
    if chapter in (3, 4, 5):
        az, el = {1: (45, 14), 2: (32, 36), 3: (55, 26), 4: (40, 24),
                  5: (125, 15), 6: (33, 26), 7: (44, 16)}[number]
        if chapter == 4:
            az = 142 if number == 4 else 26
    angle = az+(32*t if not chapter else (t-.5)*(17 if chapter in (1, 6) else 48))
    radians, height = map(math.radians, (angle, el))
    eye = Vector((math.sin(radians)*math.cos(height), -math.cos(radians)*math.cos(height),
                  math.sin(height)))
    return eye, (-eye).to_track_quat('-Z', 'Y')


def transformation(node, chapter, t):
    eased = .5-.5*math.cos(math.pi*t)
    factor = (0, min(1, 1.25*eased), 1-eased*.86, .95*(1-eased), .47, 0,
              1-eased, 0)[chapter]
    if chapter in (5, 7) and node['motion']:
        return action(node['motion'], t)
    return Matrix.Translation(Vector(node['delta'])*factor)


def frame_fit(active, number, view, chapter):
    bounds = []
    for t in np.linspace(0, 1, 13):
        pts = []
        for n in active:
            m = np.asarray(transformation(n, chapter, t))
            pts.append(n['sample'] @ m[:3, :3].T+m[:3, 3])
        pts = np.vstack(pts)
        bounds.append((pts.min(axis=0), pts.max(axis=0)))
    target = (np.min([p[0] for p in bounds], axis=0)+np.max([p[1] for p in bounds], axis=0))/2
    side = 0
    for t in np.linspace(0, 1, 16):
        eye, q = view_angle(number, view, chapter, t)
        proj = np.asarray(q.to_matrix())[:, :2]
        for n in active:
            m = np.asarray(transformation(n, chapter, t))
            screen = (n['sample'] @ m[:3, :3].T+m[:3, 3]-target) @ proj
            side = max(side, np.abs(screen).max()*2)
    return Vector(target), float(side)*1.12


def animate(s, info, num):
    s.frame_end = 8*CLIP
    s.render.fps = 12
    s.render.resolution_x = s.render.resolution_y = 864
    s.render.resolution_percentage = 100
    cam = s.camera
    for chapter, title in enumerate(STEPS):
        start = chapter*CLIP+1
        s.timeline_markers.new('%02d · %s' % (chapter+1, title), frame=start)
        active = []
        for n in info['nodes']:
            ob = n['object']
            show = visible(num, n, chapter)
            ob.hide_render = ob.hide_viewport = not show
            for field in ('hide_render', 'hide_viewport'):
                ob.keyframe_insert(data_path=field, frame=start)
            if show:
                active.append(n)
        target, side = frame_fit(active, num, info['view'], chapter)
        for f in sorted(set(range(0, CLIP, 4)) | {CLIP-1}):
            t = f/(CLIP-1)
            eye, cam.rotation_quaternion = view_angle(num, info['view'], chapter, t)
            cam.location = target+eye*1400
            cam.data.ortho_scale = side
            cam.data.keyframe_insert(data_path='ortho_scale', frame=start+f)
            for field in ('location', 'rotation_quaternion'):
                cam.keyframe_insert(data_path=field, frame=start+f)
        for n in active:
            ob = n['object']
            moving = n['motion'] and chapter in (5, 7)
            stride = 1 if moving else (6 if chapter in (1, 2, 3, 6) else CLIP)
            for f in sorted(set(range(0, CLIP, stride)) | {CLIP-1}):
                m = transformation(n, chapter, f/(CLIP-1)) @ Matrix.Translation(n['home'])
                loc, q, scale = m.decompose()
                if ob.rotation_quaternion.dot(q) < 0:
                    q.negate()
                ob.location, ob.rotation_quaternion, ob.scale = loc, q, scale
                for field in ('location', 'rotation_quaternion', 'scale'):
                    ob.keyframe_insert(data_path=field, frame=start+f)
    s.frame_set(1)


def lights(s, info):
    s.world = bpy.data.worlds.new('Soft daylight')
    s.world.color = (.75, .76, .82)
    scale = info['view']['width']/300
    pivot = Vector(info['view']['center'])
    for loc, energy, size, color in [((-230, -270, 340), 1230000, 255, (1, .945, .90)),
                                    ((340, -80, 170), 480000, 215, (.82, .92, 1)),
                                    ((110, 250, 320), 1110000, 185, (1, 1, 1))]:
        bpy.ops.object.light_add(type='AREA', location=pivot+Vector(loc)*scale)
        ob = bpy.context.object
        ob.data.energy = energy*scale**2
        ob.data.shape = 'DISK'
        ob.data.size = size*scale
        ob.data.color = color
        ob.rotation_euler = (pivot-ob.location).to_track_quat('-Z', 'Y').to_euler()
        ob.hide_set(True)
    bpy.ops.object.camera_add()
    s.camera = bpy.context.object
    s.camera.rotation_mode = 'QUATERNION'
    s.camera.data.type = 'ORTHO'
    s.camera.data.clip_end = 8000
    s.camera.hide_set(True)


def workbench(s):
    s.render.engine = 'BLENDER_WORKBENCH'
    s.view_settings.view_transform = 'Standard'
    s.view_settings.exposure = .48
    s.display.render_aa = '8'
    s.display.matcap_ssao_samples = 12
    s.display.matcap_ssao_distance = 3
    shade = s.display.shading
    shade.light = 'STUDIO'
    shade.studio_light = 'studio.sl'
    shade.color_type = 'MATERIAL'
    shade.show_shadows = True
    shade.shadow_intensity = .22
    shade.show_cavity = True
    shade.cavity_type = 'BOTH'
    shade.curvature_ridge_factor = .4
    shade.curvature_valley_factor = .6
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.render.image_settings.compression = 12
    s.render.film_transparent = True


def stills(s, info, folder, proof=False):
    s.render.engine = 'CYCLES'
    s.view_settings.exposure = .22
    s.cycles.samples = 4 if proof else 22
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.view_settings.view_transform = 'Khronos PBR Neutral'
    s.render.image_settings.compression = 40
    s.render.resolution_x = s.render.resolution_y = 610 if proof else 1430
    s.render.film_transparent = False
    z = min(n['sample'][:, 2].min() for n in info['nodes'])
    bpy.ops.mesh.primitive_plane_add(size=12000, location=(0, 0, float(z)-.1))
    paper = bpy.context.object
    card = material('E3E6EA')
    shader = card.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Emission Color'].default_value = (.81, .85, .89, 1)
    shader.inputs['Emission Strength'].default_value = .48
    shader.inputs['Roughness'].default_value = .84
    paper.data.materials.append(card)
    shots = {'preview': 1, 'exploded': CLIP*2, 'drive': 3*CLIP+49,
             'layout': 4*CLIP+26, 'inside': 5*CLIP+12}
    for name, frame in shots.items():
        if proof and name != 'preview':
            continue
        s.frame_set(frame)
        paper.hide_render = name != 'preview'
        s.render.film_transparent = paper.hide_render
        s.render.filepath = str(folder/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    if not proof:
        s.frame_set(1)
        paper.hide_render = False
        s.render.film_transparent = False
        target, az, el, width = (
            ((-96, -87, 32), 32, 37, 141), ((0, 0, 33), -19, 41, 218),
            ((0, 0, 142), 48, 24, 158), ((0, 25, 0), 128, 27, 165),
            ((0, 0, 14), 151, 12, 115), ((9, 0, 51), 22, 11, 222),
            ((0, 0, 42), 13, 18, 138))[int(folder.name[:2])-1]
        eye, q = view_angle(0, dict(az=az, el=el), 0, 0)
        cam = s.camera.copy()
        cam.data = s.camera.data.copy()
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        s.collection.objects.link(cam)
        s.camera = cam
        cam.location = Vector(target)+1400*eye
        cam.rotation_quaternion = q
        cam.data.ortho_scale = width
        s.render.filepath = str(folder/'feature.png')
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(paper, do_unlink=True)


def produce(num, scratch, phase):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    folder, = ROOT.glob('%02d_*' % num)
    info = json.loads((folder/'assembly.json').read_text(encoding='utf-8'))
    s = bpy.context.scene
    s.unit_settings.system = 'METRIC'
    s.unit_settings.scale_length = .001
    s.unit_settings.length_unit = 'MILLIMETERS'
    objects(s, folder, scratch, info)
    lights(s, info)
    animate(s, info, num)
    workbench(s)
    if phase in ('frames', 'probe'):
        dest = scratch/(folder.name+'-frames')
        dest.mkdir(exist_ok=True)
        s.render.filepath = str(dest/'motion_')
        if phase == 'probe':
            for j in (1, 143, 205, 270, 334, 376, 447, 541):
                s.frame_set(j)
                s.render.filepath = str(dest/('probe_%04d.png' % j))
                bpy.ops.render.render(write_still=True)
        else:
            bpy.ops.render.render(animation=True)
        return
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = 'MATERIAL'
            space.clip_end = 10000
            space.region_3d.view_location = Vector(info['view']['center'])
            space.region_3d.view_distance = info['view']['width']*1.15
            space.region_3d.view_rotation = s.camera.rotation_quaternion
            space.region_3d.view_perspective = 'ORTHO'
    if phase == 'book':
        s.render.filepath = '//motion_'
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/(folder.name+'.blend')), compress=True)
    target = folder if phase == 'book' else scratch/(folder.name+'-test')
    target.mkdir(exist_ok=True)
    stills(s, info, target, phase == 'proof')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('scratch', type=Path)
    parser.add_argument('phase', choices=('proof', 'probe', 'book', 'frames'))
    parser.add_argument('numbers', type=int, nargs='*', default=list(range(1, 8)))
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    for number in args.numbers:
        produce(number, args.scratch.resolve(), args.phase)
