"""Conservative checks for the fixed closed-cabinet spray task.

Reads the exported OBJ, per-face attributes and structure legend. The check is
limited to axis-aligned cabinet fronts whose outward direction is +X. It does
not infer nozzle reach or decide whether a gap makes a cavity open.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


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
}

BACK_COVERAGE = {
    "workpiece:tv_stand": (1, 3), "workpiece:bookcase_with_doors": (1, 2),
    "workpiece:corner_cabinet": (2, 0), "workpiece:kitchen_island": (1, 2),
    "workpiece:sideboard": (1, 2), "spraybot:storage_drawer_cabinet": (2, 1),
    "workpiece:sliding_door_cabinet": (1, 1), "workpiece:wall_cabinet": (1, 1),
    "workpiece:wardrobe": (1, 1), "workpiece:storage_bench": (1, 1),
    "workpiece:dressing_table": (1, 2), "workpiece:nightstand": (2, 1),
}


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

    errors = []
    if np.any((reason == 3) & target):
        errors.append("internal_cavity reason still targets a face")
    closed = np.any(named("door_frame", "door_panel", "drawer_front", "drawer"))
    if metadata["generator"] not in {"workpiece:storage_chest", "spraybot:storage_bed"} and not closed and np.any(reason == 3):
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
    if np.any(named("drawer_front", "drawer") & (normals[:, 0] < -0.75) & target):
        errors.append("closed drawer front rear still targets a face")
    back = named("back_panel")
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
    generator = metadata["generator"]
    if generator in REQUIRED_BACK_GENERATORS:
        if not np.any(back):
            errors.append("required pinned back_panel is missing")
        else:
            axis, bands = BACK_COVERAGE[generator]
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
                if not np.any(main_back):
                    errors.append("main cabinet back coverage is missing")
                if not np.any(return_back):
                    errors.append("return cabinet back coverage is missing")
            else:
                lo, hi = centers[:, axis].min(), centers[:, axis].max()
                occupied = sum(
                    np.any(back & (centers[:, axis] >= lo + (hi - lo) * i / bands)
                              & (centers[:, axis] <= lo + (hi - lo) * (i + 1) / bands))
                    for i in range(bands)
                )
                if occupied < bands:
                    errors.append(f"back_panel does not cover all {bands} structural regions")
            if generator in {"workpiece:nightstand", "spraybot:storage_drawer_cabinet"}:
                z = centers[back, 2]
                if z.max() <= centers[:, 2].min() + 0.55 * (centers[:, 2].max() - centers[:, 2].min()):
                    errors.append("upper storage section lacks a back_panel")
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
            "outer_back_faces": int(np.count_nonzero(back))}


def check_batch(batch: Path, minimum_seeds: int = 20) -> dict:
    episodes = sorted(path.parent for path in batch.glob("episode_*/metadata.json"))
    if len(episodes) < minimum_seeds:
        raise ValueError(f"need {minimum_seeds} episodes; found {len(episodes)}")
    rows = [check_episode(episode) for episode in episodes]
    return {"status": "closed_cavity_policy_passed", "episodes": len(rows),
            "closed_cavity_faces": sum(row["closed_cavity_faces"] for row in rows),
            "seeds": [row["seed"] for row in rows]}
