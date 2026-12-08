#!/usr/bin/env python3
"""Validate paper counts, case memberships, portable manifests, and file hashes."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
import sys

import case_inputs


ROOT = Path(__file__).resolve().parent.parent


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def local_path(relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Unsafe relative path: {relative}")
    full = (ROOT / path).resolve()
    if not full.is_relative_to(ROOT.resolve()):
        raise ValueError(f"Path escapes the checkout: {relative}")
    return full


def check_public_documentation(root: Path) -> int:
    """Reject internal notes and draft prose in a delivery checkout."""
    for directory in ('docs', 'common', 'release', 'benchmark/review'):
        if (root / directory).exists():
            raise ValueError('Internal directory in delivery checkout: ' + directory)
    internal_names = {'AGENTS.MD', 'RELEASE_STATUS.MD', 'TASK_CASE_STATUS.MD'}
    draft_markers = re.compile(
        r'(?im)^\s*#{1,6}\s+.*\b(?:unreleased|handoff|readiness|internal notes)\b'
        r'|\breviewer update prepared\b|\blocal candidate update\b'
        r'|\bunder review\b|\bprovisional\b|\bunder development\b'
        r'|\blatest status\s*[—:]|\bmanual upload\b'
    )
    checked = 0
    for path in root.rglob('*.md'):
        if '.git' in path.relative_to(root).parts:
            continue
        if path.name.upper() in internal_names or path.name.upper().startswith('HANDOFF'):
            raise ValueError('Internal Markdown in delivery checkout: ' + str(path.relative_to(root)))
        if draft_markers.search(path.read_text()):
            raise ValueError('Draft prose in delivery documentation: ' + str(path.relative_to(root)))
        checked += 1
    return checked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-payloads", action="store_true")
    parser.add_argument("--standalone", action="store_true")
    parser.add_argument("--require-assets", action="store_true", help="Also hash every referenced asset")
    parser.add_argument("--require-dual-artifacts", action="store_true",
                        help="Require complete qualified formal packages for both tool routes")
    parser.add_argument("--check-public-docs", action="store_true",
                        help="Reject internal notes and draft prose in a delivery checkout")
    parser.add_argument("--require-instructions", action="store_true",
                        help="Require explicit Direct or separate Round-trip starting instructions")
    args = parser.parse_args()
    if args.check_public_docs:
        try:
            checked_documents = check_public_documentation(ROOT)
        except (OSError, ValueError) as error:
            parser.exit(1, f"Public documentation check failed: {error}\n")
        print(f"Checked {checked_documents} public Markdown documents; no internal notes or draft prose.")
    errors = []
    checked_assets = {}
    file_references = 0
    release = json.loads((ROOT / "benchmark/release.json").read_text())
    total = 0
    for task in release["tasks"]:
        try:
            folder = local_path(task["path"])
            index = folder / "cases.jsonl"
            pointer = json.loads((folder / "release.json").read_text())
            rows = read_rows(index)
            ids = [row["case_id"] for row in rows]
            if digest(index) != task["case_index_sha256"] or digest(index) != pointer["case_index_sha256"]:
                raise ValueError("Case-index hash mismatch")
            if len(rows) != task["frozen_cases"] or len(rows) != pointer["frozen_cases"]:
                raise ValueError("Case count mismatch")
            if len(ids) != len(set(ids)) or any(row["task_id"] != task["task"] for row in rows):
                raise ValueError("Duplicate ID or incorrect task ID")
            total += len(rows)
            for view, count in (("source_wise", 5), ("balanced_20", 20)):
                if (folder / view).exists():
                    paths = sorted((folder / view).glob("*.jsonl"))
                    members = [row["case_id"] for path in paths for row in read_rows(path)]
                    if len(paths) != count or len(members) != len(set(members)) or set(members) != set(ids):
                        raise ValueError(f"Invalid {view} partition")
            if args.require_payloads or args.standalone or args.require_assets or args.require_instructions:
                for row in rows:
                    payload_path = local_path(row['payload_manifest'])
                    manifest = json.loads(payload_path.read_text())
                    if args.require_instructions:
                        manifest = case_inputs.load(ROOT, payload_path, manifest)
                        entries = manifest['entry_points']
                        if not entries:
                            raise ValueError('Missing starting instruction: ' + row['case_id'])
                        if manifest['task_protocol'] == 'round_trip':
                            if not (any(name.startswith('stage1/') for name in entries)
                                    and any(name.startswith('stage2_template/') for name in entries)):
                                raise ValueError('Round-trip case lacks separate stage instructions')
                        elif any(name.startswith('stage') for name in entries):
                            raise ValueError('Direct case incorrectly uses a Round-trip instruction view')
                    if manifest["case_id"] != row["case_id"] or manifest["task_id"] != task["task"]:
                        raise ValueError("Manifest identity mismatch")
                    names = [file["name"] for file in manifest["files"]]
                    if len(names) != len(set(names)):
                        raise ValueError("Duplicate retained file names")
                    for name in names:
                        if Path(name).is_absolute() or ".." in Path(name).parts:
                            raise ValueError(f"Unsafe file name: {name}")
                    if not set(manifest["entry_points"]).issubset(names):
                        raise ValueError("Entry instruction missing from retained files")
                    if args.require_assets:
                        for file in manifest["files"]:
                            file_references += 1
                            path = local_path(file["asset"])
                            expected = (file["size"], file["sha256"])
                            if path not in checked_assets:
                                actual = (path.stat().st_size, digest(path))
                                if actual != expected:
                                    raise ValueError(f"Asset integrity mismatch: {file['name']}")
                                checked_assets[path] = actual
                            elif checked_assets[path] != expected:
                                raise ValueError("Conflicting asset metadata")
        except (OSError, ValueError, KeyError) as error:
            errors.append(f"Task {task['task']}: {error}")
    if len(release["tasks"]) != 14 or total != release["paper_aligned_frozen_cases"]:
        errors.append("Top-level task or case count mismatch")
    additional_inputs = 0
    for path in (ROOT / 'benchmark/inputs').glob('*.json'):
        try:
            inputs = json.loads(path.read_text())
            payload_path = local_path(inputs['payload_manifest'])
            payload = json.loads(payload_path.read_text())
            modes = list(inputs.get('modes', {})) or [None]
            for mode in modes:
                combined = case_inputs.load(ROOT, payload_path, payload, mode)
                entries = {entry['name']: entry for entry in combined['files']}
                if not set(combined['entry_points']).issubset(entries):
                    raise ValueError('Packaged instruction is missing')
            for entry in inputs['files'] + [entry for files in inputs.get('modes', {}).values() for entry in files]:
                local_path(entry['name'])
                asset_path = local_path(entry['asset'])
                expected = (entry['size'], entry['sha256'])
                if asset_path not in checked_assets:
                    actual = (asset_path.stat().st_size, digest(asset_path))
                    if actual != expected:
                        raise ValueError('Packaged agent input hash mismatch')
                    checked_assets[asset_path] = actual
                elif checked_assets[asset_path] != expected:
                    raise ValueError('Conflicting packaged input metadata')
            additional_inputs += 1
        except (OSError, ValueError, KeyError) as error:
            errors.append(f'Agent inputs {path.name}: {error}')
    if errors:
        parser.exit(1, "Validation failed:\n" + "\n".join(errors) + "\n")
    if args.require_dual_artifacts:
        # The formal adapters run with user-site imports disabled. Use their
        # public command so the interpreter and sibling imports match staging.
        command = [sys.executable, '-s', '-B', str(ROOT / 'benchmark/evaluation/artifacts.py'),
                   'check', '--require-complete']
        checked = subprocess.run(command, capture_output=True, text=True)
        if checked.returncode:
            message = checked.stderr.strip() or checked.stdout.strip()
            parser.exit(1, f'Evaluation artifact validation failed: {message}\n')
    print(f"Validated 14 tasks / {total:,} cases and all source/slice partitions.")
    if additional_inputs:
        print(f"Validated {additional_inputs:,} additional packaged agent input manifests.")
    if args.require_assets:
        print(f"Verified {file_references:,} file references / {len(checked_assets):,} unique assets.")


if __name__ == "__main__":
    main()
