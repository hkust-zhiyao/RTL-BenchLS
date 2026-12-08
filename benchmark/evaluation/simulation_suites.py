#!/usr/bin/env python3
"""Stage and run versioned additional project-generation behavior checks."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import artifacts


ROOT = Path(__file__).resolve().parents[2]
INDEX = 'benchmark/evaluation/project-generation/simulation-suites.jsonl'
SHARED_INDEX = 'benchmark/evaluation/project-generation/shared-simulation-suites.jsonl'
ROUNDTRIP_INDEX = 'benchmark/evaluation/project-generation/roundtrip-fixed-simulation-suites.jsonl'


def validate(root, shared=False, fixed_roundtrip=False):
    if shared and fixed_roundtrip:
        raise ValueError('Choose one project suite scope')
    index = ROUNDTRIP_INDEX if fixed_roundtrip else SHARED_INDEX if shared else INDEX
    fixed = shared or fixed_roundtrip
    rows = artifacts.read_rows(root / index)
    seen = set()
    total = 0
    pairs = {}
    for row in rows:
        identity = row['task_id'], row['case_id']
        registration = (*identity, row['version']) if fixed else identity
        tasks = ('1.4',) if fixed_roundtrip else ('1.2', '1.4')
        if row['task_id'] not in tasks or registration in seen:
            raise ValueError('Duplicate or unsupported simulation suite identity')
        seen.add(registration)
        manifest = json.loads(artifacts.safe_path(root, row['payload_manifest']).read_text())
        if (manifest['task_id'], manifest['case_id']) != identity:
            raise ValueError('Simulation suite case identity differs from its parent')
        if artifacts.digest(root / row['payload_manifest']) != row['payload_sha256']:
            raise ValueError('Simulation suite parent changed')
        for name, entry in row['files'].items():
            artifacts.safe_path(root, name)
            artifacts.verify_asset(root, entry)
        for entry in row['reference_files']:
            artifacts.safe_path(root, entry['relative'])
            artifacts.verify_asset(root, entry)
            if not any(source['sha256'] == entry['sha256']
                       and source['name'].endswith('/' + entry['relative'])
                       for source in manifest['files']):
                raise ValueError('Simulation reference is outside its frozen parent')
        if fixed:
            point_ids = set(fixed_point_ids(root, row, fixed_roundtrip))
            contracts = row.get('fixed_selection_contract_sha256', {})
            if fixed_roundtrip and (point_ids != set(contracts)
                                    or any(not re.fullmatch(r'[a-f0-9]{64}', value) for value in contracts.values())
                                    or any(not re.fullmatch(r'roundtrip-\d{5}/bench/.+', point) for point in point_ids)):
                raise ValueError('Invalid fixed Round-trip whole-bench identity')
            for point_id in point_ids:
                pair = pairs.setdefault(point_id, {})
                if row['task_id'] in pair:
                    raise ValueError('Duplicate mode for a shared whole bench')
                pair[row['task_id']] = row
        else:
            suite = read_suite(root, row, 'suite/suite.json')
            if len(suite['points']) != row['points'] or len({p['id'] for p in suite['points']}) != row['points']:
                raise ValueError('Invalid independent behavior point count')
        total += row['points']
    result = {'simulation_suites': len(rows), 'additional_behavior_points': total,
              'historical_denominators_changed': False}
    if shared:
        for pair in pairs.values():
            obligation = ('files', 'configuration', 'version', 'evaluator', 'native_to_point',
                          'qualification_sha256', 'fixed_selection_contract_sha256', 'native_driver')
            if set(pair) != {'1.2', '1.4'} or any(pair['1.2'].get(key) != pair['1.4'].get(key) for key in obligation):
                raise ValueError('Direct and Round-trip must bind the same whole-bench evaluator and configuration')
            if 'native_to_point' in pair['1.4']:
                contract = read_suite(root, pair['1.4'], 'case/public/output_contract.json')
                donor = contract.get('original_support_donor')
                if donor and donor != {key: pair['1.2'][key] for key in ('payload_manifest', 'payload_sha256')}:
                    raise ValueError('Restored support must come from the actual paired Direct manifest')
        result['shared_whole_bench_points'] = len(pairs)
    if fixed_roundtrip:
        result['roundtrip_only_whole_bench_points'] = len(pairs)
    return result


def read_suite(root, row, name):
    return json.loads(artifacts.verify_asset(root, row['files'][name]).read_text())


def declared_project_bench_timeout(scoring):
    limits = [point['timeout_seconds'] for point in scoring['points']]
    if not limits or any(type(limit) is not int or limit <= 0 for limit in limits):
        raise ValueError('Each project bench must declare a positive simulation timeout')
    # The portable Icarus evaluator has one project compile and one compile per bench.
    return max(60, 10 + 20 * (1 + len(limits)) + sum(limits))


def declared_native_bench_timeout(adapter):
    driver_timeout = adapter.get('timeout_seconds', 600)
    if type(driver_timeout) is not int or driver_timeout <= 0:
        raise ValueError('The native driver must declare a positive deadline')
    # The native adapter separately bounds compilation and optional conversion.
    return driver_timeout + 70 + (60 if adapter.get('sv2v') else 0)


def shared_point_ids(root, row):
    return fixed_point_ids(root, row, False)


def paired_original_sources(root, donor, host_case):
    path = artifacts.safe_path(root, donor['payload_manifest'])
    if artifacts.digest(path) != donor['payload_sha256']:
        raise ValueError('Shared evaluator original support manifest changed')
    manifest = json.loads(path.read_text())
    if manifest['task_id'] != '1.2':
        raise ValueError('Restored original support must use a Direct manifest')
    entries = {entry['name']: entry for entry in manifest['files']}
    direct_case = json.loads(artifacts.verify_asset(root, entries['case.json']).read_text())
    source_keys = ('origin', 'revision')
    if any(not direct_case['source'].get(key) or direct_case['source'][key] != host_case['source'].get(key)
           for key in source_keys):
        raise ValueError('Restored support must match the original repository and revision')
    prefix = 'private/original_reference/'
    return {name.removeprefix(prefix): entry['sha256']
            for name, entry in entries.items() if name.startswith(prefix)}


def owned_project_files(root, row, contract, required, fixed_roundtrip):
    mode_support = contract['mode_fixed_support']
    if (fixed_roundtrip or not row.get('native_driver') or set(mode_support) != {'1.2', '1.4'}
            or any(not isinstance(paths, list) or len(set(paths)) != len(paths)
                   or not set(paths) <= required for paths in mode_support.values())):
        raise ValueError('Invalid source ownership in a shared native bench')
    manifest = json.loads(artifacts.safe_path(root, row['payload_manifest']).read_text())
    files = {entry['name']: entry for entry in manifest['files']}
    mode = row['task_id']
    frozen = 'public/output_contract.json' if mode == '1.2' else 'case.json'
    parent_contract = json.loads(artifacts.verify_asset(root, files[frozen]).read_text())
    owned = ({item['path'] for item in parent_contract['required_files']}
             if mode == '1.2' else set(parent_contract['source_closure']))
    support = set(mode_support[mode])
    if support & owned or required - support != owned:
        raise ValueError('Shared evaluator changes frozen candidate ownership')
    if mode == '1.2' and not support <= set(parent_contract.get('fixed_support_files', [])):
        raise ValueError('A supplied Direct dependency must be fixed in the parent contract')
    adapter = read_suite(root, row, 'case/private/direct_adapter.json')
    staged = Path('case') / adapter['upstream_case'] / 'payload/source'
    donor = contract.get('original_support_donor')
    original = paired_original_sources(root, donor, parent_contract) if mode == '1.4' and donor else {}
    for relative in support:
        entry = row['files'].get(str(staged / relative))
        if entry is None:
            raise ValueError('Shared evaluator fixed support was not staged')
        if mode == '1.2':
            pins = {item['sha256'] for name, item in files.items()
                    if name.endswith('/payload/source/' + relative)}
        else:
            parent_source = files.get('payload/source/' + relative)
            pins = {parent_source['sha256'] if parent_source else original.get(relative)}
        if entry['sha256'] not in pins:
            raise ValueError('Shared evaluator fixed support differs from its frozen parent')
    return owned


def fixed_point_ids(root, row, fixed_roundtrip):
    schema = 'rtl_benchls.roundtrip_fixed_behavior_suite.v1' if fixed_roundtrip else 'rtl_benchls.shared_behavior_suite.v1'
    if row['schema'] != schema:
        raise ValueError('Invalid fixed project behavior suite schema')
    reference = {entry['relative'] for entry in row['reference_files']}
    if 'native_to_point' in row:
        mapping = row['native_to_point']
        scoring = read_suite(root, row, 'case/private/scoring.json')
        contract = read_suite(root, row, 'case/public/output_contract.json')
        required = {entry['path'] for entry in contract['required_files']}
        owned = (owned_project_files(root, row, contract, required, fixed_roundtrip)
                 if 'mode_fixed_support' in contract else required)
        if (not mapping or len(mapping) != row['points'] or len(set(mapping.values())) != row['points']
                or sorted(p['id'] for p in scoring['points']) != sorted(mapping)
                or owned != reference or row['evaluator'] not in row['files']
                or bool(row.get('native_driver')) != ('case/private/direct_adapter.json' in row['files'])):
            raise ValueError('Invalid registered project bench contract')
        read_suite(root, row, 'toolchain.json')
        timeout = row['configuration'].get('evaluator_timeout_seconds')
        result_file = row['configuration'].get('native_result_file')
        if result_file is not None:
            if (not row.get('native_driver') or not re.fullmatch(r'[A-Za-z0-9_.-]+\.json', result_file)
                    or result_file != read_suite(root, row, 'case/private/direct_adapter.json')['result_file']):
                raise ValueError('The suite raw score path differs from its retained native driver')
        if timeout is not None:
            if row.get('native_driver'):
                expected = declared_native_bench_timeout(read_suite(root, row, 'case/private/direct_adapter.json'))
            else:
                expected = declared_project_bench_timeout(scoring)
            if type(timeout) is not int or timeout != expected:
                raise ValueError('The shared suite timeout must match its retained bench limits')
        return mapping.values()
    suite = read_suite(root, row, 'suite/suite.json')
    if (row['points'] != 1 or not suite['points']
            or sorted(p['id'] for p in suite['points']) != row['required_diagnostics']
            or len(set(row['required_diagnostics'])) != len(suite['points'])
            or suite['configuration'] != row['configuration']
            or set(suite['rtl_files']) != reference):
        raise ValueError('Invalid shared whole-bench contract')
    return [row['point_id']]


def stage(root, row, output):
    if output.exists():
        raise ValueError('Use a fresh output directory')
    contents = {name: artifacts.verify_asset(root, entry).read_bytes()
                for name, entry in row['files'].items()}
    output.mkdir(parents=True)
    for name, data in contents.items():
        target = artifacts.safe_path(output, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    result = {'task_id': row['task_id'], 'case_id': row['case_id'],
              'version': row['version'], 'points': row['points']}
    if 'point_id' in row:
        result['point_id'] = row['point_id']
    return result


def shared_score(row, raw):
    diagnostics = raw['points']
    if sorted(point['id'] for point in diagnostics) != row['required_diagnostics']:
        raise ValueError('Shared evaluator returned a different diagnostic set')
    held = any('hold' in point or point.get('returncode') in (None, 124) for point in diagnostics)
    passed = not held and all(point['passed'] is True for point in diagnostics)
    return {'held_points': int(held), 'passed_points': int(passed),
            'score': None if held else float(passed)}


def native_held_points(raw, directory, result_file='result.json'):
    all_points = {point['id'] for point in raw['points']}
    if not raw['contract_pass']:
        return set()
    result = artifacts.safe_path(directory / 'native', result_file)
    if raw.get('errors') or raw.get('runner_returncode') != 0 or not result.is_file():
        return all_points
    native = json.loads(result.read_text())
    if ('points' not in native and 'testpoints' not in native and len(all_points) == 1
            and native.get('total_testpoints') == 1 and type(native.get('compile_pass')) is bool):
        return all_points if native.get('timeout') else set()
    points = native.get('testpoints', native.get('points', []))
    if points and all('testbench' in point and 'compile_returncode' in point for point in points):
        if len(points) != len(all_points) or {point['testbench'] for point in points} != all_points:
            raise ValueError('Native OpenCores evaluator returned a different bench set')
        return {point['testbench'] for point in points
                if point['compile_returncode'] in ('timeout', 124)
                or point.get('simulation_returncode') in (None, 'timeout', 124)
                and point['compile_returncode'] == 0}
    if len(points) != len(all_points) or {point['id'] for point in points} != all_points:
        raise ValueError('Native evaluator returned a different bench set')
    uart = result.parent / 'native_uart/result.json'
    if uart.is_file():
        return native_uart_held_points(result.parent, json.loads(uart.read_text()), all_points)
    return {point['id'] for point in points
            if point.get('timeout') or point.get('returncode') in ('timeout', 124)
            or (point.get('compile_valid') is False and point.get('returncode') == 0)
            or any(point.get(step, {}).get('returncode') in ('timeout', 124, 'launch_error')
                   for step in ('build', 'verilation'))
            or any(config.get('timeout') or config.get('simulation_returncode') == 124
                   or config.get('returncode') in ('timeout', 124, 'launch_error')
                   for config in point.get('configurations', []))}


def native_uart_held_points(directory, uart, all_points):
    bus = 'wishbone_uart'
    if {point['id'] for point in uart['testpoints']} | {bus} != all_points:
        raise ValueError('Wishbone UART evaluator returned a different nested bench set')
    if any(build.get('timeout') for build in uart['builds']):
        return all_points
    paths = [directory / f'bus_{step}.command.json' for step in ('compile', 'simulate')]
    held = {bus} if any(path.is_file() and json.loads(path.read_text())['returncode'] == 124 for path in paths) else set()
    held.update(point['id'] for point in uart['testpoints']
                if any(config.get('timeout') for config in point['configurations']))
    return held


def project_bench_score(row, raw, directory):
    native = row['native_to_point']
    if sorted(p['id'] for p in raw['points']) != sorted(native):
        raise ValueError('Shared evaluator returned a different bench set')
    receipts = [directory / 'project_compile.result.json']
    result_file = row['configuration'].get('native_result_file', 'result.json')
    native_holds = native_held_points(raw, directory, result_file) if row.get('native_driver') else set()
    results = []
    for point in raw['points']:
        folder = artifacts.safe_path(directory, point['id'])
        timed_out = any(path.is_file() and json.loads(path.read_text())['returncode'] == 124
                        for path in receipts + list(folder.glob('*.result.json')))
        sandbox_failed = any('bwrap:' in log.read_text(errors='replace')
                             for log in folder.glob('*.stderr.log'))
        held = timed_out or sandbox_failed or point['id'] in native_holds
        results.append({'id': native[point['id']], 'held': held,
                        'passed': point['passed'] and not held})
    held = sum(point['held'] for point in results)
    passed = sum(point['passed'] for point in results)
    return {'points_by_id': results, 'passed_points': passed, 'held_points': held,
            'score': None if held else passed / row['points']}


def project_bench_command(row, output, submission, prefix):
    if prefix is None:
        raise ValueError('This suite requires --toolchain-prefix for the qualified Icarus installation')
    prefix = prefix.resolve()
    hashes = json.loads((output / 'toolchain.json').read_text())
    for name, digest in hashes.items():
        path = artifacts.safe_path(prefix, name)
        if artifacts.digest(path) != digest:
            raise ValueError(f'Icarus dependency differs from qualification: {name}')
    command = [sys.executable, '-B', row['evaluator'], '--case', str(output / 'case'),
               '--submission', str(submission), '--output', str(output / 'score')]
    return command, {**os.environ, 'RTL_BENCHLS_IVERILOG_PREFIX': str(prefix),
                     'RTL_BENCHLS_PROJECT_TASK': row['task_id']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--shared', action='store_true', help='Use the versioned shared whole-bench suites')
    scope.add_argument('--fixed-roundtrip', action='store_true', help='Use the fixed Round-trip-only whole-bench suites')
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('check')
    for name in ('stage', 'evaluate'):
        command = commands.add_parser(name)
        command.add_argument('--task', choices=('1.2', '1.4'), required=True)
        command.add_argument('--case', required=True)
        command.add_argument('--version', help='Select a specific suite version for this case')
        command.add_argument('--output', type=Path, required=True)
        if name == 'evaluate':
            command.add_argument('--submission', type=Path, required=True)
            command.add_argument('--iverilog')
            command.add_argument('--vvp')
            command.add_argument('--toolchain-prefix', type=Path)
    args = parser.parse_args()
    try:
        validation = validate(ROOT, shared=args.shared, fixed_roundtrip=args.fixed_roundtrip)
        if args.action == 'check':
            print(json.dumps(validation, indent=2))
            return 0
        index = ROUNDTRIP_INDEX if args.fixed_roundtrip else SHARED_INDEX if args.shared else INDEX
        rows = [row for row in artifacts.read_rows(ROOT / index)
                if (row['task_id'], row['case_id']) == (args.task, args.case)
                and (args.version is None or row['version'] == args.version)]
        if not rows:
            raise ValueError('No packaged behavior suite for this case')
        if len(rows) > 1:
            raise ValueError('Specify --version. Available versions are ' + ', '.join(row['version'] for row in rows))
        row, = rows
        fixed = args.shared or args.fixed_roundtrip
        project_benches = fixed and 'native_to_point' in row
        output = args.output.resolve()
        result = stage(ROOT, row, output)
        if args.action == 'stage':
            if project_benches:
                result['environment'] = {'RTL_BENCHLS_IVERILOG_PREFIX': 'IVERILOG_INSTALLATION'}
                if row.get('native_driver'):
                    result['environment']['RTL_BENCHLS_PROJECT_TASK'] = row['task_id']
                result['command'] = ['python3', row['evaluator'], '--case', 'case',
                                     '--submission', 'PROJECT_ROOT', '--output', 'score']
            else:
                result['command'] = ['python3', 'evaluate_suite.py', '--suite', 'suite',
                                     '--submission', 'PROJECT_ROOT', '--output', 'score']
            print(json.dumps(result, indent=2))
            return 0
        submission = args.submission.resolve()
        environment = None
        if project_benches:
            command, environment = project_bench_command(row, output, submission, args.toolchain_prefix)
        else:
            command = [sys.executable, '-B', 'evaluate_suite.py', '--suite', str(output / 'suite'),
                       '--submission', str(submission), '--output', str(output / 'score')]
            for option in ('iverilog', 'vvp'):
                value = getattr(args, option)
                if value:
                    command += ['--' + option, value]
        (output / 'command.json').write_text(json.dumps(command, indent=2) + '\n')
        timeout = row['configuration'].get('evaluator_timeout_seconds', 60) if project_benches else 300
        try:
            completed = subprocess.run(command, cwd=output, env=environment, capture_output=True, text=True,
                                       timeout=timeout)
        except subprocess.TimeoutExpired as error:
            if not project_benches:
                raise
            (output / 'runner.log').write_bytes((error.stdout or b'') + (error.stderr or b''))
            points = [{'id': point_id, 'held': True, 'passed': False}
                      for point_id in row['native_to_point'].values()]
            result.update(points_by_id=points, passed_points=0, held_points=row['points'], score=None,
                          hold=f'Evaluation exceeded the {timeout}-second limit', historical_denominators_changed=False)
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(result, indent=2))
            return 1
        (output / 'runner.log').write_text(completed.stdout + completed.stderr)
        score = json.loads((output / 'score/score.json').read_text())
        if project_benches:
            result.update(project_bench_score(row, score, output / 'score'))
        elif fixed:
            result.update(shared_score(row, score))
        else:
            held = sum('hold' in point for point in score['points'])
            result.update(passed_points=score['passed_points'], held_points=held,
                          score=None if held else score['score'])
        result.update(historical_denominators_changed=False,
                      raw_score_sha256=artifacts.digest(output / 'score/score.json'))
        (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result, indent=2))
        if fixed:
            return 0 if result['passed_points'] == result['points'] and not result['held_points'] else 1
        return 0 if score['full_project_pass'] else 1
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(2, 'Simulation suite failed: ' + str(error) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
