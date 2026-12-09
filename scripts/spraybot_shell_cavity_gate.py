"""Check exported review models for hollow-shell coating policies.

This detects missing inner-face exclusions and loss of all outer targets. It
does not prove that every cavity triangle is excluded or that a robot can
reach every remaining target; those need generator-specific and motion checks.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


_CALIBRATED_SHELLS = frozenset({
    "circle_rect_duct", "connected_drums", "cross_pipe", "crossing_bores",
    "eccentric_reducer", "flanged_elbow", "radial_rib_shell",
    "windowed_cylinder",
})

SHELLS = _CALIBRATED_SHELLS | {
    "inclined_bore",
    "pump_body",
    "wye_pipe",
}


def check_fields(
    generator: str,
    seed: int,
    triangle_count: int,
    target: np.ndarray,
    reason: np.ndarray,
    parts: np.ndarray,
    legend: dict[int, str],
) -> dict:
    if generator not in {f"workpiece:{name}" for name in SHELLS}:
        raise ValueError(f"not a hollow-shell interface: {generator}")
    if any(len(field) != triangle_count for field in (target, reason, parts)):
        raise ValueError(f"{generator} seed {seed}: triangle field length mismatch")
    shell_ids = [part for part, name in legend.items() if name == "shell"]
    if len(shell_ids) != 1:
        raise ValueError(f"{generator} seed {seed}: missing unique shell part")
    shell = parts == shell_ids[0]
    cavity = reason == 3
    if np.any(cavity & target) or np.any((~target) & (reason == 0)):
        raise ValueError(f"{generator} seed {seed}: spray target and reason disagree")
    inner_count = int(np.count_nonzero(shell & cavity & ~target))
    outer_count = int(np.count_nonzero(shell & target))
    if inner_count == 0 or outer_count == 0:
        raise ValueError(f"{generator} seed {seed}: shell lost inner exclusion or outer targets")
    if generator.removeprefix("workpiece:") in _CALIBRATED_SHELLS and inner_count < 0.05 * np.count_nonzero(shell):
        raise ValueError(f"{generator} seed {seed}: shell cavity exclusion implausibly sparse")
    for part, name in legend.items():
        if name in {"flange", "rib"} and np.any(parts == part) and not np.any((parts == part) & target):
            raise ValueError(f"{generator} seed {seed}: all {name} faces lost target status")
    return {
        "generator": generator,
        "seed": seed,
        "triangles": triangle_count,
        "inner_shell_triangles": inner_count,
        "outer_shell_triangles": outer_count,
    }


def check_model(path: Path) -> dict:
    model = json.loads(path.read_text(encoding="utf-8"))
    return check_fields(
        model["generator"], int(model["seed"]), len(model["triangles"]),
        np.asarray(model["spray_target"], dtype=bool),
        np.asarray(model["spray_target_reason"], dtype=int),
        np.asarray(model["part_id"], dtype=int),
        {int(key): name for key, name in model["part_legend"].items()},
    )


def check_episode(episode: Path) -> dict:
    metadata = json.loads((episode / "metadata.json").read_text(encoding="utf-8"))
    structure = json.loads((episode / "structure.json").read_text(encoding="utf-8"))
    with np.load(episode / "face_attributes.npz") as fields:
        target = fields["spray_target"].astype(bool)
        reason = fields["spray_target_reason"].astype(int)
        parts = fields["spray_part"].astype(int)
    with (episode / metadata["model_file"]).open(encoding="ascii") as stream:
        triangle_count = sum(line.startswith("f ") for line in stream)
    return check_fields(
        metadata["generator"], int(metadata["seed"]), triangle_count,
        target, reason, parts,
        {int(key): name for key, name in structure["part_legend"].items()},
    )


def check_batch(batch: Path, minimum_seeds: int = 20) -> dict:
    episodes = sorted(path.parent for path in batch.glob("episode_*/metadata.json"))
    if len(episodes) < minimum_seeds:
        raise ValueError(f"need {minimum_seeds} episodes; found {len(episodes)}")
    rows = [check_episode(episode) for episode in episodes]
    if len({row["seed"] for row in rows}) != len(rows):
        raise ValueError(f"{batch}: repeated seed")
    return {"status": "shell_cavity_policy_passed", "episodes": len(rows), "rows": rows}


def check_root(root: Path, minimum_seeds: int = 10) -> dict:
    rows = []
    for name in sorted(SHELLS):
        paths = sorted((root / "interfaces" / f"workpiece:{name}" / "episodes").glob("seed_*/model.json"))
        if len(paths) < minimum_seeds:
            raise ValueError(f"{name}: need {minimum_seeds} models, found {len(paths)}")
        category_rows = [check_model(path) for path in paths]
        if len({row["seed"] for row in category_rows}) != len(category_rows):
            raise ValueError(f"{name}: repeated seed")
        rows.extend(category_rows)
    return {"status": "shell_cavity_policy_passed", "models": len(rows), "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review_root", type=Path)
    parser.add_argument("--minimum-seeds", type=int, default=10)
    args = parser.parse_args()
    print(json.dumps(check_root(args.review_root, args.minimum_seeds), ensure_ascii=False))


if __name__ == "__main__":
    main()
