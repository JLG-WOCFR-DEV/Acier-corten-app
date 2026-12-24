"""Pose the people of the situation view and lay out their garden furniture, inside Blender.

    blender -b --factory-startup -P scripts/pose_site_figures.py -- SOURCE_FOLDER

SOURCE_FOLDER holds the files named in FIGURES and FURNITURE (desktop/public/materials/SOURCES.md says where they
come from). Writes one `<name>.npz` per figure beside them, read by scripts/build_site_assets.py: millimetres,
Y up, facing +Z, feet at the origin.
"""
from pathlib import Path
import sys

import bpy
import numpy as np

# Figure → avatar, animation and its frame, height of the top of the head (mm).
FIGURES = {
    "standing": ("Male_Adult_02/Male_Adult_02.fbx", "anim/m_idle_neutral_01.fbx", 60, 1750),
    "seated": ("Female_Adult_08/Female_Adult_08.fbx", "anim/f_sit_chair_idle_neutral_01.fbx", 200, 1300),
}
FURNITURE = "outdoor_table_chair_set_01/outdoor_table_chair_set_01.gltf"
# Where the trunk of the seated person rests on the chair, and the table beside it (mm).
SEAT_BACK_MM, TABLE_AT_MM = -190, (640, 260)


def corners(obj, evaluated=None):
    """Per-corner positions, normals and UVs, with triangles and their material names."""
    source = evaluated or obj
    mesh = source.to_mesh()
    mesh.calc_loop_triangles()
    matrix = np.array(source.matrix_world)
    count = len(mesh.loops)
    points = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
    index = np.empty(count, int)
    mesh.loops.foreach_get("vertex_index", index)
    normals = np.array([loop.normal for loop in mesh.loops]) @ np.linalg.inv(matrix[:3, :3])
    uv = np.empty(count * 2)
    mesh.uv_layers.active.data.foreach_get("uv", uv)
    triangles = np.array([triangle.loops[:] for triangle in mesh.loop_triangles])
    names = [material.name.split(".")[0] for material in mesh.materials]
    material = np.array([names[triangle.material_index] for triangle in mesh.loop_triangles])

    def upright(v):
        return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)

    return {
        "p": upright(points)[index] * 1000,
        "n": upright(normals / np.linalg.norm(normals, axis=1, keepdims=True)),
        "uv": uv.reshape(-1, 2),
        "tri": triangles,
        "mat": material,
    }


def pose(source, avatar, animation, frame):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(source / avatar))
    body = next(item for item in bpy.data.objects if item.type == "ARMATURE")
    skin = next(item for item in bpy.data.objects if item.type == "MESH")
    known = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(source / animation))
    guide = next(item for item in set(bpy.data.objects) - known if item.type == "ARMATURE")
    body.animation_data_clear()
    # Both skeletons share their bone names; their proportions differ, so only the turns are taken.
    for bone in body.pose.bones:
        if bone.name not in guide.pose.bones:
            continue
        kinds = ["COPY_ROTATION"] + (["COPY_LOCATION"] if bone.name == "Bip01 Pelvis" else [])
        for kind in kinds:
            constraint = bone.constraints.new(kind)
            constraint.target, constraint.subtarget = guide, bone.name
    bpy.context.scene.frame_set(frame)
    return corners(skin, skin.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def furniture(source):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source / FURNITURE))
    parts = {item.name.rsplit("set_01_", 1)[1]: corners(item) for item in bpy.data.objects if item.type == "MESH"}
    chair, table = parts["chair_01"], parts["table"]
    # The chair is set at the table: its back is its highest part, away from the table.
    top = chair["p"][chair["p"][:, 1] > 700].mean(0)
    middle = (chair["p"].min(0) + chair["p"].max(0)) / 2
    away = np.array([top[0] - middle[0], top[2] - middle[2]])
    angle = np.arctan2(away[0], -away[1])
    turn = np.array([[np.cos(angle), 0, np.sin(angle)], [0, 1, 0], [-np.sin(angle), 0, np.cos(angle)]])
    chair["p"] = (chair["p"] - [middle[0], 0, middle[2]]) @ turn.T
    chair["n"] = chair["n"] @ turn.T
    if chair["p"][chair["p"][:, 1] > 700].mean(0)[2] > 0:
        raise SystemExit("chair is back to front")
    # Seen from its high back inwards, the backrest leans on the person's trunk.
    rest = chair["p"][np.abs(chair["p"][:, 1] - 620) < 80][:, 2].max()
    chair["p"][:, 2] += SEAT_BACK_MM - rest
    table["p"] = table["p"] + [TABLE_AT_MM[0], 0, TABLE_AT_MM[1]]
    return chair, table


def joined(parts):
    offsets = np.cumsum([0] + [len(part["p"]) for part in parts])
    return {
        **{key: np.concatenate([part[key] for part in parts]) for key in ("p", "n", "uv", "mat")},
        "tri": np.concatenate([part["tri"] + offset for part, offset in zip(parts, offsets)]),
    }


def main(source):
    for name, (avatar, animation, frame, height) in FIGURES.items():
        figure = pose(source, avatar, animation, frame)
        points = figure["p"]
        points[:, 1] -= points[:, 1].min()
        points *= height / points[:, 1].max()
        trunk = points[(points[:, 1] > height * 0.62) & (points[:, 1] < height * 0.8)]
        points[:, 0] -= trunk[:, 0].mean()
        if name == "seated":
            back = trunk[np.abs(trunk[:, 0]) < 80][:, 2].min()
            print("BACK", back.round(), "HIPS", points[(points[:, 2] < 0) & (points[:, 1] > 300)][:, 1].min().round())
            points[:, 2] += SEAT_BACK_MM - back
            figure = joined([figure, *furniture(source)])
        np.savez(source / f"{name}.npz", **figure)
        print("FIGURE", name, len(figure["tri"]), figure["p"].min(0).round(), figure["p"].max(0).round())


main(Path(sys.argv[-1]).resolve())
