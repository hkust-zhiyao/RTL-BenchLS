#!/usr/bin/env python3
"""Score Task 3.2a reference edits, optionally with packaged hardware preservation."""

from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path

import artifacts


ROOT = artifacts.ROOT
TASK = '3.2a'
PROTOCOL = 'reference_diff_match_v1'
REFERENCE_PREFIXES = ('private/reference/', 'private/reconstructed/', 'private/after/')


def lines(data: bytes) -> list[str]:
    """Normalize CRLF and a final newline only; keep comments, strings and spacing."""
    text = data.decode('utf-8').replace('\r\n', '\n')
    if text.endswith('\n'):
        text = text[:-1]
    return text.split('\n')


def changes(before: list[str], after: list[str]) -> list[dict]:
    matcher = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
    return [
        {'before_start': start, 'removed': before[start:end], 'added': after[new_start:new_end]}
        for operation, start, end, new_start, new_end in matcher.get_opcodes()
        if operation != 'equal'
    ]


def load_contract(root: Path, case_id: str) -> dict:
    release = json.loads((root / 'benchmark/release.json').read_text())
    task = next(row for row in release['tasks'] if row['task'] == TASK)
    index = artifacts.safe_path(root, task['path']) / 'cases.jsonl'
    if artifacts.digest(index) != task['case_index_sha256']:
        raise ValueError('Task case-index integrity mismatch')
    row = next((row for row in artifacts.read_rows(index) if row['case_id'] == case_id), None)
    if row is None:
        raise ValueError('Unknown Task 3.2a case')
    payload_path = artifacts.safe_path(root, row['payload_manifest'])
    payload = json.loads(payload_path.read_text())
    if payload['case_id'] != case_id or payload['task_id'] != TASK:
        raise ValueError('Case payload identity mismatch')
    files = {entry['name']: entry for entry in payload['files']}
    if len(files) != len(payload['files']):
        raise ValueError('Duplicate case file names')
    references = {}
    for name, entry in files.items():
        for prefix in REFERENCE_PREFIXES:
            if name.startswith(prefix):
                relative = name[len(prefix):]
                artifacts.safe_path(root, relative)
                if relative in references:
                    raise ValueError('Ambiguous retained reference: ' + relative)
                references[relative] = entry
    pairs = []
    for relative, reference in sorted(references.items()):
        before = files.get('private/before/' + relative)
        public_before = files.get('public/workspace/' + relative)
        if before is None:
            before = public_before
        if before is None:
            raise ValueError('Missing retained original: ' + relative)
        original_data = artifacts.verify_asset(root, before).read_bytes()
        if public_before is not None:
            public_data = artifacts.verify_asset(root, public_before).read_bytes()
            if public_data != original_data:
                raise ValueError('Agent input differs from retained original: ' + relative)
        reference_data = artifacts.verify_asset(root, reference).read_bytes()
        original_lines, reference_lines = lines(original_data), lines(reference_data)
        expected = changes(original_lines, reference_lines)
        pairs.append({
            'path': relative,
            'before': original_lines,
            'reference': reference_lines,
            'before_asset': before,
            'reference_asset': reference,
            'expected_changes': expected,
        })
    if not pairs or not any(pair['expected_changes'] for pair in pairs):
        raise ValueError('No retained reference edit to score')
    return {
        'case_id': case_id,
        'protocol': PROTOCOL,
        'payload_manifest': row['payload_manifest'],
        'payload_sha256': artifacts.digest(payload_path),
        'pairs': pairs,
    }


def evaluate(contract: dict, submission: Path) -> dict:
    submission = submission.resolve()
    if not submission.is_dir():
        raise ValueError('Submission must be the project source directory')
    results = []
    for pair in contract['pairs']:
        source = artifacts.safe_path(submission, pair['path'])
        if not source.is_file():
            matched, reason = False, 'missing_submission_file'
            actual_hash = None
        else:
            actual = changes(pair['before'], lines(source.read_bytes()))
            matched = actual == pair['expected_changes']
            reason = 'reference_diff_matches' if matched else 'reference_diff_mismatch'
            actual_hash = artifacts.digest(source)
        results.append({
            'path': pair['path'],
            'matched': matched,
            'reason': reason,
            'submission_sha256': actual_hash,
            'before_sha256': pair['before_asset']['sha256'],
            'reference_sha256': pair['reference_asset']['sha256'],
            'expected_hunks': len(pair['expected_changes']),
        })
    passed = all(row['matched'] for row in results)
    return {
        'schema': 'rtl_benchls.issue_edit_match.v1',
        'protocol': PROTOCOL,
        'task_id': TASK,
        'case_id': contract['case_id'],
        'payload_manifest': contract['payload_manifest'],
        'payload_sha256': contract['payload_sha256'],
        'requested_edit_match': passed,
        'edit_match_score': int(passed),
        'behavior_preservation': 'not_checked',
        'benchmark_score': None,
        'files': results,
    }


