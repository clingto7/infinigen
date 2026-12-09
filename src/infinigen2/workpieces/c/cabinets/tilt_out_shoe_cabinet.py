"""C17 翻斗鞋柜。

结构判据：正面是向外翻出的斗，内部是斜置隔板。
斗数是构型。每个斗绕下沿向前翻，斗里有一块更斜的隔板。
"""

import math

import numpy as np
import procfunc as pf

from infinigen2.util import spray

from infinigen2.workpieces.c.cabinets.parts import (
    Category,
    board,
    hard_material,
    join_tagged,
    open_carcass,
    register,
)


def _spin(local, hinge, angle):
    x, y, z = local
    cosine = math.cos(angle)
    sine = math.sin(angle)
    return (
        hinge[0] + x * cosine + z * sine,
        hinge[1] + y,
        hinge[2] - x * sine + z * cosine,
    )


def _exclude_inner_faces(board_obj, inward: tuple[int, int] | None) -> None:
    # Board normals are local to each panel, so tipping the bin does not
    # change which face bounds its cavity. None denotes an internal divider.
    faces = board_obj.item().data.polygons
    if inward is None:
        excluded = np.ones(len(faces), dtype=bool)
    else:
        axis, sign = inward
        excluded = np.asarray([face.normal[axis] * sign > 0.5 for face in faces], dtype=bool)
    spray.write_spray_target(board_obj)
    spray.exclude_spray_target_faces(board_obj, excluded)


def _bin(material, hinge, depth, width, height, angle) -> list[pf.MeshObject]:
    parts = []
    specs = [
        ((0.014, width, height), (0.0, 0.0, height * 0.5), angle, "drawer_front", (0, -1)),
        ((depth, width, 0.012), (-depth * 0.5, 0.0, 0.008), angle, "drawer_front", (2, 1)),
        ((depth, 0.012, height), (-depth * 0.5, width * 0.5, height * 0.5), angle, "drawer_front", (1, -1)),
        ((depth, 0.012, height), (-depth * 0.5, -width * 0.5, height * 0.5), angle, "drawer_front", (1, 1)),
        ((depth * 0.82, width - 0.03, 0.010), (-depth * 0.42, 0.0, height * 0.42), angle + 0.35, "shelf", None),
    ]
    for size, local, tilt, part, inward in specs:
        panel = board(size, _spin(local, hinge, angle), material, part, rotation=(0.0, tilt, 0.0))
        _exclude_inner_faces(panel, inward)
        parts.append(panel)
    return parts


def build(rng: pf.RNG) -> pf.MeshObject:
    rng_size, rng_mat = rng.spawn(2)
    depth = pf.random.uniform(rng_size, 0.28, 0.36)
    width = pf.random.uniform(rng_size, 0.60, 0.90)
    height = pf.random.uniform(rng_size, 0.90, 1.15)
    count = int(pf.control.choice(rng_size, [(2, 1.0), (3, 1.0)]))
    angle = pf.random.uniform(rng_size, 0.40, 0.58)
    material = hard_material(rng_mat)
    bottom, back, left, right, top = open_carcass(material, depth, width, height)
    _exclude_inner_faces(bottom, (2, 1))
    _exclude_inner_faces(back, (0, 1))
    _exclude_inner_faces(left, (1, 1))
    _exclude_inner_faces(right, (1, -1))
    _exclude_inner_faces(top, (2, -1))
    parts = [bottom, back, left, right, top]
    slot = height / count
    bin_w = width - 0.08
    for index in range(count):
        hinge = (depth - 0.01, width * 0.5, index * slot + 0.02)
        parts.extend(_bin(material, hinge, depth * 0.72, bin_w, slot - 0.04, angle))
    return join_tagged(parts)


register(Category(
    category_id="tilt_out_shoe_cabinet",
    code="C17",
    family="柜架",
    criterion="正面是向外翻出的斗，内部是斜置隔板",
    build=build,
    allowed_parts=frozenset({"carcass", "back_panel", "drawer_front", "shelf"}),
))
