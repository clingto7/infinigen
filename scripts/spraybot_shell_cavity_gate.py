"""Check exported review models for the eight hollow-shell coating policies.

This detects missing inner-face exclusions and loss of all outer targets. It
does not prove that every cavity triangle is excluded or that a robot can
reach every remaining target; those need generator-specific and motion checks.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


SHELLS = frozenset({
    "circle_rect_duct", "connected_drums", "cross_pipe", "crossing_bores",
    "eccentric_reducer", "flanged_elbow", "radial_rib_shell",
    "windowed_cylinder",
})


def check_model(path: Path) -> dict:
    model = json.loads(path.read_text(encoding="utf-8"))
    generator = model["generator"]
    if generator not in {f"workpiece:{name}" for name in SHELLS}:
        raise ValueError(f"not a hollow-shell interface: {generator}")
    triangles = model["triangles"]
    target = np.asarray(model["spray_target"], dtype=bool)
    reason = np.asarray(model["spray_target_reason"], dtype=int)
    parts = np.asarray(model["part_id"], dtype=int)
    if any(len(field) != len(triangles) for field in (target, reason, parts)):
        raise ValueError(f"triangle field length mismatch: {path}")
    legend = {int(key): name for key, name in model["part_legend"].items()}
    shell_ids = [part for part, name in legend.items() if name == "shell"]
    if len(shell_ids) != 1:
        raise ValueError(f"missing unique shell part: {path}")
    shell = parts == shell_ids[0]
    cavity = reason == 3
    if np.any(cavity & target) or np.any((~target) & (reason == 0)):
        raise ValueError(f"spray target and reason disagree: {path}")
    inner_count = int(np.count_nonzero(shell & cavity & ~target))
    outer_count = int(np.count_nonzero(shell & target))
    if inner_count == 0 or outer_count == 0:
        raise ValueError(f"shell lost inner exclusion or outer targets: {path}")
    if inner_count < 0.05 * np.count_nonzero(shell):
        raise ValueError(f"shell cavity exclusion implausibly sparse: {path}")
    for part, name in legend.items():
        if name in {"flange", "rib"} and np.any(parts == part) and not np.any((parts == part) & target):
            raise ValueError(f"all {name} faces lost target status: {path}")
    return {
        "generator": generator,
        "seed": model["seed"],
        "triangles": len(triangles),
        "inner_shell_triangles": inner_count,
        "outer_shell_triangles": outer_count,
    }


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
