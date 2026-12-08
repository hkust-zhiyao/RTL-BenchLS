#!/usr/bin/env python3
"""Stage and run registered Task 3.2b functional repair evaluations."""

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import artifacts
import functional_issue_runtime as runtime

SCHEMA = runtime.SCHEMA


def read(path):
    return json.loads(path.read_text())


def contract_fingerprint(package):
    contract = deepcopy(package)
    contract.pop('control_evidence', None)
    return hashlib.sha256(json.dumps(contract, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_issue_record(root, package_root, payload, package):
    entries = {item['name']: item for item in payload['files']}
    if package['contract']['proof_mode'] == runtime.RETAINED_MEMORY_MODE:
        retained = {
            'configuration/contract.json': 'private/formal_contract.json',
            'configuration/wrapper.sv': 'private/formal_reference/wrapper.sv',
            'reference/picorv32.v': 'private/formal_reference/picorv32.v',
            'original/picorv32.v': 'private/project_before/picorv32.v',
        }
        for name, entry in retained.items():
            if runtime.digest(runtime.safe(package_root, name)) != runtime.digest(artifacts.verify_asset(root, entries[entry])):
                raise ValueError('Retained repair scope differs from the original source or wrapper')
        record = read(artifacts.verify_asset(root, entries['case.json']))
        if (record['repository'], record['before_commit'], record['after_commit']) != (
                package['repository'], package['before_revision'], package['reference_revision']):
            raise ValueError('Retained repair revisions differ')
        source_scope = read(package_root / 'configuration/contract.json')['formal_contract']
        scope = package['contract']
        if (source_scope['mode'] != 'sec' or scope['parameters'] != source_scope['parameters']
                or scope['clock_constraints'] != [source_scope['clock']]
                or scope['reset_assumptions'] != [source_scope['reset_expression']]
                or scope['top'] != source_scope['top'] or source_scope['defines'] != ['SYNTHESIS']
                or source_scope['source_files'] != ['picorv32.v', 'wrapper.sv']):
            raise ValueError('Retained clock, reset, parameters or source closure differ')
        return
    entry = entries['imported_record.json']
    if entry != package['imported_record']:
        raise ValueError('Imported functional issue record differs')
    record = read(artifacts.verify_asset(root, entry))
    if (record['repository'], record['base_commit'], record['head_commit'], record['verilog_files']) != (
            package['repository'], package['before_revision'], package['reference_revision'],
            package['contract']['editable_paths']):
        raise ValueError('Functional target/revision scope differs from its retained issue')
    expected_patches = {item['filename']: item['patch'] for item in record['patches']
                        if item['filename'] in record['verilog_files']}
    if expected_patches != package['retained_target_patches']:
        raise ValueError('Functional reference patch differs from its frozen issue record')


def load_package(path, expected_sha256=None, root=None):
    root = Path(root or artifacts.ROOT).resolve(strict=True)
    path = Path(path).resolve(strict=True)
    package = runtime.load_package(path, expected_sha256)
    if not path.is_relative_to(root):
        raise ValueError('Registered functional package must be inside the benchmark')
    payload_path = artifacts.safe_path(root, package['payload_manifest'])
    inputs_path = artifacts.safe_path(root, package['input_manifest'])
    if (runtime.digest(payload_path) != package['payload_sha256']
            or runtime.digest(inputs_path) != package['input_manifest_sha256']):
        raise ValueError('Functional source binding differs from its frozen payload or agent inputs')
    payload, inputs = read(payload_path), read(inputs_path)
    for document in (payload, inputs):
        if (document['task_id'], document['case_id']) != ('3.2b', package['case_id']):
            raise ValueError('Functional source identity differs from its frozen inputs')
    if (payload['browser_id'] != package['browser_id']
            or inputs_path.stem != package['browser_id']
            or inputs['payload_manifest'] != package['payload_manifest']):
        raise ValueError('Functional input manifest differs from the retained case')
    if (inputs['payload_sha256'] != package['payload_sha256']
            or not inputs['source_context_complete'] or inputs['input_requires_runner_assembly']
            or inputs['protocol'] != 'direct'):
        raise ValueError('Functional repair requires complete direct project inputs')
    validate_issue_record(root, path.parent, payload, package)
    project = {entry['name'].removeprefix('public/project/'): entry for entry in inputs['files']
               if entry['name'].startswith('public/project/')}
    if package['project_files'] != {name: {'sha256': entry['sha256'], 'size': entry['size']}
                                     for name, entry in project.items()}:
        raise ValueError('Functional fixed project context differs from the supplied project')
    if not set(package['units']) <= set(package['original_files']):
        raise ValueError('Functional compilation units are absent from the original closure')
    generated = runtime.generated_source_hashes(package)
    for name in package['original_files']:
        original = runtime.safe(path.parent, 'original/' + name)
        expected = generated.get(name)
        if expected is None:
            expected = runtime.digest(artifacts.verify_asset(root, project[name]))
        if runtime.digest(original) != expected:
            raise ValueError('Functional dependency closure differs from the exact agent source')
    evidence = package['control_evidence']
    required = {backend + '_' + control for backend in ('open_source', 'commercial')
                for control in ('reference', 'equivalent', 'actual_before')}
    if (evidence.get('both_tools_control_pairs_verified') is not True
            or set(evidence.get('source_control_receipt_sha256', {})) != required
            or evidence.get('immutable_contract_sha256') != contract_fingerprint(package)
            or any(len(value) != 64 for value in evidence['source_control_receipt_sha256'].values())):
        raise ValueError('Functional package requires six bound actual-source controls')
    return package


def registered_package(root, case_id):
    root = Path(root).resolve(strict=True)
    registry = root / 'benchmark/evaluation/functional_issue/cases.jsonl'
    rows = artifacts.read_rows(registry) if registry.is_file() else []
    matches = [row for row in rows if row['case_id'] == case_id]
    if len(matches) != 1:
        raise ValueError('Require exactly one registered functional package for this case')
    row = matches[0]
    path = artifacts.safe_path(root, row['package'])
    package = load_package(path, row['package_sha256'], root)
    if (row['task_id'], row['browser_id'], package['case_id']) != ('3.2b', package['browser_id'], case_id):
        raise ValueError('Functional registry identity differs from the requested case')
    return path


def stage_package(root, relative, backend, control, output, submission=None, identity=None):
    root = Path(root).resolve(strict=True)
    if backend not in ('open_source', 'commercial') or control not in ('positive', 'negative', 'submission'):
        raise ValueError('Unknown functional evaluation route or control')
    path = artifacts.safe_path(root, relative)
    package = load_package(path, root=root)
    if (registered_package(root, package['case_id']) != path
            or (identity and identity != {'task_id': '3.2b', 'case_id': package['case_id']})):
        raise ValueError('Registered functional package identity differs from the request')
    output = Path(output).resolve()
    if output.exists() or output.is_relative_to(path.parent):
        raise ValueError('Use a fresh evaluation workspace outside the package')
    if control == 'submission':
        if submission is None:
            raise ValueError('Provide a repair patch or corrected project directory')
        submission = Path(submission)
        if submission.is_symlink() or not submission.exists():
            raise ValueError('Submission must exist and must not be symlinked')
        if output.is_relative_to(submission.resolve()):
            raise ValueError('Evaluation workspace must be outside the submission')
        if submission.is_dir() and any(item.is_symlink() for item in submission.rglob('*')):
            raise ValueError('Submitted project contains a symlink')
    output.mkdir(parents=True)
    evaluator = output / 'evaluator'
    for name in [*package['files'], 'package.json']:
        destination = runtime.safe(evaluator, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(runtime.safe(path.parent, name), destination)
    if control == 'submission':
        if submission.is_dir():
            shutil.copytree(submission, output / 'submission')
            selection = '--submission submission'
        else:
            shutil.copyfile(submission, output / 'submission.patch')
            selection = '--submission submission.patch'
    else:
        selection = '--control ' + control
    command = (f'python3 -B evaluator/functional_issue.py {selection} --backend {backend}'
               ' --output result --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"')
    proof_mode = package['contract']['proof_mode']
    if proof_mode == 'complete_event_transition':
        tool = 'Yosys complete-event transition SEC' if backend == 'open_source' else 'JasperGold event FPV'
    elif proof_mode == runtime.RETAINED_MEMORY_MODE:
        tool = 'Yosys intact memory graph' if backend == 'open_source' else 'JasperGold retained clock/reset SEC'
    elif proof_mode == runtime.I2C_FIFO_DEPTH_MODE:
        tool = 'Yosys retained SRAM geometry' if backend == 'open_source' else 'JasperGold SRAM geometry and address invariants'
    else:
        tool = 'Yosys/Slang complete-output SAT' if backend == 'open_source' else 'Conformal LEC'
    metadata = {'task_id': '3.2b', 'case_id': package['case_id'], 'backend': backend,
        'tool': tool,
        'control': control, 'top': package['top'], 'contract': package['contract'],
        'commands': [command], 'package_sha256': runtime.digest(path)}
    (output / 'evaluation.json').write_text(json.dumps(metadata, indent=2) + '\n')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('evaluate',))
    parser.add_argument('--case', required=True)
    parser.add_argument('--submission', type=Path, required=True)
    parser.add_argument('--backend', choices=('open_source', 'commercial'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    args, tools = parser.parse_known_args()
    try:
        path = registered_package(artifacts.ROOT, args.case)
        command = [sys.executable, '-B', str(path.parent / 'functional_issue.py'),
            '--submission', str(args.submission.resolve()), '--backend', args.backend,
            '--output', str(args.output.resolve()), *tools]
        return subprocess.run(command, check=False).returncode
    except (ValueError, OSError, KeyError) as error:
        parser.exit(2, 'Functional issue evaluation failed: ' + str(error) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
