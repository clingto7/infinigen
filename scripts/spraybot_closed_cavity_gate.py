"""Conservative checks for the fixed closed-cabinet spray task.

Reads the exported OBJ, per-face attributes and structure legend. The check is
limited to +X-facing cabinets, with a separate check for tilted bin fronts. It does
not infer nozzle reach or decide whether a gap makes a cavity open.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


TILT_OUT_SHOE_CABINET = "workpiece:tilt_out_shoe_cabinet"

GROUND_CONTACT_PARTS = {
    "spraybot:open_cell_shelf": {"outer_frame"},
    "spraybot:side_storage_desk": {"side_storage"},
    "spraybot:thin_drawer_desk": {"desk_base"},
    "spraybot:storage_coffee_table": {"base"},
    "spraybot:storage_cabinet_single_door": {"outer_frame", "door_frame"},
}


OPEN_CELL_PARTS = {
    "spraybot:open_cell_shelf": {"outer_frame", "back_panel", "horizontal_divider", "vertical_divider"},
    "spraybot:side_storage_desk": {"side_storage"},
    "spraybot:storage_coffee_table": {"outer_frame", "back_panel", "horizontal_divider", "vertical_divider"},
    "spraybot:thin_drawer_desk": {"thin_storage"},
}


REQUIRED_BACK_GENERATORS = {
    "workpiece:tv_stand",
    "workpiece:bookcase_with_doors",
    "workpiece:corner_cabinet",
    "workpiece:kitchen_island",
    "workpiece:sideboard",
    "spraybot:storage_drawer_cabinet",
    "workpiece:sliding_door_cabinet",
    "workpiece:wall_cabinet",
    "workpiece:wardrobe",
    "workpiece:storage_bench",
    "workpiece:dressing_table",
    "workpiece:nightstand",
    "workpiece:louvered_cabinet",
}

BACK_EXTENTS = {
    # Axis, lowest and highest required back-face positions normalized by the
    # whole workpiece. A single continuous panel covering both sections is
    # acceptable. Face centres need not sample a particular interior height.
    "workpiece:tv_stand": (1, 0.15, 0.85),
    "workpiece:bookcase_with_doors": (2, 0.10, 0.90),
    "workpiece:kitchen_island": (1, 0.35, 0.85),
    "workpiece:sideboard": (1, 0.15, 0.85),
    "spraybot:storage_drawer_cabinet": (2, 0.10, 0.90),
    "workpiece:dressing_table": (1, 0.15, 0.85),
    # The upper drawer's top rail leaves its back face centers below the
    # overall top. Seed 17 reaches 0.8998; old lower-only backs reach <0.57.
    "workpiece:nightstand": (2, None, 0.85),
}


def _open_cell_errors(generator, body, named, points, centers, normals, target, reason, ground):
    # Check broad planes in the exported geometry rather than infer bevels or
    # exactly reconstruct the constructor's frame thickness from triangles.
    errors = []
    detailed_parts = generator in {"spraybot:open_cell_shelf", "spraybot:storage_coffee_table"}
    horizontal_boards = named("outer_frame", "horizontal_divider") if detailed_parts else body
    vertical_boards = named("outer_frame", "vertical_divider") if detailed_parts else body
    bodies = [body]
    if generator == "spraybot:side_storage_desk":
        split = (points[body, :, 1].min() + points[body, :, 1].max()) / 2
        bodies = [body & (centers[:, 1] < split), body & (centers[:, 1] > split)]
    for cell_body in bodies:
        if not np.any(cell_body):
            errors.append("open storage body is missing")
            continue
        lower = points[cell_body].min(axis=(0, 1))
        upper = points[cell_body].max(axis=(0, 1))
        lo = lower + 0.5
        hi = upper - 0.5
        depth = (centers[:, 0] > lo[0]) & (centers[:, 0] < hi[0])
        floor = (normals[:, 2] > 0.98) & (centers[:, 2] > lo[2]) & (
            centers[:, 2] < lower[2] + 0.33 * (upper[2] - lower[2])
        )
        ceiling = (normals[:, 2] < -0.98) & (centers[:, 2] < hi[2]) & (
            centers[:, 2] > upper[2] - 0.33 * (upper[2] - lower[2])
        )
        # A board end touching a perimeter wall faces into that board,
        # opposite to the visible inside face of the perimeter wall.
        y_band = 0.20 * (upper[1] - lower[1])
        sides = (
            ((normals[:, 1] > 0.98) & (centers[:, 1] < upper[1] - y_band))
            | ((normals[:, 1] < -0.98) & (centers[:, 1] > lower[1] + y_band))
        ) & (centers[:, 1] > lo[1]) & (centers[:, 1] < hi[1])
        rear = (normals[:, 0] > 0.98) & (centers[:, 0] < lower[0] + 0.15 * (upper[0] - lower[0]))
        for label, sample in (
            ("floor", floor & horizontal_boards), ("ceiling", ceiling & horizontal_boards),
            ("side walls", sides & vertical_boards), ("inner back", rear),
        ):
            inner = cell_body & depth & sample
            if (label != "inner back" and not np.any(inner)) or np.any(target[inner] | (reason[inner] != 3)):
                errors.append(f"open cell {label} must be excluded as internal_cavity")
        exterior = cell_body & np.any(
            ((centers <= lower + 0.01) & (normals < -0.98))
            | ((centers >= upper - 0.01) & (normals > 0.98)), axis=1
        )
        if np.any(exterior & ~ground & ~target):
            errors.append("open storage exterior or opening rim lost a target")
    return errors


def check_episode(episode: Path) -> dict:
    metadata = json.loads((episode / "metadata.json").read_text())
    structure = json.loads((episode / "structure.json").read_text())
    legend = {int(key): value for key, value in structure["part_legend"].items()}
    with np.load(episode / "face_attributes.npz") as fields:
        target = fields["spray_target"].astype(bool)
        reason = fields["spray_target_reason"].astype(int)
        parts = fields["spray_part"].astype(int)
    vertices, triangles = [], []
    with (episode / metadata["model_file"]).open() as stream:
        for line in stream:
            if line.startswith("v "):
                vertices.append([float(value) for value in line.split()[1:4]])
            elif line.startswith("f "):
                triangles.append([int(value.split("/")[0]) - 1 for value in line.split()[1:4]])
    vertices = np.asarray(vertices, dtype=float)
    triangles = np.asarray(triangles, dtype=int)
    if len(triangles) != len(target):
        raise ValueError("OBJ and per-face field lengths differ")
    points = vertices[triangles]
    centers = points.mean(axis=1)
    normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)

    def named(*names: str) -> np.ndarray:
        return np.isin(parts, [key for key, value in legend.items() if value in names])

    generator = metadata["generator"]
    errors = []
    ground_faces = np.zeros(len(target), dtype=bool)
    if generator in GROUND_CONTACT_PARTS:
        # Check the delivered triangle vertices in millimetres, with 1 um
        # rounding slack relative to the construction-side floor tolerance.
        ground_faces = (
            named(*GROUND_CONTACT_PARTS[generator])
            & (normals[:, 2] < -0.95)
            & (points[:, :, 2].max(axis=1) <= vertices[:, 2].min() + 0.201)
        )
        # Export tessellation can cut a small triangle near the lowest point
        # of an oblique sole whose original face is not in full contact. Only
        # flat underside triangles are required to carry the exclusion.
        flat_contact = ground_faces & (normals[:, 2] < -0.99999)
        if ((generator != "spraybot:storage_coffee_table" and not np.any(flat_contact))
                or np.any(target[flat_contact]) or np.any(reason[flat_contact] != 2)):
            errors.append("flat ground contact must be excluded as component_policy")
        if generator in OPEN_CELL_PARTS:
            storage_body = named(*OPEN_CELL_PARTS[generator])
            if np.any(~target & ~ground_faces & (~storage_body | (reason != 3))):
                errors.append("open storage lost an exterior target outside its cavity and ground contact")
            errors.extend(_open_cell_errors(
                generator, storage_body, named, points, centers, normals, target, reason, ground_faces
            ))
    if np.any((reason == 3) & target):
        errors.append("internal_cavity reason still targets a face")
    closed = np.any(named("door_frame", "door_panel", "drawer_front", "drawer"))
    if generator not in OPEN_CELL_PARTS and generator not in {"workpiece:storage_chest", "spraybot:storage_bed"} and not closed and np.any(reason == 3):
        errors.append("open-front cells were excluded as closed cavities")
    if np.any(named("drawer_box") & target):
        errors.append("closed drawer box still targets a face")
    door = named("door_frame", "door_panel")
    if metadata["generator"] == "workpiece:corner_cabinet":
        # The return bay faces +Y. Its exposed side also has -X normals, so
        # a global -X target assertion would reject legitimate outside faces.
        for axis, name in ((0, "+X"), (1, "+Y")):
            if not np.any(door & (normals[:, axis] < -0.75) & (reason == 3)):
                errors.append(f"closed {name} door has no excluded rear")
    elif np.any(door & (normals[:, 0] < -0.75) & target):
        errors.append("closed door rear still targets a face")
    back = named("back_panel")
    if generator == TILT_OUT_SHOE_CABINET:
        areas = 0.5 * np.linalg.norm(np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]), axis=1)
        # With this interface's size and tilt ranges, only the broad front
        # panels are this large with an X-facing normal. Thin board ends
        # can have the same normals and are intentionally outside this check.
        bin_front = named("drawer_front") & (areas > 10_000)
        interior = {
            "bin front rear": bin_front & (normals[:, 0] < -0.75),
            "cabinet inner back": back & (normals[:, 0] > 0.75),
            "bin divider": named("shelf"),
        }
        exterior = {
            "bin front exterior": bin_front & (normals[:, 0] > 0.75),
            "cabinet outer back": back & (normals[:, 0] < -0.75),
        }
        for label, mask in interior.items():
            if not np.any(mask) or np.any(target[mask]) or np.any(reason[mask] != 3):
                errors.append(f"{label} must be marked as internal_cavity")
        for label, mask in exterior.items():
            if not np.any(mask) or not np.all(target[mask]):
                errors.append(f"{label} must remain a spray target")
    elif np.any(named("drawer_front", "drawer") & (normals[:, 0] < -0.75) & target):
        errors.append("closed drawer front rear still targets a face")
    if metadata["generator"] == "workpiece:louvered_cabinet":
        areas = 0.5 * np.linalg.norm(
            np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]),
            axis=1,
        )
        carcass = named("carcass")
        louver = named("louver")
        inner_area = areas[carcass & (reason == 3) & ~target].sum()
        total_area = areas[carcass].sum()
        if total_area <= 0 or inner_area < 0.15 * total_area:
            errors.append("louvered cabinet inner carcass was not excluded")
        if not np.any(carcass & target):
            errors.append("louvered cabinet lost its exterior carcass targets")
        if not np.any(louver & (reason == 3) & ~target):
            errors.append("louver rear has no excluded faces")
        if not np.any(louver & target):
            errors.append("louver front lost its targets")
        if np.any(back) and (not np.any(back & (reason == 3)) or not np.any(back & target)):
            errors.append("louvered cabinet back lost its inner or outer policy")
        rear_area = areas[back & (normals[:, 0] < -0.75)].sum()
        full_back_area = np.ptp(vertices[:, 1]) * np.ptp(vertices[:, 2])
        if rear_area < 0.5 * full_back_area:
            errors.append("louvered cabinet broad back panel is missing")
    if generator in REQUIRED_BACK_GENERATORS:
        if not np.any(back):
            errors.append("required pinned back_panel is missing")
        else:
            if generator == "workpiece:corner_cabinet":
                x_min, y_min = centers[:, 0].min(), centers[:, 1].min()
                x_span = max(centers[:, 0].max() - x_min, 1e-6)
                y_span = max(centers[:, 1].max() - y_min, 1e-6)
                main_back = back & (normals[:, 0] < -0.75) & (
                    centers[:, 0] <= x_min + 0.08 * x_span
                )
                return_back = back & (normals[:, 1] < -0.75) & (
                    centers[:, 1] <= y_min + 0.08 * y_span
                )
                areas = 0.5 * np.linalg.norm(
                    np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]),
                    axis=1,
                )
                # OBJ coordinates are millimetres. A panel side edge cannot
                # impersonate the other cabinet's broad exterior back.
                if areas[main_back].sum() < 50_000:
                    errors.append("main cabinet back coverage is missing")
                if areas[return_back].sum() < 50_000:
                    errors.append("return cabinet back coverage is missing")
            elif generator in BACK_EXTENTS:
                axis, low_limit, high_limit = BACK_EXTENTS[generator]
                lo, hi = centers[:, axis].min(), centers[:, axis].max()
                position = (centers[back, axis] - lo) / max(hi - lo, 1e-6)
                if low_limit is not None and position.min() > low_limit:
                    errors.append("back_panel does not reach the lower/left section")
                if position.max() < high_limit:
                    errors.append("back_panel does not reach the upper/right section")
                if generator == "workpiece:tv_stand" and not np.any(
                    np.abs(position - 0.50) < 0.08
                ):
                    errors.append("TV stand middle back_panel is missing")
    if np.any(back):
        if metadata["generator"] == "workpiece:corner_cabinet":
            # The +Y return bay's -X back-panel edge is an interior edge.
            # The true exterior backs lie on the two zero-coordinate planes.
            outer_back = back & (
                ((normals[:, 0] < -0.75) & (centers[:, 0] < 10.0))
                | ((normals[:, 1] < -0.75) & (centers[:, 1] < 10.0))
            )
        else:
            rear_x = centers[back, 0].min()
            outer_back = back & (normals[:, 0] < -0.75) & (np.abs(centers[:, 0] - rear_x) < 0.5)
        if np.any(outer_back & ~target):
            errors.append("exterior cabinet back lost a target face")
        front = named("door_frame", "door_panel", "drawer_front", "drawer")
        # A bookcase or TV stand can contain open bays beside a closed one.
        # Check only the center of the fronted bay, leaving its boundary for
        # visual review rather than treating every back panel as enclosed.
        covered = np.zeros(len(target), dtype=bool)
        if np.any(front):
            front_min = centers[front, 1:3].min(axis=0) + 10.0
            front_max = centers[front, 1:3].max(axis=0) - 10.0
            covered = np.all((centers[:, 1:3] > front_min) & (centers[:, 1:3] < front_max), axis=1)
        if np.any(back & (normals[:, 0] > 0.75) & covered & target):
            errors.append("closed cabinet inner back still targets a face")
    if errors:
        raise ValueError(f"{metadata['generator']} seed {metadata['seed']}: {'; '.join(errors)}")
    return {"generator": metadata["generator"], "seed": metadata["seed"],
            "closed_cavity_faces": int(np.count_nonzero(reason == 3)),
            "outer_back_faces": int(np.count_nonzero(back)),
            "ground_contact_faces": int(np.count_nonzero(ground_faces & (reason == 2)))}


def check_batch(batch: Path, minimum_seeds: int = 20) -> dict:
    episodes = sorted(path.parent for path in batch.glob("episode_*/metadata.json"))
    if len(episodes) < minimum_seeds:
        raise ValueError(f"need {minimum_seeds} episodes; found {len(episodes)}")
    rows = [check_episode(episode) for episode in episodes]
    return {"status": "closed_cavity_policy_passed", "episodes": len(rows),
            "closed_cavity_faces": sum(row["closed_cavity_faces"] for row in rows),
            "ground_contact_faces": sum(row["ground_contact_faces"] for row in rows),
            "seeds": [row["seed"] for row in rows]}
