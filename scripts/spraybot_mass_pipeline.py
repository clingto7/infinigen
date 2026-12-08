"""Resumable per-category mass generation, validation, packaging, and ModelScope upload."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
WORKER = Path(__file__).with_name("spraybot_mass_worker.py")
REVIEWS_DIR = ROOT / "reviews" / "interfaces"
READINESS_PATH = ROOT / "scripts" / "spraybot_parametric_readiness.json"
DEFAULT_REPO = "Spraybot/Spraybot_SPS_V2_0_3x8098_20260901"

# Categories already present under SPS_V2.0/ on ModelScope as of 2026-12-07.
MODELSCOPE_EXISTING_CATEGORIES = frozenset({
    "arched_door",
    "armchair",
    "backed_bench",
    "backless_bench",
    "bar_chair",
    "bar_stool",
    "cabriole_leg_table",
    "cantilever_chair",
    "car_bumper",
    "coat_rack",
    "corner_desk",
    "corner_shelf",
    "crib",
    "drafting_table",
    "folding_chair",
    "folding_screen",
    "folding_table",
    "hairpin_leg_table",
    "ladder_back_chair",
    "ladder_shelf",
    "louvered_door",
    "metal_shelving",
    "opus_chair",
    "serving_cart",
    "square_stool",
    "staggered_display_shelf",
    "stepped_platform",
    "trestle_table",
    "two_tier_coffee_table",
    "window_casing",
    "windsor_chair",
    "workbench",
})


def dataset_category(category_id: str) -> str:
    return "".join(part.title() for part in category_id.split("_"))


def atomic_json(path: Path, value: object) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_accepted_categories(include_existing: bool = False) -> list[dict[str, str]]:
    """Return accepted 66 interfaces from reviews/interfaces/, optionally excluding ModelScope existing."""
    cert = json.loads(READINESS_PATH.read_text(encoding="utf-8"))["certified"]
    from infinigen2.workpieces import CATEGORY_IDS as WORKPIECE_IDS
    from infinigen2.objects.spraybot import CATEGORY_IDS as SPRAYBOT_IDS

    items = []
    for path in sorted(REVIEWS_DIR.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if (record.get("human_review") or {}).get("status") != "accepted":
            continue
        generator = record["interface_id"]
        if generator not in cert:
            raise SystemExit(f"Accepted interface not in parametric readiness: {generator}")
        group, category_id = generator.split(":", 1)
        if group == "workpiece" and category_id not in WORKPIECE_IDS:
            raise SystemExit(f"Unregistered workpiece interface: {generator}")
        if group == "spraybot" and category_id not in SPRAYBOT_IDS:
            raise SystemExit(f"Unregistered spraybot interface: {generator}")
        if not include_existing and category_id in MODELSCOPE_EXISTING_CATEGORIES:
            continue
        items.append({
            "category_id": category_id,
            "dataset_category": dataset_category(category_id),
            "generator": generator,
        })
    return items


def _run_worker_batch(
    item: dict[str, str],
    batch_dir: Path,
    log_dir: Path,
    pass_count: int,
    pass_start_seed: int,
    workers: int,
    allow_failures: bool,
) -> list[dict]:
    processes: list[tuple[subprocess.Popen[str], object]] = []
    stopping = False

    def stop_workers(signum: int, _frame: object) -> None:
        nonlocal stopping
        if stopping:
            return
        stopping = True
        for proc, _fh in processes:
            if proc.poll() is None:
                proc.terminate()
        for proc, fh in processes:
            proc.wait()
            fh.close()
        raise SystemExit(128 + signum)

    prev_sigterm = signal.signal(signal.SIGTERM, stop_workers)
    prev_sigint = signal.signal(signal.SIGINT, stop_workers)
    try:
        for worker_id in range(workers):
            log_path = log_dir / f"worker-{worker_id:02d}.log"
            failure_path = log_dir / f"worker-{worker_id:02d}-failures.json"
            failure_path.unlink(missing_ok=True)
            log_file = log_path.open("a", encoding="utf-8")
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(
                [str(ROOT / "src"), str(ROOT), env.get("PYTHONPATH", "")]
            ).rstrip(os.pathsep)
            env.setdefault("OMP_NUM_THREADS", "1")
            env.setdefault("OPENBLAS_NUM_THREADS", "1")
            env.setdefault("MKL_NUM_THREADS", "1")
            cmd = [
                sys.executable,
                str(WORKER),
                "--category",
                item["category_id"],
                "--generator",
                item["generator"],
                "--batch-dir",
                str(batch_dir),
                "--failure-file",
                str(failure_path),
                "--count",
                str(pass_count),
                "--start-seed",
                str(pass_start_seed),
                "--worker-id",
                str(worker_id),
                "--worker-count",
                str(workers),
                "--strip-sources",
            ]
            if allow_failures:
                cmd.append("--allow-failures")
            proc = subprocess.Popen(
                cmd,
                cwd=ROOT,
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                text=True,
            )
            processes.append((proc, log_file))

        worker_failures = []
        for worker_id, (proc, log_file) in enumerate(processes):
            code = proc.wait()
            log_file.close()
            if code:
                worker_failures.append({"worker": worker_id, "exit_code": code})
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)
        signal.signal(signal.SIGINT, prev_sigint)

    if worker_failures:
        raise RuntimeError(
            f"Worker crash for {item['category_id']}: worker_failures={worker_failures}"
        )

    sample_failures = []
    for worker_id in range(workers):
        failure_path = log_dir / f"worker-{worker_id:02d}-failures.json"
        if failure_path.exists():
            sample_failures.extend(json.loads(failure_path.read_text(encoding="utf-8")))
    return sample_failures


def _existing_valid_seeds(batch_dir: Path, category_id: str) -> set[int]:
    if not batch_dir.exists():
        return set()
    seeds = set()
    for metadata_path in batch_dir.glob("episode_*/metadata.json"):
        try:
            row = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if row.get("category_id") == category_id and row.get("model_file"):
            if (metadata_path.parent / row["model_file"]).is_file():
                seeds.add(int(row["seed"]))
    return seeds


def generate_category(
    item: dict[str, str],
    batch_dir: Path,
    log_dir: Path,
    count: int,
    start_seed: int,
    workers: int,
    max_failure_rate: float = 0.05,
) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    failed_path = log_dir / "failed_seeds.json"
    all_failures: list[dict] = (
        json.loads(failed_path.read_text(encoding="utf-8")) if failed_path.exists() else []
    )
    max_failures = max(50, int(count * max_failure_rate))

    existing = _existing_valid_seeds(batch_dir, item["category_id"])
    initial_workers_finished = all(
        (log_dir / f"worker-{w:02d}-failures.json").exists() for w in range(workers)
    )
    if not existing or not initial_workers_finished:
        batch_failures = _run_worker_batch(
            item, batch_dir, log_dir, count, start_seed, workers, allow_failures=True
        )
        all_failures.extend(batch_failures)
        atomic_json(failed_path, all_failures)
        existing = _existing_valid_seeds(batch_dir, item["category_id"])
    elif not failed_path.exists():
        # Recover failures from an interrupted run whose initial workers finished.
        for w in range(workers):
            fp = log_dir / f"worker-{w:02d}-failures.json"
            if fp.exists():
                all_failures.extend(json.loads(fp.read_text(encoding="utf-8")))
        atomic_json(failed_path, all_failures)

    next_seed = max(
        [start_seed + count]
        + [s + 1 for s in existing]
        + [int(f["seed"]) + 1 for f in all_failures]
    )
    while len(existing) < count:
        if len(all_failures) > max_failures:
            raise RuntimeError(
                f"Exceeded failure budget for {item['category_id']}: "
                f"{len(all_failures)} > {max_failures}"
            )
        needed = count - len(existing)
        print(
            f"  {item['category_id']}: topping up {needed} replacement episodes "
            f"from seed {next_seed} (prior failures={len(all_failures)})...",
            flush=True,
        )
        batch_failures = _run_worker_batch(
            item,
            batch_dir,
            log_dir,
            needed,
            next_seed,
            min(workers, needed),
            allow_failures=True,
        )
        all_failures.extend(batch_failures)
        atomic_json(failed_path, all_failures)
        next_seed += needed
        existing = _existing_valid_seeds(batch_dir, item["category_id"])


def validate_and_index_category(
    item: dict[str, str],
    batch_dir: Path,
    count: int,
    start_seed: int,
) -> list[dict]:
    rows = []
    seen_seeds = set()
    for metadata_path in sorted(batch_dir.glob("episode_*/metadata.json")):
        ep_dir = metadata_path.parent
        row = json.loads(metadata_path.read_text(encoding="utf-8"))
        if row.get("category_id") != item["category_id"]:
            raise ValueError(f"Mismatched category_id in {metadata_path}: {row.get('category_id')}")
        if row.get("parametric_description_status") != "ready":
            raise ValueError(
                f"Parametric not ready in {metadata_path}: {row.get('parametric_description_status')}"
            )
        required = (
            row["model_file"],
            "face_attributes.npz",
            "structure.json",
            "parametric.json",
            "metadata.json",
        )
        for name in required:
            if not (ep_dir / name).is_file():
                raise ValueError(f"Missing {name} in {ep_dir}")
        for forbidden in ("parametric.source.json", "parametric.native-source.json"):
            if (ep_dir / forbidden).exists():
                raise ValueError(f"Intermediate file not stripped in {ep_dir}: {forbidden}")
        seen_seeds.add(int(row["seed"]))
        rows.append(row)

    if len(seen_seeds) != count:
        raise ValueError(
            f"Incomplete seeds for {item['category_id']}: got {len(seen_seeds)}/{count}"
        )

    rows.sort(key=lambda r: r["seed"])
    index_path = batch_dir / "index.jsonl"
    tmp_index = index_path.with_suffix(".jsonl.tmp")
    tmp_index.write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows),
        encoding="utf-8",
    )
    os.replace(tmp_index, index_path)
    return rows


def pack_category(category_dir: Path, batch_name: str) -> tuple[Path, Path, str, int]:
    archive_path = category_dir / f"{batch_name}.tar.zst"
    tmp_archive = category_dir / f".{batch_name}.tar.zst.tmp"
    tmp_archive.unlink(missing_ok=True)
    subprocess.run(
        [
            "tar",
            "--use-compress-program=zstd",
            "-cf",
            str(tmp_archive),
            "-C",
            str(category_dir),
            batch_name,
        ],
        check=True,
    )
    os.replace(tmp_archive, archive_path)
    digest = sha256_file(archive_path)
    sha_path = category_dir / f"{archive_path.name}.sha256"
    sha_path.write_text(f"{digest}  {archive_path.name}\n", encoding="utf-8")
    return archive_path, sha_path, digest, archive_path.stat().st_size


def get_modelscope_api():
    from modelscope.hub.api import HubApi

    api = HubApi()
    token = os.environ.get("MODELSCOPE_API_KEY")
    if token:
        api.login(token)
    return api


def upload_category(
    api: object,
    repo_id: str,
    dataset_cat: str,
    archive_path: Path,
    sha_path: Path,
) -> None:
    for local_path in (archive_path, sha_path):
        remote_path = f"SPS_V2.0/{dataset_cat}/{local_path.name}"
        api.upload_file(
            path_or_fileobj=str(local_path),
            path_in_repo=remote_path,
            repo_id=repo_id,
            repo_type="dataset",
            commit_message=f"Add {dataset_cat} ({archive_path.name})",
        )
    remote_files = api.get_dataset_files(
        repo_id=repo_id,
        revision="master",
        root_path=f"SPS_V2.0/{dataset_cat}",
        recursive=False,
        page_size=100,
    )
    remote_paths = {f.get("Path") for f in remote_files}
    for local_path in (archive_path, sha_path):
        remote_path = f"SPS_V2.0/{dataset_cat}/{local_path.name}"
        if remote_path not in remote_paths:
            raise RuntimeError(f"Remote verification failed for {remote_path}")


def update_remote_manifest(
    api: object,
    repo_id: str,
    state: dict,
    workdir: Path,
) -> None:
    from modelscope.hub.file_download import dataset_file_download

    local_manifest = dataset_file_download(repo_id, "SPS_V2.0/manifest.json")
    manifest = json.loads(Path(local_manifest).read_text(encoding="utf-8"))
    by_cat = {entry["category"]: entry for entry in manifest.get("categories", [])}
    for cat_state in state.get("categories", {}).values():
        if cat_state.get("status") != "uploaded":
            continue
        by_cat[cat_state["dataset_category"]] = {
            "category": cat_state["dataset_category"],
            "collection": cat_state["batch_directory"],
            "archive": cat_state["remote_archive"],
            "episodes": cat_state["episodes"],
            "bytes": cat_state["bytes"],
            "sha256": cat_state["sha256"],
            "includes_parametric": True,
        }
    manifest["categories"] = [by_cat[k] for k in sorted(by_cat)]
    manifest["updated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out_manifest = workdir / "manifest.json"
    atomic_json(out_manifest, manifest)
    api.upload_file(
        path_or_fileobj=str(out_manifest),
        path_in_repo="SPS_V2.0/manifest.json",
        repo_id=repo_id,
        repo_type="dataset",
        commit_message="Update SPS_V2.0/manifest.json with new production categories",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="working directory for SPS_V2.0/ and logs")
    parser.add_argument("--count", type=int, default=10_000, help="episodes per category")
    parser.add_argument("--start-seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=20)
    parser.add_argument(
        "--categories",
        help="comma-separated category_id list (defaults to 34 accepted not on ModelScope)",
    )
    parser.add_argument("--include-existing", action="store_true")
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--upload", action="store_true", help="upload archives to ModelScope")
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="delete local unpacked batch and .tar.zst after verified upload",
    )
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="update remote SPS_V2.0/manifest.json after uploads complete",
    )
    parser.add_argument(
        "--max-failure-rate",
        type=float,
        default=0.05,
        help="max allowed per-seed failure rate before aborting a category",
    )
    parser.add_argument(
        "--continue-on-error",
        action="store_true",
        help="record failed categories and continue to the next category",
    )
    args = parser.parse_args()
    if args.cleanup and not args.upload:
        parser.error("--cleanup requires --upload")

    output = args.output.expanduser().resolve()
    dataset_root = output / "SPS_V2.0"
    log_root = output / "run-logs"
    dataset_root.mkdir(parents=True, exist_ok=True)
    log_root.mkdir(parents=True, exist_ok=True)

    all_items = load_accepted_categories(include_existing=args.include_existing or bool(args.categories))
    if args.categories:
        wanted = [c.strip() for c in args.categories.split(",") if c.strip()]
        by_id = {item["category_id"]: item for item in all_items}
        missing = [c for c in wanted if c not in by_id]
        if missing:
            raise SystemExit(f"Categories not in accepted 66 set: {missing}")
        items = [by_id[c] for c in wanted]
    else:
        items = all_items

    state_path = output / "pipeline_state.json"
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        state = {
            "repo": args.repo,
            "count_per_category": args.count,
            "start_seed": args.start_seed,
            "git_commit": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                capture_output=True, check=False
            ).stdout.strip(),
            "categories": {},
        }
        atomic_json(state_path, state)

    api = get_modelscope_api() if args.upload else None
    date_tag = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%m%d")

    for idx, item in enumerate(items, 1):
        cid = item["category_id"]
        dcat = item["dataset_category"]
        prev = state["categories"].get(cid, {})
        if (
            args.upload
            and prev.get("status") == "uploaded"
            and prev.get("episodes") == args.count
            and prev.get("start_seed") == args.start_seed
        ):
            print(f"[{idx}/{len(items)}] {cid}: already uploaded, skipping.", flush=True)
            continue

        category_dir = dataset_root / dcat
        existing_batches = (
            sorted(p.name for p in category_dir.glob(f"*__{dcat}_LDB01_{args.count}") if p.is_dir())
            if category_dir.exists()
            else []
        )
        batch_name = (
            prev.get("batch_directory")
            or (existing_batches[-1] if existing_batches else None)
            or f"{date_tag}__{dcat}_LDB01_{args.count}"
        )
        batch_dir = category_dir / batch_name
        cat_log_dir = log_root / cid
        try:
            print(f"[{idx}/{len(items)}] {cid}: generating {args.count} episodes...", flush=True)
            generate_category(
                item,
                batch_dir,
                cat_log_dir,
                args.count,
                args.start_seed,
                args.workers,
                max_failure_rate=args.max_failure_rate,
            )

            print(f"[{idx}/{len(items)}] {cid}: validating and indexing...", flush=True)
            validate_and_index_category(item, batch_dir, args.count, args.start_seed)

            print(f"[{idx}/{len(items)}] {cid}: packing tar.zst...", flush=True)
            archive_path, sha_path, digest, nbytes = pack_category(category_dir, batch_name)

            entry = {
                "category_id": cid,
                "dataset_category": dcat,
                "batch_directory": batch_name,
                "episodes": args.count,
                "start_seed": args.start_seed,
                "archive": archive_path.name,
                "remote_archive": f"SPS_V2.0/{dcat}/{archive_path.name}",
                "bytes": nbytes,
                "sha256": digest,
                "status": "packed",
            }
            state["categories"][cid] = entry
            atomic_json(state_path, state)

            if args.upload:
                print(f"[{idx}/{len(items)}] {cid}: uploading {nbytes / (1024**2):.1f} MiB...", flush=True)
                upload_category(api, args.repo, dcat, archive_path, sha_path)
                entry["status"] = "uploaded"
                entry["uploaded_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                atomic_json(state_path, state)
                if args.cleanup:
                    shutil.rmtree(batch_dir)
                    archive_path.unlink(missing_ok=True)
                    print(f"[{idx}/{len(items)}] {cid}: cleaned local files.", flush=True)
        except Exception as error:
            if not args.continue_on_error:
                raise
            print(f"[{idx}/{len(items)}] {cid}: FAILED ({error}); continuing.", flush=True)
            state["categories"][cid] = {
                "category_id": cid,
                "dataset_category": dcat,
                "batch_directory": batch_name,
                "status": "failed",
                "error": f"{type(error).__name__}: {error}",
            }
            atomic_json(state_path, state)

    if args.upload and args.update_manifest:
        print("Updating remote SPS_V2.0/manifest.json...", flush=True)
        update_remote_manifest(api, args.repo, state, output)

    print(f"Pipeline finished for {len(items)} categories.", flush=True)


if __name__ == "__main__":
    main()
