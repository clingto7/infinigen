"""Open a Web review root after every interface in its explicit scope passes."""

import argparse
from collections import Counter
import json
from pathlib import Path

from spraybot_generator_ui_server import GENERATORS
from spraybot_review_root import load


def audit(review_root: Path, checks_root: Path, seeds_per_interface: int,
          categories: list[str] | None = None) -> dict:
    registered = {item['id'] for item in GENERATORS}
    scope = set(categories) if categories is not None else registered
    if not scope or len(scope) != (len(categories) if categories is not None else len(registered)):
        raise ValueError('review scope is empty or contains duplicate interfaces')
    if scope - registered:
        raise ValueError(f'unknown review interfaces: {sorted(scope - registered)}')
    manifest = load(review_root)
    if set(manifest['interfaces']) != scope:
        raise ValueError(f'review manifest differs from scope: missing {sorted(scope - set(manifest["interfaces"]))}, extra {sorted(set(manifest["interfaces"]) - scope)}')
    batch = json.loads((review_root / 'batch-status.json').read_text())
    rows = batch['results']
    expected = {(generator, seed) for generator in scope for seed in range(seeds_per_interface)}
    seen = {(row['generator'], row['seed']) for row in rows}
    if (batch['completed'] != len(expected) or batch['planned'] != len(expected)
            or len(rows) != len(expected) or seen != expected
            or any(row['status'] not in {'candidate', 'ready'} for row in rows)):
        raise ValueError('review batch is not complete and free of incomplete descriptions')
    for generator in scope:
        episodes = manifest['interfaces'][generator]['episodes']
        if set(episodes) != {f'seed_{seed:010d}' for seed in range(seeds_per_interface)}:
            raise ValueError(f'review root has wrong seeds: {generator}')
    evidence = {}
    for path in checks_root.rglob('machine-check.json'):
        generator = path.parent.name
        if generator not in scope or generator in evidence:
            continue
        check = json.loads(path.read_text())
        geometry = check.get('geometry_gate', {})
        invariance = check.get('capture_invariance', {})
        handles = check.get('handle_target_policy', {})
        if (geometry.get('status') == 'parametric_geometry_gate_passed'
                and invariance.get('status') == 'capture_invariance_passed'
                and handles.get('status') == 'handle_target_policy_passed'
                and geometry.get('episodes', 0) >= 20
                and len(invariance.get('seeds_compared', [])) >= 20
                and handles.get('episodes', 0) >= 20
                and geometry.get('category_id') == generator.split(':', 1)[1]
                and invariance.get('category_id') == generator.split(':', 1)[1]
                and handles.get('category_id') == generator.split(':', 1)[1]):
            evidence[generator] = str(path)
    if set(evidence) != scope:
        raise ValueError(f'missing passed machine gates: {sorted(scope - set(evidence))}')
    return {
        'registered_interfaces': len(registered),
        'review_scope_interfaces': len(scope),
        'review_scope_ids': sorted(scope),
        'screen_complete': len(scope),
        'machine_gate_passed': len(evidence),
        'passed_interfaces': sorted(evidence),
        'machine_gate_evidence': evidence,
        'review_episodes': len(rows),
        'review_status_counts': dict(Counter(row['status'] for row in rows)),
        'incomplete_interfaces': [],
        'gate_failures': [],
        'all_automatic_checks_passed': True,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review_root', type=Path)
    parser.add_argument('machine_checks_root', type=Path)
    parser.add_argument('--seeds-per-interface', type=int, default=10)
    parser.add_argument('--categories', nargs='+', help='explicit interface IDs in this review root')
    args = parser.parse_args()
    if args.seeds_per_interface < 1:
        parser.error('seeds per interface must be positive')
    result = audit(args.review_root, args.machine_checks_root, args.seeds_per_interface,
                   args.categories)
    destination = args.review_root / 'automation-status.json'
    temporary = destination.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    temporary.replace(destination)
    print(json.dumps({key: result[key] for key in ('registered_interfaces', 'review_scope_interfaces', 'machine_gate_passed',
                                                  'review_episodes', 'review_status_counts',
                                                  'all_automatic_checks_passed')}))
