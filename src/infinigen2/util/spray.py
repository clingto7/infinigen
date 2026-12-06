"""Shared Spraybot face-tag vocabulary and helpers.

``spray_part`` codes come from one table so nested generators (a desk built
from a cabinet built from drawers) can tag their own parts without the
caller remapping them.
"""

import bmesh
import math

import numpy as np
import procfunc as pf
import trimesh
from scipy import ndimage
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SPRAY_PART_IDS: dict[str, int] = {
    "seat": 0,
    "back": 1,
    "slat": 2,
    "arm": 3,
    "leg_base": 4,
    "top": 5,
    "carcass": 6,
    "shelf": 7,
    "back_panel": 8,
    "door_frame": 9,
    "door_panel": 10,
    "drawer_front": 11,
    "headboard": 12,
    "frame": 13,
    "handle": 14,
    "outer_frame": 15,
    "mullion": 16,
    "sash": 17,
    "louver": 18,
    "casing": 19,
    "glass": 20,
    "drawer_box": 21,
    # D-tier shells. These are spray bodies, not furniture members.
    "shell": 22,
    "rib": 23,
    "flange": 24,
    "boss": 25,
    "grille": 26,
    "lip": 27,
    "ornament": 28,
}
SPRAY_PART_NAMES = {code: name for name, code in SPRAY_PART_IDS.items()}

# Glass and closed-drawer interiors are outside this coating task. Handles
# remain targets regardless of which workpiece generator created them.
NON_TARGET_PARTS = frozenset({"glass", "drawer_box"})

# Stable FACE/INT values exported alongside ``spray_target``. Zero means the
# face is a target; each nonzero value explains one exclusion policy.
SPRAY_TARGET_REASON_IDS: dict[str, int] = {
    "target": 0,
    "non_spray_material": 1,
    "component_policy": 2,
    "internal_cavity": 3,
}
SPRAY_TARGET_REASON_NAMES = {
    code: name for name, code in SPRAY_TARGET_REASON_IDS.items()
}

# Codes written by storage_composite_rand / storage_with_legs_rand when spray_tags
# is set. Existing Spraybot categories keep these integers; new workpieces remap.
REMOTE_STORAGE_PARTS = {
    0: "carcass",
    1: "back_panel",
    2: "shelf",
    3: "shelf",
    4: "door_frame",
    5: "door_panel",
    6: "handle",
    7: "drawer_front",
    8: "leg_base",
    9: "drawer_box",
}


def part_id(name: str) -> int:
    return SPRAY_PART_IDS[name]


def has_spray_part(obj: pf.MeshObject) -> bool:
    return "spray_part" in obj.item().data.attributes


def write_spray_part(obj: pf.MeshObject, name: str) -> None:
    count = len(obj.item().data.polygons)
    pf.ops.attr.write_attribute(
        obj,
        np.full(count, part_id(name), dtype=np.int32),
        "spray_part",
        domain="FACE",
        overwrite=True,
    )


def remap_spray_part(obj: pf.MeshObject, mapping: dict[int, str]) -> None:
    """Rewrite generator-local part codes into the shared vocabulary."""
    local = pf.ops.attr.read_attribute(obj, "spray_part", domain="FACE")
    unknown = set(np.unique(local).tolist()) - set(mapping)
    if unknown:
        raise ValueError(f"Unmapped local spray_part codes: {sorted(unknown)}")
    shared = np.empty_like(local, dtype=np.int32)
    for code, name in mapping.items():
        shared[local == code] = part_id(name)
    pf.ops.attr.write_attribute(obj, shared, "spray_part", domain="FACE", overwrite=True)


def write_spray_target(obj: pf.MeshObject) -> None:
    parts = pf.ops.attr.read_attribute(obj, "spray_part", domain="FACE")
    excluded = [part_id(name) for name in NON_TARGET_PARTS]
    target = ~np.isin(parts, excluded)
    # Closed assemblies mark individual interior faces before joining parts.
    # Keep that explicit task policy when assigning the final semantic mask.
    prior_reason = obj.item().data.attributes.get("spray_target_reason")
    internal = np.zeros(len(parts), dtype=bool)
    if prior_reason is not None and prior_reason.domain == "FACE" and len(prior_reason.data) == len(parts):
        internal = np.asarray(
            pf.ops.attr.read_attribute(obj, "spray_target_reason", domain="FACE"),
            dtype=np.int32,
        ) == SPRAY_TARGET_REASON_IDS["internal_cavity"]
    target[internal] = False
    pf.ops.attr.write_attribute(
        obj, target, "spray_target", domain="FACE", overwrite=True
    )
    reasons = np.full(len(parts), SPRAY_TARGET_REASON_IDS["target"], dtype=np.int32)
    reasons[np.isin(parts, [part_id("glass")])] = SPRAY_TARGET_REASON_IDS[
        "non_spray_material"
    ]
    reasons[np.isin(parts, [part_id("drawer_box")])] = (
        SPRAY_TARGET_REASON_IDS["component_policy"]
    )
    reasons[internal] = SPRAY_TARGET_REASON_IDS["internal_cavity"]
    pf.ops.attr.write_attribute(
        obj, reasons, "spray_target_reason", domain="FACE", overwrite=True
    )


