#!/usr/bin/env python3
"""Export one retained case or an explicitly packaged agent-input view."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import case_inputs


ROOT = Path(__file__).resolve().parent.parent
INPUT_ROOTS = {"public": ("public", "visible"), "stage1": ("stage1",), "stage2": ("stage2_template",)}


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def resolve_inside_root(relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Unsafe relative path: {relative}")
    resolved = (ROOT / path).resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f"Path escapes the repository: {relative}")
    return resolved


def find_case(task_id: str, case_id: str) -> dict:
    release = json.loads((ROOT / "benchmark/release.json").read_text())
    task = next((task for task in release["tasks"] if task["task"] == task_id), None)
    if task is None:
        raise ValueError(f"Unknown task: {task_id}")
    for line in (ROOT / task["path"] / "cases.jsonl").read_text().splitlines():
        case = json.loads(line)
        if case["case_id"] == case_id:
            return case
    raise ValueError(f"Unknown case in Task {task_id}: {case_id}")


def selected_files(manifest: dict, view: str) -> list[tuple[dict, Path]]:
    selected = []
    for entry in manifest["files"]:
        name = Path(entry["name"])
        if name.is_absolute() or ".." in name.parts:
            raise ValueError(f"Unsafe case file name: {name}")
        if view == "full":
            selected.append((entry, name))
        elif len(name.parts) > 1 and name.parts[0] in INPUT_ROOTS[view]:
            selected.append((entry, Path(*name.parts[1:])))
    if not selected:
        raise ValueError(
            f"No standalone {view} inputs are packaged for this case. "
            "Its runner must assemble the recorded inputs; use --view full "
            "for human inspection. Do not substitute private references."
        )
    names = [name.as_posix() for _, name in selected]
    if len(names) != len(set(names)):
        raise ValueError("Selected input roots contain colliding output names")
    return selected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--view", choices=("full", "public", "stage1", "stage2"), default="full")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("easy", "hard"), help="Select a packaged debugging mode")
    parser.add_argument("--generated-text", type=Path, help="Accepted Stage 1 text for a Stage 2 workspace")
    args = parser.parse_args()
    try:
        case = find_case(args.task, args.case)
        payload_path = resolve_inside_root(case["payload_manifest"])
        manifest = json.loads(payload_path.read_text())
        manifest = case_inputs.load(ROOT, payload_path, manifest, args.mode)
        if args.view == 'public' and manifest.get('task_protocol') == 'round_trip':
            raise ValueError('Use --view stage1 or --view stage2 for a Round-trip case')
        if args.view == 'public' and manifest.get('source_context_complete') is False:
            raise ValueError('Starting instructions are packaged, but the pinned pre-fix project source must be restored before creating an agent workspace')
        generated_text = None
        if args.generated_text is not None:
            if args.view != 'stage2' or not manifest.get('generated_text_name'):
                raise ValueError('Generated Stage 1 text applies only to a packaged Round-trip Stage 2 view')
            generated_text = args.generated_text.read_bytes()
        selected = selected_files(manifest, args.view)
        output = args.output.resolve()
        if output.exists():
            raise ValueError("Output already exists; choose a fresh directory")
        if output.is_relative_to(ROOT.resolve()):
            raise ValueError("Choose an output outside the repository to preserve release files")
        # Verify the entire selection before creating a workspace.
        for entry, _ in selected:
            source = resolve_inside_root(entry["asset"])
            if source.stat().st_size != entry["size"] or file_digest(source) != entry["sha256"]:
                raise ValueError(f"Asset integrity mismatch: {entry['name']}")
        output.mkdir(parents=True)
        for entry, relative in selected:
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(resolve_inside_root(entry["asset"]), target)
        if generated_text is not None:
            (output / manifest['generated_text_name']).write_bytes(generated_text)
        print(f"Materialized {len(selected)} files ({args.view}) at {output}")
        if args.view == "stage2":
            print("This is a template: add only the accepted Stage 1 text before reconstruction.")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Materialization stopped: {error}\n")


if __name__ == "__main__":
    main()
