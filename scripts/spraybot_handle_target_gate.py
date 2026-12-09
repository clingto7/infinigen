"""Check that every exported handle face remains a coating target.

This is a task policy, not a robot-reachability check. It reads the exported
face fields and part legend so both shared and native generator labels count.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def check_episode(episode: Path) -> dict:
    metadata = json.loads((episode / "metadata.json").read_text())
    structure = json.loads((episode / "structure.json").read_text())
    handles = {
        int(code) for code, name in structure["part_legend"].items()
        if "handle" in name.lower() or "pull" in name.lower()
    }
    with np.load(episode / "face_attributes.npz", allow_pickle=False) as fields:
        parts = fields["spray_part"].astype(int)
        target = fields["spray_target"].astype(bool)
        reason = fields["spray_target_reason"].astype(int)
    if len(parts) != len(target) or len(parts) != len(reason):
        raise ValueError(f"handle fields differ in length: {episode}")
    if metadata["generator"] in {"spraybot:single_door", "spraybot:double_door"}:
        glass = np.isin(parts, [int(code) for code, name in structure["part_legend"].items() if name == "glass"])
        if np.any(glass & (target | (reason != 1))):
            raise ValueError(f"{metadata['generator']} seed {metadata['seed']}: glass must use non_spray_material")
    mask = np.isin(parts, list(handles))
    invalid = mask & (~target | (reason != 0))
    if np.any(invalid):
        raise ValueError(
            f"{metadata['generator']} seed {metadata['seed']}: "
            f"{int(np.count_nonzero(invalid))} handle faces are not targets"
        )
    return {"generator": metadata["generator"], "seed": metadata["seed"],
            "handle_faces": int(np.count_nonzero(mask))}


def check_batch(batch: Path, minimum_seeds: int = 20) -> dict:
    episodes = sorted(path.parent for path in batch.glob("episode_*/metadata.json"))
    if len(episodes) < minimum_seeds:
        raise ValueError(f"need {minimum_seeds} episodes; found {len(episodes)}")
    rows = [check_episode(episode) for episode in episodes]
    if ({row["generator"] for row in rows} != {batch.name}
            or len({row["seed"] for row in rows}) != len(rows)):
        raise ValueError(f"mixed interface or duplicate seeds: {batch}")
    return {
        "status": "handle_target_policy_passed",
        "category_id": batch.name.split(":", 1)[1],
        "episodes": len(rows),
        "handle_faces": sum(row["handle_faces"] for row in rows),
        "seeds": [row["seed"] for row in rows],
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batches", type=Path, nargs="+")
    parser.add_argument("--minimum-seeds", type=int, default=20)
    args = parser.parse_args()
    for batch in args.batches:
        print(json.dumps(check_batch(batch, args.minimum_seeds)))