def ensure_spray_target_reason(obj: pf.MeshObject) -> None:
    """Fill reason codes for targets and pre-existing per-face exclusions."""
    mesh = obj.item().data
    target = np.asarray(
        pf.ops.attr.read_attribute(obj, "spray_target", domain="FACE"), dtype=bool
    )
    if target.shape != (len(mesh.polygons),):
        raise ValueError("spray_target must have one value per mesh face")
    existing = mesh.attributes.get("spray_target_reason")
    if (
        existing is not None
        and existing.domain == "FACE"
        and existing.data_type == "INT"
        and len(existing.data) == len(target)
    ):
        reasons = np.asarray(
            pf.ops.attr.read_attribute(obj, "spray_target_reason", domain="FACE"),
            dtype=np.int32,
        )
        reasons[~np.isin(reasons, list(SPRAY_TARGET_REASON_NAMES))] = -1
    else:
        reasons = np.full(len(target), -1, dtype=np.int32)
    reasons[target] = SPRAY_TARGET_REASON_IDS["target"]
    invalid_exclusion = (~target) & (reasons <= 0)
    parts_attr = mesh.attributes.get("spray_part")
    if parts_attr is not None and len(parts_attr.data) == len(target):
        parts = np.asarray(
            pf.ops.attr.read_attribute(obj, "spray_part", domain="FACE"),
            dtype=np.int32,
        )
        reasons[invalid_exclusion] = SPRAY_TARGET_REASON_IDS["component_policy"]
        reasons[invalid_exclusion & (parts == part_id("glass"))] = SPRAY_TARGET_REASON_IDS[
            "non_spray_material"
        ]
    else:
        reasons[invalid_exclusion] = SPRAY_TARGET_REASON_IDS["component_policy"]
    pf.ops.attr.write_attribute(
        obj, reasons, "spray_target_reason", domain="FACE", overwrite=True
    )


def exclude_spray_target_faces(
    obj: pf.MeshObject,
    excluded: np.ndarray,
    reason: str = "internal_cavity",
) -> None:
    """Clear coating intent for an explicit per-face model policy mask."""
    mesh = obj.item().data
    excluded = np.asarray(excluded, dtype=bool)
    if excluded.shape != (len(mesh.polygons),):
        raise ValueError("spray target exclusion mask must match mesh face count")
    target = np.asarray(
        pf.ops.attr.read_attribute(obj, "spray_target", domain="FACE"), dtype=bool
    )
    if target.shape != excluded.shape:
        raise ValueError("spray_target must have one value per mesh face")
    target[excluded] = False
    reason_code = SPRAY_TARGET_REASON_IDS[reason]
    reasons = np.asarray(
        pf.ops.attr.read_attribute(obj, "spray_target_reason", domain="FACE"),
        dtype=np.int32,
    )
    if reasons.shape != excluded.shape:
        reasons = np.where(target, SPRAY_TARGET_REASON_IDS["target"], reason_code)
    reasons[excluded] = reason_code
    reasons[target] = SPRAY_TARGET_REASON_IDS["target"]
    pf.ops.attr.write_attribute(
        obj, target, "spray_target", domain="FACE", overwrite=True
    )
    pf.ops.attr.write_attribute(
        obj, reasons, "spray_target_reason", domain="FACE", overwrite=True
    )


