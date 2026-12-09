"""Shared solids for D-tier spray shells.

Furniture boards stay in ``assemble`` and ``c/*/parts``. Shells are closed
meshes cut with the exact boolean solver. Cutters are removed afterwards so a
saved blend only contains the workpiece. Z is up. Vertices are stored in the
mesh, not in the object transform, because the probe reads local coordinates.
"""

import bmesh
import bpy
import mathutils
import numpy as np
import procfunc as pf
from collections.abc import Callable

from infinigen2.util import spray
from infinigen2.workpieces.parametric_capture import active_capture
from infinigen2.workpieces.assemble import hard_material, join_tagged
from infinigen2.workpieces.common import Category, register as _register

__all__ = [
    "Category",
    "aim_z",
    "box",
    "cut",
    "cylinder",
    "exclude_inward_shell_faces",
    "finish",
    "flange_ring",
    "frustum",
    "fuse",
    "hard_material",
    "pose",
    "register",
    "rest_on_ground",
    "sphere",
    "tag",
]


def register(category: Category) -> Category:
    """Register a D-tier shell with its agreed instance-scale variation."""
    if category.scale_range is None:
        category = category._replace(scale_range=(0.5, 1.5))
    return _register(category)


def _realize(geometry) -> pf.MeshObject:
    return pf.nodes.to_mesh_object(geometry)


