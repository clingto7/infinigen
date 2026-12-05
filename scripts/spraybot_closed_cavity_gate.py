"""Conservative checks for the fixed closed-cabinet spray task.

Reads the exported OBJ, per-face attributes and structure legend. The check is
limited to axis-aligned cabinet fronts whose outward direction is +X. It does
not infer nozzle reach or decide whether a gap makes a cavity open.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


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