def exclude_closed_door_rears(
    obj: pf.MeshObject, dimensions: tuple[float, float, float] | None = None
) -> None:
    """Exclude closed door rears and, if backed, the sealed cabinet interior.

    ``dimensions`` are the carcass depth, width and height in its local frame.
    An open-backed cabinet keeps its internal boards as targets.
    """
    mesh = obj.item().data
    parts = np.asarray(
        pf.ops.attr.read_attribute(obj, "spray_part", domain="FACE"), dtype=np.int32
    )
    inward = np.asarray([face.normal.x < -0.25 for face in mesh.polygons], dtype=bool)
    door = np.isin(parts, [part_id("door_frame"), part_id("door_panel")])
    cavity = np.zeros(len(parts), dtype=bool)
    if dimensions is not None and np.any(parts == part_id("back_panel")):
        depth, width, height = dimensions
        world = obj.item().matrix_world
        centers = np.asarray([(world @ face.center)[:] for face in mesh.polygons], dtype=float)
        normals = np.asarray([face.normal[:] for face in mesh.polygons], dtype=float)
        back_inner = (parts == part_id("back_panel")) & (normals[:, 0] > 0.75)
        rear_cutoff = float(np.min(centers[back_inner, 0])) * 0.5 if np.any(back_inner) else 0.0
        epsilon = 2e-4
        cavity = (
            np.isin(parts, [part_id(name) for name in ("carcass", "back_panel", "shelf", "frame")])
            & (centers[:, 0] > epsilon) & (centers[:, 0] < depth - epsilon)
            & ((normals[:, 0] > -0.75) | (centers[:, 0] > rear_cutoff))
            & (centers[:, 1] > epsilon) & (centers[:, 1] < width - epsilon)
            & (centers[:, 2] > epsilon) & (centers[:, 2] < height - epsilon)
        )
    exclude_spray_target_faces(obj, (door & inward) | cavity)


def write_geometry_accessibility(
    obj: pf.MeshObject, resolution: int = 96
) -> None:
    """Write per-face exterior connectivity and voxel passage clearance.

    The closed mesh is voxelized at ``max_extent / resolution``. Exterior
    free voxels are flood-filled; a max-min propagation then computes the
    largest voxel-center clearance that can be carried along a path from the
    exterior. Values are geometric estimates at this grid resolution.
    """
    item = obj.item()
    mesh = item.data
    if not mesh.polygons:
        raise ValueError("cannot compute accessibility for an empty mesh")
    mesh.calc_loop_triangles()
    vertices = np.asarray([item.matrix_world @ vertex.co for vertex in mesh.vertices], dtype=np.float64)
    triangles = np.asarray([triangle.vertices[:] for triangle in mesh.loop_triangles], dtype=np.int64)
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    pitch = float(np.max(hi - lo)) / max(int(resolution), 8)
    if not np.isfinite(pitch) or pitch <= 0:
        raise ValueError("mesh has invalid bounds for accessibility voxelization")

    tri_mesh = trimesh.Trimesh(vertices=vertices, faces=triangles, process=False)
    surface = tri_mesh.voxelized(pitch=pitch, method="subdivide")
    origin = lo - 2.0 * pitch
    shape = np.ceil((hi - origin) / pitch).astype(int) + 3
    occupied = np.zeros(tuple(shape), dtype=bool)
    points = surface.points
    ijk = np.floor((points - origin) / pitch).astype(np.int64)
    valid = np.all((ijk >= 0) & (ijk < shape), axis=1)
    occupied[tuple(ijk[valid].T)] = True
    occupied = ndimage.binary_fill_holes(occupied)
    free = ~occupied

    boundary = np.zeros_like(free)
    for axis in range(3):
        first = [slice(None)] * 3
        last = [slice(None)] * 3
        first[axis], last[axis] = 0, -1
        boundary[tuple(first)] = True
        boundary[tuple(last)] = True
    exterior = ndimage.binary_propagation(boundary & free, mask=free)
    clearance = ndimage.distance_transform_edt(free) * pitch
    capacity = np.where(exterior, clearance, 0.0)
    footprint = ndimage.generate_binary_structure(3, 1)
    while True:
        expanded = ndimage.maximum_filter(capacity, footprint=footprint, mode="constant")
        updated = np.minimum(clearance, expanded)
        if np.array_equal(updated, capacity):
            break
        capacity = updated

    centers = np.empty((len(mesh.polygons), 3), dtype=np.float64)
    normals = np.empty_like(centers)
    for face in mesh.polygons:
        centers[face.index] = item.matrix_world @ face.center
        normals[face.index] = (
            item.matrix_world.to_3x3().inverted().transposed() @ face.normal
        )
    normal_lengths = np.linalg.norm(normals, axis=1)
    normals /= np.maximum(normal_lengths[:, None], 1e-12)
    # A polygon center can sit directly under an intersecting component while
    # its triangular regions remain exposed. Sample both the polygon center
    # and each final triangle, then keep the best exterior access for the face.
    triangle_vertices = vertices[triangles]
    triangle_centers = triangle_vertices.mean(axis=1)
    triangle_normals = np.cross(
        triangle_vertices[:, 1] - triangle_vertices[:, 0],
        triangle_vertices[:, 2] - triangle_vertices[:, 0],
    )
    triangle_normals /= np.maximum(np.linalg.norm(triangle_normals, axis=1)[:, None], 1e-12)
    sample_centers = np.concatenate((centers, triangle_centers))
    sample_normals = np.concatenate((normals, triangle_normals))
    sample_owners = np.concatenate((
        np.arange(len(mesh.polygons)),
        np.asarray([triangle.polygon_index for triangle in mesh.loop_triangles]),
    ))
    probes = sample_centers + sample_normals * (1.5 * pitch)
    indices = np.floor((probes - origin) / pitch).astype(np.int64)
    indices = np.clip(indices, 0, np.asarray(shape) - 1)
    accessible = np.zeros(len(mesh.polygons), dtype=bool)
    passable = np.zeros(len(mesh.polygons), dtype=np.float32)
    for face_index, index, normal in zip(sample_owners, indices, sample_normals):
        x, y, z = index
        if free[x, y, z] and capacity[x, y, z] > 0:
            accessible[face_index] |= exterior[x, y, z]
            passable[face_index] = max(passable[face_index], capacity[x, y, z])
            continue
        best = None
        best_distance = np.inf
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    candidate = index + (dx, dy, dz)
                    if np.any(candidate < 0) or np.any(candidate >= shape):
                        continue
                    if not free[tuple(candidate)] or capacity[tuple(candidate)] <= 0:
                        continue
                    direction = np.asarray((dx, dy, dz), dtype=float)
                    if np.dot(direction, normal) < -0.25:
                        continue
                    distance = dx * dx + dy * dy + dz * dz
                    if distance < best_distance:
                        best, best_distance = candidate, distance
        if best is not None:
            accessible[face_index] |= exterior[tuple(best)]
            passable[face_index] = max(passable[face_index], capacity[tuple(best)])

    pf.ops.attr.write_attribute(
        obj, accessible, "geometry_accessible", domain="FACE", overwrite=True
    )
    pf.ops.attr.write_attribute(
        obj, passable, "max_passable_radius_m", domain="FACE", overwrite=True
    )