def box(
    size: tuple[float, float, float],
    center: tuple[float, float, float],
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> pf.MeshObject:
    """Axis-aligned box until ``rotation``, then moved so ``center`` is its center."""
    cube = pf.nodes.geo.mesh_cube(size=size)
    placed = pf.nodes.geo.transform(cube.mesh, translation=center, rotation=rotation)
    obj = _realize(placed)
    capture = active_capture()
    if capture is not None:
        capture.solid_source(obj, "box", size=list(map(float, size)),
                             center=list(map(float, center)), rotation=list(map(float, rotation)))
    return obj


def cylinder(
    radius: float,
    depth: float,
    center: tuple[float, float, float],
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    vertices: int = 48,
) -> pf.MeshObject:
    """Cylinder along local Z, then rotated and moved. ``depth`` is the full length."""
    solid = pf.nodes.geo.mesh_cylinder(
        vertices=vertices, radius=radius, depth=depth, fill_type="NGON"
    )
    placed = pf.nodes.geo.transform(solid.mesh, translation=center, rotation=rotation)
    obj = _realize(placed)
    capture = active_capture()
    if capture is not None:
        capture.solid_source(obj, "cylinder", radius=float(radius), depth=float(depth),
                             center=list(map(float, center)), rotation=list(map(float, rotation)),
                             vertices=int(vertices))
    return obj


def sphere(
    radii: tuple[float, float, float],
    center: tuple[float, float, float],
    segments: int = 36,
    rings: int = 18,
) -> pf.MeshObject:
    """Ellipsoid with the given radii, centered at ``center``."""
    solid = pf.nodes.geo.mesh_uv_sphere(segments=segments, rings=rings, radius=1.0)
    scaled = pf.nodes.geo.transform(solid.mesh, scale=radii)
    placed = pf.nodes.geo.transform(scaled, translation=center)
    obj = _realize(placed)
    capture = active_capture()
    if capture is not None:
        capture.solid_source(obj, "sphere", radii=list(map(float, radii)),
                             center=list(map(float, center)), segments=int(segments), rings=int(rings))
    return obj


def frustum(
    radius_bottom: float,
    radius_top: float,
    depth: float,
    center: tuple[float, float, float],
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    vertices: int = 48,
    side_segments: int = 8,
) -> pf.MeshObject:
    """Tapered cylinder along local Z, then rotated and moved. ``depth`` is the full length."""
    solid = pf.nodes.geo.mesh_cone(
        vertices=vertices,
        side_segments=side_segments,
        radius_top=radius_top,
        radius_bottom=radius_bottom,
        depth=depth,
        fill_type="NGON",
    )
    # Mesh Cone sits on z = 0; shift to the center, then rotate like cylinder.
    centered = pf.nodes.geo.transform(solid.mesh, translation=(0.0, 0.0, -depth * 0.5))
    placed = pf.nodes.geo.transform(centered, translation=center, rotation=rotation)
    obj = _realize(placed)
    capture = active_capture()
    if capture is not None:
        capture.solid_source(obj, "frustum", radius_bottom=float(radius_bottom),
                             radius_top=float(radius_top), depth=float(depth),
                             center=list(map(float, center)), rotation=list(map(float, rotation)),
                             vertices=int(vertices), side_segments=int(side_segments))
    return obj


def aim_z(direction: tuple[float, float, float]) -> tuple[float, float, float]:
    """Euler XYZ that sends the local Z axis of a cylinder onto ``direction``."""
    target = mathutils.Vector(direction)
    if target.length < 1e-9:
        return (0.0, 0.0, 0.0)
    euler = mathutils.Vector((0.0, 0.0, 1.0)).rotation_difference(target.normalized()).to_euler("XYZ")
    return (float(euler.x), float(euler.y), float(euler.z))


def flange_ring(
    outer_r: float,
    hole_r: float,
    thick: float,
    center: tuple[float, float, float],
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    vertices: int = 40,
) -> pf.MeshObject:
    """Annular disc whose hole is coaxial with the given rotation."""
    ring = cylinder(outer_r, thick, center=center, rotation=rotation, vertices=vertices)
    return cut(
        ring,
        cylinder(
            hole_r,
            thick + 0.04,
            center=center,
            rotation=rotation,
            vertices=max(24, vertices - 8),
        ),
        what="flange bore",
    )


def _require_solid(obj: pf.MeshObject, what: str) -> pf.MeshObject:
    data = obj.item().data
    if len(data.polygons) < 4:
        raise RuntimeError(f"{what} produced no solid faces")
    return obj


def discard(obj: pf.MeshObject) -> None:
    """Unlink a cutter so it is not saved with the workpiece."""
    item = obj.item()
    data = item.data
    bpy.data.objects.remove(item, do_unlink=True)
    if data is not None and data.users == 0:
        bpy.data.meshes.remove(data)


def _weld(host: pf.MeshObject) -> None:
    # Boolean seams leave coincident vertices. 0.1 mm does not close an 8 mm wall.
    pf.ops.modifier.weld(host, merge_threshold=1e-4, mode="CONNECTED")


def cut(
    host: pf.MeshObject,
    cutter: pf.MeshObject,
    *,
    what: str = "difference",
    internal_cavity: bool = False,
) -> pf.MeshObject:
    name = "spray_target_reason"
    if internal_cavity:
        # Blender's Boolean modifier copies face attributes from the cutter to
        # newly exposed faces. Keep earlier cavity marks on the host when a
        # second bore intersects the first one.
        if host.item().data.attributes.get(name) is None:
            pf.ops.attr.write_attribute(
                host,
                np.zeros(len(host.item().data.polygons), dtype=np.int32),
                name,
                domain="FACE",
            )
        pf.ops.attr.write_attribute(
            cutter,
            np.full(
                len(cutter.item().data.polygons),
                spray.SPRAY_TARGET_REASON_IDS["internal_cavity"],
                dtype=np.int32,
            ),
            name,
            domain="FACE",
            overwrite=True,
        )
    elif host.item().data.attributes.get(name) is not None:
        # A later exterior opening (for example a side window) exposes a
        # paintable cut edge. Give its operand an explicit zero reason so the
        # Boolean cannot interpolate an earlier bore's cavity mark onto it.
        pf.ops.attr.write_attribute(
            cutter,
            np.zeros(len(cutter.item().data.polygons), dtype=np.int32),
            name,
            domain="FACE",
            overwrite=True,
        )
    pf.ops.modifier.boolean_difference(host, cutter, fast=False, hole_tolerant=True)
    capture = active_capture()
    if capture is not None:
        capture.solid_boolean(host, cutter, "difference")
        capture.solid_forget(cutter)
    discard(cutter)
    _weld(host)
    return _require_solid(host, what)


def fuse(host: pf.MeshObject, piece: pf.MeshObject, *, what: str = "union") -> pf.MeshObject:
    pf.ops.modifier.boolean_union(host, piece, fast=False, hole_tolerant=True)
    capture = active_capture()
    if capture is not None:
        capture.solid_boolean(host, piece, "union")
        capture.solid_forget(piece)
    discard(piece)
    _weld(host)
    return _require_solid(host, what)


def _sealed_void_faces(bm: bmesh.types.BMesh) -> set[bmesh.types.BMFace]:
    """Find closed inward-wound components in the Boolean result."""
    volumes = {face: 0.0 for face in bm.faces}
    for a, b, c in bm.calc_loop_triangles():
        pa, pb, pc = (loop.vert.co for loop in (a, b, c))
        volumes[a.face] += pa.dot(pb.cross(pc))
    remaining = set(volumes)
    enclosed = set()
    while remaining:
        pending = [remaining.pop()]
        component = []
        closed = True
        while pending:
            face = pending.pop()
            component.append(face)
            for edge in face.edges:
                closed &= edge.is_manifold and edge.is_contiguous
                for neighbor in edge.link_faces:
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        pending.append(neighbor)
        # Exterior surfaces wind positively. A through-hole remains connected
        # to that exterior; a sealed Boolean void winds negatively on its own.
        if closed and sum(volumes[face] for face in component) < -1e-12:
            enclosed.update(component)
    return enclosed


def _outward_normals(obj: pf.MeshObject, *, exclude_sealed_voids: bool = False) -> None:
    data = obj.item().data
    bm = bmesh.new()
    try:
        bm.from_mesh(data)
        enclosed = set()
        if exclude_sealed_voids:
            # Adding a custom-data layer invalidates existing face references.
            reasons = bm.faces.layers.int.get("spray_target_reason")
            if reasons is None:
                reasons = bm.faces.layers.int.new("spray_target_reason")
            enclosed = _sealed_void_faces(bm)
            for face in enclosed:
                face[reasons] = spray.SPRAY_TARGET_REASON_IDS["internal_cavity"]
        bmesh.ops.recalc_face_normals(bm, faces=[face for face in bm.faces if face not in enclosed])
        bm.to_mesh(data)
        data.update()
    finally:
        bm.free()


def tag(
    obj: pf.MeshObject, material: pf.Material, part: str, *, exclude_sealed_voids: bool = False
) -> pf.MeshObject:
    _outward_normals(obj, exclude_sealed_voids=exclude_sealed_voids)
    pf.ops.object.set_material(
        obj, surface=material.surface, displacement=material.displacement
    )
    spray.write_spray_part(obj, part)
    return obj


def finish(parts: list[pf.MeshObject]) -> pf.MeshObject:
    capture = active_capture()
    refs = [capture.solid_ref(part) for part in parts] if capture is not None else []
    obj = join_tagged(parts)
    if capture is not None:
        capture.solid_join(obj, refs)
    spray.write_spray_visibility(obj)
    return obj


def exclude_inward_shell_faces(
    obj: pf.MeshObject,
    center_x_at_z: Callable[[float], float],
    *,
    z_min: float,
    z_max: float,
) -> None:
    """Exclude the inward side of a solidified open loft and its port walls.

    The loft is generated around an explicit centerline. Its outside and the
    annular flange faces point away from the centerline or axially; only the
    inner side has a strong inward radial normal. Run after ``finish`` so the
    final face fields exist, and before ``rest_on_ground`` changes the pose.
    """
    mesh = obj.item().data
    centers = np.asarray([face.center[:] for face in mesh.polygons], dtype=float)
    normals = np.asarray([face.normal[:] for face in mesh.polygons], dtype=float)
    radial = centers[:, :2].copy()
    radial[:, 0] -= np.asarray([center_x_at_z(z) for z in centers[:, 2]])
    lengths = np.linalg.norm(radial, axis=1)
    inward = np.einsum("ij,ij->i", normals[:, :2], radial) < -0.5 * lengths
    cavity = (lengths > 1e-6) & (centers[:, 2] >= z_min) & (centers[:, 2] <= z_max) & inward
    spray.exclude_spray_target_faces(obj, cavity)


def pose(
    obj: pf.MeshObject,
    *,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> pf.MeshObject:
    """Bake a rigid move into vertex coordinates and leave the object at the origin."""
    matrix = mathutils.Euler(rotation, "XYZ").to_matrix().to_4x4()
    matrix.translation = mathutils.Vector(location)
    data = obj.item().data
    data.transform(matrix)
    data.update()
    capture = active_capture()
    if capture is not None:
        capture.solid_transform(obj, matrix)
    return obj


def rest_on_ground(obj: pf.MeshObject) -> pf.MeshObject:
    """Shift the mesh so its lowest vertex sits on z = 0."""
    low = min(vertex.co.z for vertex in obj.item().data.vertices)
    if abs(low) < 1e-6:
        return obj
    return pose(obj, location=(0.0, 0.0, -low))
