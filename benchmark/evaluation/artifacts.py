#!/usr/bin/env python3
"""Validate evaluator families and stage a qualified formal evaluation workspace."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
FAMILIES = ('testbench', 'formal')
LEGACY_EVENT_RUNNERS = {
    '46a0c8eef8203c906c731bfd13026247cc3bde22b46bd907a6ec4996113f71e0',
    '05d84ad80a31f78d118b45f01da1b57f477add82e3e1913a36c43fe6de696ee6',
    '3c841c2e6d612c1d28d27f7c310d3a10b28ed39e3f3549f7f22435b1f94cb143',
    '831d9c2458ad275f28d4eedaf56e89e42d513b7accb1f4472ce1e5af9b9d2bd4',
    'ca693e0354afab2ba1917f5edc6a37c4f75f7c09bcdf0e309ad5de958679cf4d',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_path(root, relative):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts:
        raise ValueError(f'Unsafe artifact path: {relative}')
    full = (root / path).resolve()
    if not full.is_relative_to(root.resolve()):
        raise ValueError(f'Artifact escapes the checkout: {relative}')
    return full


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def verify_asset(root, entry, checked=None):
    path = safe_path(root, entry['asset'])
    if checked is not None and path in checked:
        actual = checked[path]
    else:
        actual = (path.stat().st_size, digest(path))
        if checked is not None:
            checked[path] = actual
    if actual != (entry['size'], entry['sha256']):
        raise ValueError(f'Artifact integrity mismatch: {entry["asset"]}')
    return path


def module_registration_index(root):
    path = root / 'benchmark/evaluation/module_formal/cases.jsonl'
    rows = read_rows(path) if path.is_file() else []
    index = {row['case_id']: row for row in rows}
    if len(index) != len(rows):
        raise ValueError('Duplicate module package registration')
    return index


def load_package(root, relative, checked=None, *, module_registrations=None):
    path = safe_path(root, relative)
    expected_hash = path.parent.name if path.name == 'package.json' else path.stem
    if digest(path) != expected_hash:
        raise ValueError(f'Package hash mismatch: {relative}')
    package = json.loads(path.read_text())
    if package.get('schema') == 'rtl_benchls.functional_issue_package.v1':
        import functional_issue
        package = functional_issue.load_package(path, expected_hash, root)
        if functional_issue.registered_package(root, package['case_id']) != path:
            raise ValueError('Functional package differs from its registered case binding')
        return package
    if package.get('schema') == 'rtl_benchls.module_formal_package.v1':
        import module_formal
        package = module_formal.load_package(path, expected_hash)
        if module_formal.registered_package(root, package['case_id'], registrations=module_registrations) != path:
            raise ValueError('Module package differs from its registered case binding')
        return package
    if package.get('schema') == 'rtl_benchls.issue_preservation_package.v1':
        import issue_preservation
        package = issue_preservation.load_package(path, expected_hash)
        if package['control_evidence']['both_tools_control_pairs_verified'] is not True:
            raise ValueError('Issue evaluation requires both native control pairs')
        return package
    if set(package['backends']) != {'open_source', 'commercial'}:
        raise ValueError('Both evaluation backends are required')
    for kind in ('positive', 'negative'):
        control = package['controls'][kind]
        if control['verification']['both_tools_verified'] is not True:
            raise ValueError('Both native control verdicts are required')
        verify_asset(root, control['golden'], checked)
        verify_asset(root, control['revised'], checked)
    for backend in package['backends'].values():
        if not backend['files'] or not backend['commands']:
            raise ValueError('Evaluation files and commands are required')
        for name, entry in backend['files'].items():
            safe_path(root, name)
            verify_asset(root, entry, checked)
        for paths in backend['rtl_paths'].values():
            for name in paths:
                safe_path(root, name)
    if package.get('mode') == 'pcie_dma_read_event':
        if set(package['runtime_modes']) != {'1.2', '1.4'}:
            raise ValueError('The PCIe DMA read package requires both active project modes')
        for mode in package['runtime_modes'].values():
            if set(mode['files']) != set(package['backends']) or set(mode['controls']) != {'positive', 'negative'}:
                raise ValueError('A PCIe DMA read mode lacks its source or evaluation files')
            for control in mode['controls'].values():
                for side in ('golden', 'revised'):
                    verify_asset(root, control[side], checked)
            for backend in mode['files'].values():
                for name, entry in backend.items():
                    safe_path(root, name)
                    verify_asset(root, entry, checked)
    return package


def validate(root, require_complete=False):
    release = json.loads((root / 'benchmark/release.json').read_text())
    expected = {}
    for task in release['tasks']:
        for row in read_rows(safe_path(root, task['path']) / 'cases.jsonl'):
            expected[(row['task_id'], row['case_id'])] = row['payload_manifest']
    seen = set()
    counts = Counter()
    missing = []
    checked = {}
    packages = {}
    module_registrations = module_registration_index(root)
    for family in FAMILIES:
        path = root / 'benchmark/evaluation' / family / 'cases.jsonl'
        for row in read_rows(path):
            identity = (row['task_id'], row['case_id'])
            if identity in seen or identity not in expected:
                raise ValueError(f'Duplicate or unknown case identity: {identity}')
            if row['family'] != family or row['payload_manifest'] != expected[identity]:
                raise ValueError('Family row does not match the task index')
            seen.add(identity)
            counts[family] += 1
            if family == 'formal':
                if row['oracle_status'] not in ('known', 'unresolved'):
                    raise ValueError('Formal oracle status is invalid')
                if row['oracle_status'] == 'unresolved':
                    counts['oracle_unresolved'] += 1
                descriptor = json.loads(safe_path(root, row['evaluation_manifest']).read_text())
                if (descriptor['task_id'], descriptor['case_id']) != identity:
                    raise ValueError('Evaluation manifest identity mismatch')
                if descriptor['oracle_status'] != row['oracle_status'] or descriptor['payload_manifest'] != row['payload_manifest']:
                    raise ValueError('Evaluation manifest status or payload mismatch')
                if descriptor['dual_tool_required'] is not True:
                    raise ValueError('Formal case lacks dual-tool requirement')
                relative = descriptor['package']
                if relative:
                    if row['oracle_status'] == 'unresolved':
                        raise ValueError('Unresolved oracle cannot claim a complete evaluation package')
                    if descriptor['both_controls_verified'] is not True:
                        raise ValueError('An unqualified route is presented as a complete package')
                    if relative not in packages:
                        packages[relative] = load_package(root, relative, checked, module_registrations=module_registrations)
                    counts['formal_dual_packages'] += 1
                else:
                    counts['formal_incomplete'] += 1
                    missing.append({'task_id': row['task_id'], 'case_id': row['case_id'],
                                    'missing': descriptor['missing']})
                if row['dual_package_available'] != bool(relative):
                    raise ValueError('Stale package availability flag')
    if seen != set(expected) or len(seen) != release['paper_aligned_frozen_cases']:
        raise ValueError('Evaluation families do not partition all released cases')
    summary = json.loads((root / 'benchmark/evaluation/summary.json').read_text())
    if summary['families'] != {name: counts[name] for name in FAMILIES}:
        raise ValueError('Stale family counts')
    unresolved_rows = read_rows(root / 'benchmark/evaluation/formal/oracle_unresolved.jsonl')
    expected_unresolved = {
        (row['task_id'], row['case_id'])
        for row in read_rows(root / 'benchmark/evaluation/formal/cases.jsonl')
        if row['oracle_status'] == 'unresolved'
    }
    actual_unresolved = [(row['task_id'], row['case_id']) for row in unresolved_rows]
    if len(actual_unresolved) != len(set(actual_unresolved)) or set(actual_unresolved) != expected_unresolved:
        raise ValueError('Oracle-gap view is not the unresolved subset of formal cases')
    complete = not counts['formal_incomplete'] and not counts['oracle_unresolved']
    if summary['complete_dual_formal_coverage'] != complete:
        raise ValueError('Stale completion status')
    if summary['formal_artifacts'].get('dual_packages', 0) != counts['formal_dual_packages']:
        raise ValueError('Stale artifact count')
    if summary['formal_artifacts'].get('incomplete', 0) != counts['formal_incomplete']:
        raise ValueError('Stale incomplete-artifact count')
    if summary['unique_dual_packages'] != len(packages):
        raise ValueError('Stale unique-package count')
    if summary['formal_artifacts'].get('oracle_unresolved', 0) != counts['oracle_unresolved']:
        raise ValueError('Stale unresolved-oracle count')
    return {
        'valid_inventory': True, 'total': len(seen), 'counts': dict(counts),
        'unique_dual_packages': len(packages), 'checked_artifacts': len(checked),
        'complete_dual_formal_coverage': complete,
        'required_gate_passed': complete if require_complete else True,
        'missing_formal_artifacts': missing,
    }


def stage(root, task_id, case_id, backend_name, control, output, submission=None):
    rows = read_rows(root / 'benchmark/evaluation/formal/cases.jsonl')
    row = next((row for row in rows if (row['task_id'], row['case_id']) == (task_id, case_id)), None)
    if row is None:
        raise ValueError('Case is not in the known formal family')
    descriptor = json.loads(safe_path(root, row['evaluation_manifest']).read_text())
    if not descriptor['package']:
        raise ValueError('Dual evaluation package is incomplete: ' + ', '.join(descriptor['missing']))
    return stage_package(root, descriptor['package'], backend_name, control, output,
                         submission, {'task_id': task_id, 'case_id': case_id})


def stage_package(root, package_path, backend_name, control, output, submission=None,
                  identity=None):
    """Stage a qualified module package, also usable by project testpoints."""
    if backend_name not in ('open_source', 'commercial'):
        raise ValueError('Unknown verification tool route')
    if control not in ('positive', 'negative', 'submission'):
        raise ValueError('Unknown evaluation control')
    package = load_package(root, package_path)
    if package.get('schema') == 'rtl_benchls.functional_issue_package.v1':
        import functional_issue
        return functional_issue.stage_package(root, package_path, backend_name, control,
                                              output, submission, identity)
    if package.get('schema') == 'rtl_benchls.module_formal_package.v1':
        import module_formal
        return module_formal.stage_package(root, package_path, backend_name, control,
                                          output, submission, identity)
    if package.get('schema') == 'rtl_benchls.issue_preservation_package.v1':
        import issue_preservation
        return issue_preservation.stage_package(root, package_path, backend_name, control,
                                                output, submission, identity)
    if control == 'submission' and (submission is None or not submission.is_file()):
        raise ValueError('A candidate RTL file is required for submission evaluation')
    # Validate everything before making the requested new workspace.
    if output.exists():
        raise ValueError('Use a new output directory to preserve existing evidence')
    backend = package['backends'][backend_name]
    controls = package['controls']
    files = backend['files']
    if package.get('mode') == 'pcie_dma_read_event':
        mode = package['runtime_modes'][(identity or {}).get('task_id')]
        controls = mode['controls']
        files = {**files, **mode['files'][backend_name]}
    selected = controls['negative' if control == 'negative' else 'positive']
    contents = {}
    for name, entry in files.items():
        contents[name] = verify_asset(root, entry).read_bytes()
    for side, names in backend['rtl_paths'].items():
        data = (submission.read_bytes() if control == 'submission' and side == 'revised'
                else verify_asset(root, selected[side]).read_bytes())
        for name in names:
            contents[name] = data
    commands = backend['commands']
    adapter = {}
    runner = 'run_aes_mixcolumns_project.py'
    if backend_name == 'commercial' and files.get(runner, {}).get('sha256') in LEGACY_EVENT_RUNNERS:
        # Preserve the calibrated frontend and its native inputs. These historical
        # commands checked the process exit but did not check the property verdict.
        if (len(commands) != 1 or commands[0][:2] != ['python3', runner]
                or commands[0][-1] != '--commercial'):
            raise ValueError('Unexpected historical project event command')
        helper = Path(__file__).with_name('verify_prepared_project_event.py')
        parser_hash = '7e566033f0309cab6a2a2b936a46eb8940ba2e30f5817556942a095668cb7c2c'
        parser = safe_path(root, f'benchmark/evaluation/assets/{parser_hash}.txt')
        for name, path, expected in (
                (helper.name, helper, 'd931d42c501798a36282386a7838d3942065e56a40320c56cb822615ea7a4737'),
                ('verified_project_event.py', parser, parser_hash)):
            data = path.read_bytes()
            if name in contents or hashlib.sha256(data).hexdigest() != expected:
                raise ValueError('Commercial event adapter integrity mismatch')
            contents[name] = data
            adapter[name] = expected
        commands = [['python3', helper.name, *commands[0][2:]]]
    output.mkdir(parents=True)
    for name, data in contents.items():
        path = safe_path(output, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    configuration = {**(identity or {}), 'backend': backend_name,
                     'tool': backend['tool'], 'control': control, 'top': package['top'],
                     'contract': package['contract'], 'commands': commands,
                     'package_sha256': Path(package_path).stem}
    if adapter:
        configuration['commercial_verdict_adapter'] = adapter
    (output / 'evaluation.json').write_text(json.dumps(configuration, indent=2) + '\n')
    return configuration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    check = commands.add_parser('check')
    check.add_argument('--require-complete', action='store_true')
    check.add_argument('--report', type=Path)
    materialize = commands.add_parser('stage')
    materialize.add_argument('--task', required=True)
    materialize.add_argument('--case', '--case-id', dest='case_id', required=True)
    materialize.add_argument('--backend', choices=('open_source', 'commercial'), required=True)
    materialize.add_argument('--control', choices=('positive', 'negative', 'submission'), required=True)
    materialize.add_argument('--submission', type=Path)
    materialize.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not sys.flags.no_user_site and (args.action == 'check' or args.task == '3.2a'):
        # The retained source-context adapter checks the interpreter at startup.
        return subprocess.call([sys.executable, '-s', '-B', str(Path(__file__).resolve()), *sys.argv[1:]])
    try:
        if args.action == 'check':
            result = validate(ROOT, args.require_complete)
            if args.report:
                args.report.parent.mkdir(parents=True, exist_ok=True)
                args.report.write_text(json.dumps(result, indent=2) + '\n')
            displayed = {key: value for key, value in result.items() if key != 'missing_formal_artifacts'}
            print(json.dumps(displayed, indent=2))
            return 0 if result['required_gate_passed'] else 1
        result = stage(ROOT, args.task, args.case_id, args.backend, args.control, args.output, args.submission)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f'Evaluation artifact check failed: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