def write_spray_visibility(obj: pf.MeshObject, samples: int = 16) -> None:
    """Write per-face ``spray_visibility`` in [0, 1].

    The value is the fraction of ``samples`` deterministic hemisphere
    directions around the outward normal from which a ray escapes the solid
    unobstructed. Rays run in mesh coordinates (D-tier meshes store world
    coordinates in vertices), so occlusion by other parts of the same
    workpiece is included. Outer faces score ~1, closed-cavity walls ~0, and
    outward-opening pockets score in between. ``spray_target`` stays
    all-inclusive; this attribute lets consumers discount unreachable faces
    without changing the target-face contract.
    """
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.item().data)
        bm.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(bm)
        golden = math.pi * (3.0 - math.sqrt(5.0))
        local_dirs = []
        for i in range(samples):
            z = (i + 0.5) / samples
            r = math.sqrt(max(0.0, 1.0 - z * z))
            phi = i * golden
            local_dirs.append(Vector((r * math.cos(phi), r * math.sin(phi), z)))
        eps = 2e-4
        values = np.empty(len(bm.faces), dtype=np.float32)
        up = Vector((0.0, 0.0, 1.0))
        for face in bm.faces:
            normal = face.normal
            if normal.length < 1e-9:
                values[face.index] = 0.0
                continue
            normal.normalize()
            spin = up.rotation_difference(normal)
            origin = face.calc_center_median() + normal * eps
            escaped = sum(
                1 for local in local_dirs if bvh.ray_cast(origin, spin @ local)[0] is None
            )
            values[face.index] = escaped / samples
        pf.ops.attr.write_attribute(
            obj, values, "spray_visibility", domain="FACE", overwrite=True
        )
    finally:
        bm.free()


def present_part_legend(obj: pf.MeshObject) -> dict[int, str]:
    parts = pf.ops.attr.read_attribute(obj, "spray_part", domain="FACE")
    return {int(code): SPRAY_PART_NAMES[int(code)] for code in np.unique(parts)}