def check(root: Path) -> dict:
    release = json.loads((root / 'benchmark/release.json').read_text())
    task = next(row for row in release['tasks'] if row['task'] == TASK)
    rows = artifacts.read_rows(artifacts.safe_path(root, task['path']) / 'cases.jsonl')
    if len(rows) != task['frozen_cases'] or len({row['case_id'] for row in rows}) != len(rows):
        raise ValueError('Task 3.2a inventory mismatch')
    contracts = [load_contract(root, row['case_id']) for row in rows]
    return {
        'protocol': PROTOCOL,
        'checked_cases': len(contracts),
        'changed_files': sum(bool(pair['expected_changes']) for contract in contracts for pair in contract['pairs']),
        'behavior_preservation': 'not_checked',
        'full_task_qualification': False,
    }


def _registered_configured_issue_runtime(package_path, fallback):
    """Load the exact qualified case scorer after normal registry/integrity checks."""
    package = fallback.load_package(package_path)
    if 'defined_output_preservation' not in package:
        return fallback
    reviewed = {
        '3.2a-00008': ('issue.lowRISC_ibex_969_30',
                        '00e49d5e87e8f1483e088b7677095b043971f70549784427dbf3abd3b768b323'),
        '3.2a-00004': ('issue.lowRISC_ibex_2269_2268',
                        '873172aff97d564397bef42ef535f27950c74355c73e33d5ae6fe77b56e98a13'),
    }
    if (package.get('task_id') != '3.2a'
            or (package.get('case_id'), artifacts.digest(package_path)) !=
            reviewed.get(package.get('browser_id'))):
        raise ValueError('Configured issue scorer has no exact reviewed registration')
    scorer = artifacts.safe_path(package_path.parent, 'issue_preservation.py')
    if (artifacts.digest(scorer) != '9436e700844641e94de4639aa2aa042061262868282bbcea0f027e4a255b39f3'
            or package['files']['issue_preservation.py']['sha256'] != '9436e700844641e94de4639aa2aa042061262868282bbcea0f027e4a255b39f3'):
        raise ValueError('Registered configured issue scorer bytes differ')
    import importlib.util
    specification = importlib.util.spec_from_file_location(
        '_registered_issue_scorer_' + artifacts.digest(scorer), scorer)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    module.load_package(package_path)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('check')
    scoring = commands.add_parser('evaluate')
    scoring.add_argument('--case', required=True)
    scoring.add_argument('--submission', type=Path, required=True)
    scoring.add_argument('--output', type=Path, required=True)
    import issue_preservation
    issue_preservation.add_tool_arguments(scoring, required=False)
    args = parser.parse_args()
    try:
        if args.action == 'check':
            result = check(ROOT)
            exit_code = 0
        else:
            output = args.output.resolve()
            if output.exists() or output.is_relative_to(ROOT.resolve()):
                raise ValueError('Use a fresh output directory outside the benchmark checkout')
            if output.is_relative_to(args.submission.resolve()):
                raise ValueError('Keep scoring results outside the submitted project')
            if args.backend:
                package_path = issue_preservation.registered_package(ROOT, args.case)
                evaluator = _registered_configured_issue_runtime(package_path, issue_preservation)
                result = evaluator.evaluate_package(
                    package_path, args.submission, args.backend, output,
                    **issue_preservation.tool_options(args))
                exit_code = 2 if result['benchmark_score'] is None else 0 if result['benchmark_score'] else 1
            else:
                result = evaluate(load_contract(ROOT, args.case), args.submission)
                output.mkdir(parents=True)
                (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
                exit_code = 0 if result['requested_edit_match'] else 1
        print(json.dumps(result, indent=2))
        return exit_code
    except (OSError, ValueError, KeyError, StopIteration) as error:
        parser.exit(2, f'Issue-edit evaluation held: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
