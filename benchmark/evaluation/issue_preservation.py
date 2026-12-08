#!/usr/bin/env python3
"""Evaluate Task 3.2a edits and scoped hardware preservation from a portable package."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import artifacts
import issue_edits


SCHEMA = 'rtl_benchls.issue_preservation_package.v1'


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def load_package(path, expected_sha256=None):
    path = Path(path).resolve(strict=True)
    if expected_sha256 and artifacts.digest(path) != expected_sha256:
        raise ValueError('Issue preservation package hash differs from the registry')
    package = read_json(path)
    if package['schema'] != SCHEMA:
        raise ValueError('Unsupported issue preservation package')
    if package['case_id'] != package['edit_contract']['case_id']:
        raise ValueError('Package and edit contract identities differ')
    for name, entry in package['files'].items():
        file_path = artifacts.safe_path(path.parent, name)
        if (file_path.stat().st_size, artifacts.digest(file_path)) != (entry['size'], entry['sha256']):
            raise ValueError('Package file integrity mismatch: ' + name)
    for name in package['units']:
        if 'original/' + name not in package['files']:
            raise ValueError('Compilation unit is absent from the frozen closure')
    if 'configurations' in package and not package['configurations']:
        raise ValueError('Configuration coverage cannot be empty')
    for name, configuration in package.get('configurations', {}).items():
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
            raise ValueError('Unsafe configuration name')
        if not configuration.get('parameters'):
            raise ValueError('A retained configuration needs explicit parameter bindings')
    if 'event_preservation' in package:
        marker = package['event_preservation']
        if (marker.get('schema') != 'rtl_benchls.issue_event_preservation.v1'
                or marker.get('entrypoint') != 'issue_event_adapter.py'
                or marker.get('runtime_manifest') != 'event_runtime/runtime_manifest.json'
                or marker.get('driver') != 'event_runtime/issue_event_driver.py'
                or marker.get('proof_timeout_seconds') != 60 or package.get('configurations')
                or not all(name in package['files'] for name in (
                    'issue_event_adapter.py', 'event_runtime/runtime_manifest.json',
                    'event_runtime/runtime_guards.json', 'event_runtime/issue_event_driver.py'))):
            raise ValueError('Unsupported or incomplete issue event-preservation runtime')
    if 'hardware_preservation' in package:
        hardware_adapter(path.parent, package).validate(package, path.parent)
    if 'source_context_preservation' in package:
        source_context_adapter(path.parent, package).validate(package, path.parent)
    return package


def proof_implementation(package, package_root):
    if 'hardware_preservation' in package:
        adapter = hardware_adapter(package_root, package)
        adapter.validate(package, package_root)
        def prove(*args, **kwargs):
            return adapter.prove_configuration(*args, package_root=package_root, **kwargs)
        return prove
    if 'event_preservation' not in package:
        return prove_configuration
    entry = artifacts.safe_path(package_root, package['event_preservation']['entrypoint'])
    specification = importlib.util.spec_from_file_location('_issue_event_' + artifacts.digest(entry), entry)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)

    def prove(*args, **kwargs):
        return module.prove_configuration(*args, package_root=package_root, **kwargs)

    return prove


def registered_package(root, case_id):
    registry = root / 'benchmark/evaluation/issue_preservation/cases.jsonl'
    rows = artifacts.read_rows(registry) if registry.is_file() else []
    row = next((row for row in rows if row['case_id'] == case_id), None)
    if row is None:
        raise ValueError('No preservation package is registered for this case')
    path = artifacts.safe_path(root, row['package'])
    package = load_package(path, row['package_sha256'])
    contract = issue_edits.load_contract(root, case_id)
    if package['edit_contract'] != contract:
        raise ValueError('Preservation package differs from the current frozen edit contract')
    payload = read_json(artifacts.safe_path(root, contract['payload_manifest']))
    protocol_asset = next(entry for entry in payload['files'] if entry['name'] == 'public/contract.json')
    protocol = read_json(artifacts.verify_asset(root, protocol_asset))
    expected = protocol.get('configurations')
    if expected:
        actual = {name: configuration['parameters']
                  for name, configuration in package.get('configurations', {}).items()}
        if actual != expected:
            raise ValueError('Package configuration coverage differs from the frozen protocol')
    return path


def stage_package(root, relative, backend, control, output, submission=None, identity=None):
    """Stage a project submission through the common evaluator-workspace API."""
    path = artifacts.safe_path(root, relative)
    package = load_package(path)
    registered = registered_package(root, package['case_id'])
    if registered != path or (identity and identity != {'task_id': '3.2a', 'case_id': package['case_id']}):
        raise ValueError('Registered issue package identity differs from the requested evaluation')
    if output.exists():
        raise ValueError('Use a fresh evaluation workspace')
    if control == 'submission' and (submission is None or not submission.is_dir()):
        raise ValueError('Issue evaluation requires a submitted project directory')
    if control == 'submission' and 'source_context_preservation' in package:
        source_context_adapter(path.parent, package).validate_workspace(path.parent, submission)
    output.mkdir(parents=True)
    evaluator = output / 'evaluator'
    evaluator.mkdir()
    for name in [*package['files'], 'package.json']:
        destination = artifacts.safe_path(evaluator, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(artifacts.safe_path(path.parent, name), destination)
    if control == 'submission':
        (output / 'submission').mkdir()
        for name in package['original_files']:
            source = artifacts.safe_path(submission, name)
            if source.is_file():
                destination = artifacts.safe_path(output / 'submission', name)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
    selection = '--submission submission' if control == 'submission' else '--control ' + control
    command = f'python3 -B evaluator/issue_preservation.py {selection} --backend {backend} --output result'
    if backend == 'open_source' or 'event_preservation' in package or 'hardware_preservation' in package:
        command += ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"'
    if 'event_preservation' in package or package.get('hardware_preservation', {}).get('kind') == 'complete_event_transition':
        tool = 'Yosys complete-event transition SEC' if backend == 'open_source' else 'JasperGold event FPV'
    else:
        tool = 'Yosys/Slang combinational SAT' if backend == 'open_source' else 'Conformal LEC'
    if 'source_context_preservation' in package:
        tool = 'Source-context certificate with recorded Conformal controls' if backend == 'commercial' else 'Source-context certificate with independent Yosys controls'
    if 'hardware_preservation' in package:
        adapter_tools = getattr(hardware_adapter(path.parent, package), 'TOOLS', None)
        if adapter_tools is not None:
            if (not isinstance(adapter_tools, dict) or set(adapter_tools) != {'open_source', 'commercial'}
                    or not all(isinstance(name, str) and name.strip() for name in adapter_tools.values())):
                raise ValueError('The hardware adapter must identify its proof tool for each backend')
            tool = adapter_tools[backend]
    configuration = {
        'task_id': '3.2a', 'case_id': package['case_id'], 'backend': backend,
        'tool': tool,
        'control': control, 'top': package['top'], 'contract': package['scope'],
        'commands': [command], 'package_sha256': artifacts.digest(path),
    }
    write_json(output / 'evaluation.json', configuration)
    return configuration


def run_command(command, cwd, timeout, name):
    write_json(cwd / (name + '.command.json'), command)
    try:
        process = subprocess.run(command, cwd=cwd, capture_output=True, timeout=timeout)
        log = (process.stdout + process.stderr).decode(errors='replace')
        code = process.returncode
    except subprocess.TimeoutExpired as error:
        log = ((error.stdout or b'') + (error.stderr or b'')).decode(errors='replace')
        code = None
    (cwd / (name + '.log')).write_text(log)
    return code, log


def preprocess(package, package_root, submission, side, output, pyslang_path):
    """Compile the actual submitted target files in the immutable dependency closure."""
    if pyslang_path:
        sys.path.insert(0, str(Path(pyslang_path).resolve(strict=True)))
    sv = importlib.import_module('pyslang')
    if sv.__version__ != package['preprocessor_version']:
        raise ValueError('Use the recorded pyslang version: ' + package['preprocessor_version'])
    context = output / side
    context.mkdir()
    for name in package['original_files']:
        destination = artifacts.safe_path(context, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(artifacts.safe_path(package_root, 'original/' + name).read_bytes())
    if side == 'candidate':
        for pair in package['edit_contract']['pairs']:
            destination = artifacts.safe_path(context, pair['path'])
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(artifacts.safe_path(submission, pair['path']).read_bytes())
    source_hashes = {name: artifacts.digest(artifacts.safe_path(context, name))
                     for name in package['original_files']}
    text = '\n'.join(package['prelude']) + '\n' + '\n'.join(
        artifacts.safe_path(context, name).read_text() for name in package['units'])
    options = sv.parsing.PreprocessorOptions()
    options.predefines = package['defines']
    options.additionalIncludePaths = [str(artifacts.safe_path(context, name))
                                      for name in package['include_directories']]
    tree = sv.syntax.SyntaxTree.fromText(text, sv.SourceManager(), name='input.sv',
                                       path=str(context / 'input.sv'), options=sv.Bag([options]))
    errors = [str(item.code) for item in tree.diagnostics if item.isError()]
    if errors:
        raise ValueError('Submission preprocessing failed: ' + ', '.join(errors))
    printer = sv.syntax.SyntaxPrinter(tree.sourceManager)
    printer.setExpandIncludes(True).setExpandMacros(True).setIncludeDirectives(False)
    printer.setIncludeComments(True)
    printer.print(tree)
    path = context / 'preprocessed.sv'
    path.write_text(printer.str())
    write_json(context / 'source_binding.json', {
        'source_sha256': source_hashes, 'defines': package['defines'],
        'preprocessor_version': sv.__version__, 'preprocessed_sha256': artifacts.digest(path),
    })
    return path


def wrap_boundary(source, package, fault=False):
    top = package['top']
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', top):
        raise ValueError('Unsupported top identifier')
    # The frozen tops occur once in these closed compilation units. Require the
    # declaration prefix rather than replacing references or comment text.
    pattern = re.compile(r'(?m)^(\s*module\s+)' + re.escape(top) + r'(?=[\s#(])')
    helper = '__issue_preservation_' + hashlib.sha256(source.encode()).hexdigest()[:16]
    renamed, count = pattern.subn(lambda match: match.group(1) + helper, source)
    if count != 1:
        raise ValueError('Expected exactly one declared preservation top')
    ending = re.compile(r'(?m)^(\s*endmodule\s*:\s*)' + re.escape(top) + r'\b')
    renamed, ending_count = ending.subn(lambda match: match.group(1) + helper, renamed)
    if ending_count > 1:
        raise ValueError('Top end-label was not uniquely resolved')
    declarations = []
    connections = []
    selected = package['fault_output']
    for name, port in package['ports'].items():
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', name) or port['direction'] not in ('input', 'output'):
            raise ValueError('Unsupported boundary port')
        bounds = package['dimensions'][name]
        signed = 'signed ' if port.get('signed') else ''
        declarations.append(f'{port["direction"]} wire {signed}{bounds} {name}')
        connections.append(f'.{name}(__original_output)' if name == selected else f'.{name}({name})')
    width = len(package['ports'][selected]['bits'])
    mask = f"{width}'b" + '0' * (width - 1) + '1'
    expression = '__original_output ^ ' + mask if fault else '__original_output'
    parameters = package.get('parameters', {})
    if not all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', name) and type(value) is int
               for name, value in parameters.items()):
        raise ValueError('Unsupported parameter override')
    overrides = ', '.join(f'.{name}({value})' for name, value in sorted(parameters.items()))
    instance = helper + (' #(' + overrides + ')' if overrides else '')
    wrapper = '\n'.join([
        f'module {top}(' + ',\n'.join(declarations) + ');',
        f'wire {package["dimensions"][selected]} __original_output;',
        f'{instance} original(' + ', '.join(connections) + ');',
        f'assign {selected} = {expression};', 'endmodule', '',
    ])
    return renamed + '\n' + wrapper


def open_source_proof(package, sources, output, yosys, plugin, timeout):
    if not plugin:
        raise ValueError('Provide --slang-plugin for the recorded SystemVerilog frontend')
    plugin = Path(plugin).resolve(strict=True)
    if '"' in str(plugin) or '\n' in str(plugin):
        raise ValueError('Unsupported plugin path')
    top = package['top']
    write_json(output / 'frontend.json', {'plugin_sha256': artifacts.digest(plugin)})
    for side, source in sources.items():
        work = output / ('lower_' + side)
        work.mkdir()
        (work / 'input.sv').write_bytes(source.read_bytes())
        script = (
            f'read_slang input.sv --top {top} --no-synthesis-define --ignore-assertions\n'
            f'hierarchy -check -top {top}\n'
            'select -assert-none A:blackbox\n'
            'proc; opt; memory; opt; flatten; opt; check -assert\n'
            'select -assert-none t:$*ff* t:$*latch* t:$mem*\n'
            'write_json design.json\nwrite_verilog -noattr lowered.v\n'
        )
        (work / 'lower.ys').write_text(script)
        code, _ = run_command([yosys, '-m', str(plugin), '-s', 'lower.ys'], work, timeout, 'lower')
        if code != 0:
            raise ValueError('SystemVerilog lowering did not complete: ' + side)
        module = read_json(work / 'design.json')['modules'][top]
        if set(module['ports']) != set(package['ports']):
            raise ValueError('Submission interface differs from the frozen top')
        for name, port in module['ports'].items():
            expected = package['ports'][name]
            if port['direction'] != expected['direction'] or len(port['bits']) != len(expected['bits']):
                raise ValueError('Submission port width/direction differs')
        groups = [port['bits'] for port in module['ports'].values()]
        groups.extend(bits for cell in module['cells'].values() for bits in cell['connections'].values())
        if any(bit in ('x', 'z') for bits in groups for bit in bits):
            raise ValueError('Undefined bits require a separate observation-domain contract')
        (output / (side + '.v')).write_bytes((work / 'lowered.v').read_bytes())
    lines = []
    for side, saved in [('golden', 'gold'), ('revised', 'gate')]:
        lines.extend(['design -reset', f'read_verilog -sv {side}.v', f'hierarchy -check -top {top}',
                      'proc; opt; memory; opt; flatten; opt; check -assert',
                      'select -assert-none t:$*ff* t:$*latch* t:$mem*', f'design -stash {saved}'])
    lines.extend(['design -reset', f'design -copy-from gold -as gold {top}',
                  f'design -copy-from gate -as gate {top}', 'miter -equiv -flatten gold gate miter',
                  'prep -top miter', 'check -assert',
                  'sat -set-def-inputs -prove trigger 0 -verify -show-ports -dump_json witness.json'])
    (output / 'equivalence.ys').write_text('\n'.join(lines) + '\n')
    code, log = run_command([yosys, '-s', 'equivalence.ys'], output, timeout, 'equivalence')
    if code == 0 and 'SAT proof finished - no model found: SUCCESS!' in log:
        return 'equivalent'
    if code not in (None, 0) and 'SAT proof finished - model found: FAIL!' in log and (output / 'witness.json').is_file():
        return 'non_equivalent'
    raise ValueError('Yosys returned no completed proof or counterexample')


def commercial_verdict(log, top, output_bits, *, reviewed_internal_x=False):
    prohibited = r'extra POs in (?:Golden|Revised)|Text macro .* is not defined'
    if not reviewed_internal_x:
        prohibited += r'|key point mapping is incomplete'
    if re.search(prohibited, log, re.I):
        raise ValueError('Commercial comparison has incomplete ports, mapping or preprocessing')
    roots = dict(re.findall(r"(Golden|Revised) root module is (?:set to|already at) ['\"]([^'\"]+)", log))
    if roots != {'Golden': top, 'Revised': top} or not re.search(r'Command:\s*compare\b', log, re.I):
        raise ValueError('Commercial comparison did not use the declared roots')
    tables = list(re.finditer(r'^Compared points\s+(.+)$', log, re.M))
    if not tables or 'PO' not in tables[-1].group(1).split():
        raise ValueError('Missing commercial output coverage table')
    table = tables[-1]
    column = table.group(1).split().index('PO')
    counts = {}
    for line in log[table.end():].splitlines():
        if line.startswith('==='):
            break
        match = re.match(r'^\s*(Equivalent|Non-equivalent|Aborted|Unmapped)\s+([0-9\s]+)$', line)
        if match:
            counts[match.group(1)] = int(match.group(2).split()[column])
    proven, rejected = counts.get('Equivalent', 0), counts.get('Non-equivalent', 0)
    if proven + rejected != output_bits or counts.get('Aborted', 0) or counts.get('Unmapped', 0):
        raise ValueError('Commercial proof does not cover every output bit')
    return 'non_equivalent' if rejected else 'equivalent'


def commercial_proof(package, sources, output, executable, runner, server, timeout):
    rtl = output / 'rtl'
    rtl.mkdir()
    for side, source in sources.items():
        (rtl / (side + '.v')).write_bytes(source.read_bytes())
    top = package['top']
    script = output / 'equivalence.do'
    script.write_text('\n'.join([
        'set undefined cell black_box',
        'read design ./rtl/golden.v -SystemVerilog -sv09 -Golden',
        f'set root module {top} -Golden',
        'read design ./rtl/revised.v -SystemVerilog -sv09 -Revised',
        f'set root module {top} -Revised',
        'set system mode lec', 'add compared points -all', 'compare', 'exit -force', '',
    ]))
    if runner:
        if not server:
            raise ValueError('Provide --server with the commercial runner')
        result_path = output / 'commercial_result.json'
        identity = 'issue_package_' + hashlib.sha256(str(output).encode()).hexdigest()[:16]
        command = [sys.executable, '-B', str(Path(runner).resolve(strict=True)), '--mode', 'lec',
                   '--server', server, '--golden', str(rtl / 'golden.v'), '--revised', str(rtl / 'revised.v'),
                   '--top', top, '--case-id', identity, '--custom-tcl', str(script),
                   '--timeout', str(timeout), '--result', str(result_path)]
        run_command(command, output, timeout + 180, 'commercial_runner')
        raw = read_json(result_path)
        for side in ('golden', 'revised'):
            if raw.get(side + '_sha256') != artifacts.digest(rtl / (side + '.v')):
                raise ValueError('Commercial tool inputs differ from the staged submission')
        log = Path(raw['log_local']).read_text(errors='replace')
        (output / 'equivalence.log').write_text(log)
    else:
        _, log = run_command([executable, '-nogui', '-dofile', 'equivalence.do'], output,
                             timeout, 'equivalence')
    return commercial_verdict(log, top, package['output_bits'])


def prove_configuration(package, original, candidate, output, backend, *, fault=False,
                        yosys='yosys', slang_plugin=None, commercial_executable='lec',
                        commercial_runner=None, server=None, timeout=120):
    """Prove a single explicit hardware boundary with either independent tool."""
    sources = {}
    for side, path in [('golden', original), ('revised', candidate)]:
        wrapped = output / (side + '.sv')
        wrapped.write_text(wrap_boundary(path.read_text(), package, fault=fault and side == 'revised'))
        sources[side] = wrapped
    bindings = {side: artifacts.digest(path) for side, path in sources.items()}
    if backend == 'open_source':
        verdict = open_source_proof(package, sources, output, yosys, slang_plugin, timeout)
    elif backend == 'commercial':
        verdict = commercial_proof(package, sources, output, commercial_executable or 'lec',
                                   commercial_runner, server, timeout)
    else:
        raise ValueError('Unknown verification backend')
    return verdict, bindings


def evaluate_package(package_path, submission, backend, output, *, control=None,
                     yosys='yosys', slang_plugin=None, pyslang_path=None,
                     commercial_executable=None, commercial_runner=None, server=None, timeout=120):
    package_path = Path(package_path).resolve(strict=True)
    package = load_package(package_path)
    if 'source_context_preservation' in package:
        return source_context_adapter(package_path.parent, package).evaluate(
            package_path, package, submission, backend, output, control=control, pyslang_path=pyslang_path)
    prove = proof_implementation(package, package_path.parent)
    submission = Path(submission).resolve(strict=True) if submission else None
    output = Path(output).resolve()
    if output.exists() or output.is_relative_to(package_path.parent) or (submission and output.is_relative_to(submission)):
        raise ValueError('Use a fresh scoring output outside the package and submission')
    output.mkdir(parents=True)
    if control:
        submission = output / 'control_submission'
        submission.mkdir()
        for pair in package['edit_contract']['pairs']:
            path = artifacts.safe_path(submission, pair['path'])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(artifacts.safe_path(package_path.parent, 'reference/' + pair['path']).read_bytes())
    if submission is None:
        raise ValueError('A submission or explicit calibration control is required')
    result = issue_edits.evaluate(package['edit_contract'], submission)
    result.update(schema='rtl_benchls.issue_score.v1', backend=backend, control=control,
                  package_sha256=artifacts.digest(package_path), proof_scope=package['scope'])
    try:
        if not result['requested_edit_match']:
            result.update(benchmark_score=0, behavior_preservation='not_run_edit_mismatch', status='scored')
        else:
            editable = {pair['path'] for pair in package['edit_contract']['pairs']}
            for name in set(package['original_files']) - editable:
                present = artifacts.safe_path(submission, name)
                if present.exists() and artifacts.digest(present) != package['files']['original/' + name]['sha256']:
                    result.update(benchmark_score=0, behavior_preservation='not_run_changed_dependency', status='invalid_submission')
                    break
            else:
                original = preprocess(package, package_path.parent, submission, 'original', output, pyslang_path)
                candidate = preprocess(package, package_path.parent, submission, 'candidate', output, pyslang_path)
                configurations = package.get('configurations', {'default': {}})
                records = {}
                for name, configuration in configurations.items():
                    scoped_package = {**package, **configuration}
                    work = output / 'configurations' / name if 'configurations' in package else output
                    work.mkdir(parents=True, exist_ok=True)
                    verdict, bindings = prove(
                        scoped_package, original, candidate, work, backend,
                        fault=control == 'negative', yosys=yosys, slang_plugin=slang_plugin,
                        commercial_executable=commercial_executable, commercial_runner=commercial_runner,
                        server=server, timeout=timeout)
                    records[name] = {'verdict': verdict, 'proof_inputs': bindings,
                                     'parameters': configuration.get('parameters', scoped_package.get('parameters', {}) if 'hardware_preservation' in scoped_package else {}),
                                     'output_bits': scoped_package['output_bits']}
                    write_json(output / 'configuration_results.json', records)
                equivalent = all(record['verdict'] == 'equivalent' for record in records.values())
                result.update(configurations=records, status='scored', benchmark_score=int(equivalent),
                              behavior_preservation='equivalent' if equivalent else 'non_equivalent')
                if 'configurations' not in package:
                    result['proof_inputs'] = records['default']['proof_inputs']
    except (OSError, ValueError, KeyError, ImportError, subprocess.SubprocessError) as error:
        result.update(status='hold', behavior_preservation='inconclusive', benchmark_score=None,
                      error=f'{type(error).__name__}: {error}')
    write_json(output / 'result.json', result)
    return result


def add_tool_arguments(parser, required=True):
    parser.add_argument('--backend', choices=('open_source', 'commercial'), required=required)
    parser.add_argument('--yosys', default='yosys')
    parser.add_argument('--slang-plugin', type=Path)
    parser.add_argument('--pyslang-path', type=Path)
    parser.add_argument('--commercial-executable')
    parser.add_argument('--commercial-runner', type=Path)
    parser.add_argument('--server')
    parser.add_argument('--timeout', type=int, default=120)


def tool_options(args):
    return {name: getattr(args, name) for name in (
        'yosys', 'slang_plugin', 'pyslang_path', 'commercial_executable',
        'commercial_runner', 'server', 'timeout')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=Path(__file__).parent / 'package.json')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--submission', type=Path)
    group.add_argument('--control', choices=('positive', 'negative'))
    parser.add_argument('--output', required=True, type=Path)
    add_tool_arguments(parser)
    args = parser.parse_args()
    try:
        result = evaluate_package(args.package, args.submission, args.backend, args.output,
                                  control=args.control, **tool_options(args))
        print(json.dumps(result, indent=2))
        return 2 if result['benchmark_score'] is None else 0 if result['benchmark_score'] else 1
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f'Issue evaluation held: {error}\n')


def hardware_adapter(package_root, package):
    name = 'issue_hardware_adapter.py'
    entry = package.get('files', {}).get(name)
    if not isinstance(entry, dict) or set(entry) != {'sha256', 'size'}:
        raise ValueError('Issue hardware adapter must be listed in the frozen package files')
    unresolved = Path(package_root) / name
    path = artifacts.safe_path(Path(package_root), name)
    if (unresolved.is_symlink() or not path.is_file() or path.is_symlink()
            or (path.stat().st_size, artifacts.digest(path)) != (entry['size'], entry['sha256'])):
        raise ValueError('Issue hardware adapter integrity mismatch before import')
    specification = importlib.util.spec_from_file_location('_issue_hardware_' + entry['sha256'], path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def source_context_adapter(package_root, package):
    entry = package['files'].get('source_context_adapter.py')
    if not entry:
        raise ValueError('Finite source-context adapter is missing')
    path = artifacts.safe_path(package_root, 'source_context_adapter.py')
    if path.is_symlink() or artifacts.digest(path) != entry['sha256']:
        raise ValueError('Finite source-context adapter pin differs')
    specification = importlib.util.spec_from_file_location('_source_context_' + entry['sha256'], path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


if __name__ == '__main__':
    raise SystemExit(main())
