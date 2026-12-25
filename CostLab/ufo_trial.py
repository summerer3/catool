"""Prepare two print-shop trial meshes without touching the original UFO kit."""
import numpy as np
import trimesh

from costs import HERE, model


def export(file, piece, growth):
    source = trimesh.load_mesh(model(10)/file)
    folder = HERE/'UFO试制'
    folder.mkdir(exist_ok=True)
    piece.export(folder/file)
    saved = trimesh.load_mesh(folder/file)
    if not (saved.is_volume and saved.body_count == 1 and saved.area_faces.min() > 0
            and np.allclose(saved.bounds, source.bounds, atol=.0001, rtol=0)
            and abs(saved.volume-source.volume-growth) < .005):
        raise ValueError(f'{file}：不满足单实体、包络与体积变化限制')


def prepare():
    base = trimesh.load_mesh(model(10)/'base.stl')
    # Remove both sides of a coincident sliver, not just one side of it.
    _, indices, counts = np.unique(np.sort(base.faces, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = (base.area_faces > 0) & (counts[indices] == 1)
    if (~keep).sum() != 4:
        raise ValueError('底盘三角面已变化，需重新审查')
    base.update_faces(keep)
    base.remove_unreferenced_vertices()
    export('base.stl', base, 0)

    turret = trimesh.load_mesh(model(10)/'turret.stl')
    main, tab = sorted(turret.split(), key=lambda body: -body.volume)
    if not np.isclose(main.bounds[1, 0], 80) or not np.isclose(tab.bounds[0, 0], 84):
        raise ValueError('限位舌片位置已变化，需重新测量连接区')
    web = trimesh.creation.box([10, 6, 3], trimesh.transformations.translation_matrix([84, 0, 1.5]))
    export('turret.stl', trimesh.boolean.union([turret, web], engine='manifold'), 81)


if __name__ == '__main__':
    prepare()
