#!/usr/bin/env python3
"""Score a functional repair patch against its complete developer-fixed target.

Frozen source files and input manifests stay intact. The score uses every target
output under declared RTL defaults, with no input, clock or reset assumptions.
"""

import argparse
import hashlib
import importlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile

SCHEMA = 'rtl_benchls.functional_issue_package.v1'
RETAINED_MEMORY_MODE = 'clocked_retained_memory_sec'
I2C_FIFO_DEPTH_MODE = 'retained_i2c_fifo_depth'
I2C_FIFO_WRAPPER_PATH = 'generated/prim_ram_1p.sv'
I2C_FIFO_WRAPPER_SHA256 = '801c4fcb78eba44150e8a2400109658babf4e546969632a60dc1933c5a5ed419'
CLOCK_MANAGER_PROFILE = 'mixed_constant_async_dff_plain_latch_complete_event_sec_v1'
CLOCK_MEASUREMENT_CONFIGS = {
    'default': {},
    **{str(count): {'Cnt': count, 'RefCnt': 1, 'ClkTimeOutChkEn': 1, 'RefTimeOutChkEn': 0}
       for count in (240, 480, 960, 1000)},
}
CLOCK_MEASUREMENT_FLOP = 'hw/ip/prim/rtl/prim_flop.sv'
CLOCK_MEASUREMENT_FLOP_SHA256 = '5a69c177315baa7207bc68abc3d74370ea3f6d5de61fed11db0a03aae959d6cc'
HWLOOP_RECONCILED_PATCHES = {
    'rtl/riscv_core.sv': '2fd14c91104d2120d12c9f0cb8798a6568625be444544abf2a58e174c71f3abc',
    'rtl/riscv_decoder.sv': '9c986c9a020295eb9ff8faa3a63fcbdcf9cad4ac9276436f6493adbe4eb838af',
    'rtl/riscv_id_stage.sv': 'd186b70de3ef404eb6ce69e930f52890f070dfc2d5bd8d6c57ba61139ad5568f',
}
IBEX_COUNTER_RECONCILED_PATCHES = {
    'rtl/ibex_cs_registers.sv': '4c16817d9c56c3a4114e42edb210556d90984d8f94eecf811745fd46bd2601ee',
    'rtl/ibex_defines.sv': '24a84fa80f87e7c4f41d888f29b8cfa2a8d1d2846b36dd7a5ea6062118dbc0ea',
}
CLOCK_MANAGER_GENERATED = {
    'generated/idle_probe.sv': '38b16a5645b248ace10f01ca52749c755800d9b268a05ee197b6004f9ad76abc',
    'generated/prim_pkg.sv': '93784d089427115c151b92bd0ad323d061f2e68f7b81e886afa10b78775a2e92',
    'generated/prim_buf.sv': '463dc22652075e72c7dc579e31876e87b0de0fd7c96369c288797e6d757f7665',
    'generated/prim_flop.sv': 'f823d796c837d70fa4374c95aa9945d3b3a9c3aed36901cf9a108694e11a7d79',
    'generated/prim_clock_gating.sv': '8eb3316bbff1cf3da45cf5b7a27724d31569c87a4c50dea9971f24c86df9ef5f',
}
ISSUE_CALLER_CONFIGS = {
    '3.2b-00118': ('usb_fs_nb_out_pe', {'NumOutEps': 12, 'MaxOutPktSizeByte': 64}),
    '3.2b-00125': ('riscv_mult', {'SHARED_DSP_MULT': 0}),
    '3.2b-00126': ('ibex_counter', {'CounterWidth': 64, 'ProvideValUpd': 1}),
}
RETAINED_MEMORY_CASES = {'3.2b-00002', '3.2b-00003'}


class InvalidSubmission(ValueError):
    pass


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe(root, name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or '..' in path.parts or str(path) != name or '\\' in name:
        raise ValueError('Unsafe functional issue path: ' + str(name))
    result = (root / name).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError('Functional issue path escapes its workspace')
    return result


def retained_hunks(before, patch):
    """Apply exact recorded text hunks without fuzz or source normalization."""
    import re

    if b'\r' in before or '\\ No newline at end of file' in patch:
        raise ValueError('This retained-patch profile requires LF source and ordinary line endings')
    original = before.decode().splitlines(keepends=True)
    lines = patch.splitlines()
    output, cursor, index = [], 0, 0
    while index < len(lines):
        header = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*', lines[index])
        if not header:
            raise ValueError('Retained patch has no exact hunk header')
        old_start = int(header[1])
        old_count, new_count = int(header[2] or 1), int(header[4] or 1)
        start = old_start - 1 if old_start else 0
        if not cursor <= start <= len(original):
            raise ValueError('Retained hunks overlap or exceed the original source')
        output.extend(original[cursor:start])
        cursor = start
        consumed = produced = 0
        index += 1
        while index < len(lines) and not lines[index].startswith('@@ '):
            line = lines[index]
            if not line or line[0] not in ' +-':
                raise ValueError('Unsupported retained hunk body')
            kind, text = line[0], line[1:]
            if kind in ' -':
                if cursor >= len(original) or original[cursor].removesuffix('\n') != text:
                    raise ValueError('Retained patch context differs from the exact original revision')
                if kind == ' ':
                    output.append(original[cursor])
                cursor += 1
                consumed += 1
            if kind == '+':
                output.append(text + '\n')
            if kind in ' +':
                produced += 1
            index += 1
        if (consumed, produced) != (old_count, new_count):
            raise ValueError('Retained hunk line counts differ')
    output.extend(original[cursor:])
    return ''.join(output).encode()


def generated_source_hashes(package):
    if package['browser_id'] in ('3.2b-00079', '3.2b-00081', '3.2b-00082', '3.2b-00085', '3.2b-00088', '3.2b-00089',
                                 '3.2b-00093', '3.2b-00094', '3.2b-00132'):
        return {'rtl/fpnew/src/fpnew_pkg.sv': '015abdbc6ab61b0f3a0b6961ef25fc50c7f9b52dd36554f6665aed490732d070'}
    if package['browser_id'] == '3.2b-00049':
        return CLOCK_MANAGER_GENERATED
    if package['browser_id'] == '3.2b-00058':
        return {CLOCK_MEASUREMENT_FLOP: CLOCK_MEASUREMENT_FLOP_SHA256}
    if package['contract']['proof_mode'] == I2C_FIFO_DEPTH_MODE:
        return {I2C_FIFO_WRAPPER_PATH: I2C_FIFO_WRAPPER_SHA256}
    return {}


def load_package(path, expected_sha256=None):
    path = Path(path).resolve(strict=True)
    if expected_sha256 and digest(path) != expected_sha256:
        raise ValueError('Functional package hash differs')
    package = read(path)
    if package['schema'] != SCHEMA or package['task_id'] != '3.2b':
        raise ValueError('Unsupported functional issue package')
    scope = package['contract']
    retained = scope['proof_mode'] == RETAINED_MEMORY_MODE
    i2c_depth = scope['proof_mode'] == I2C_FIFO_DEPTH_MODE
    modes = ('defined_output_combinational', 'complete_event_transition', RETAINED_MEMORY_MODE, I2C_FIFO_DEPTH_MODE)
    clock = ['clk_i'] if i2c_depth else ['clk'] if retained else []
    reset = ['!rst_ni'] if i2c_depth else ['!resetn'] if retained else []
    configuration = 'retained issue configuration' if retained or i2c_depth else 'retained RTL defaults'
    if package['browser_id'] == '3.2b-00128':
        if (package['top'] != 'observed_bp_be_pipe_ctrl' or scope['proof_mode'] != 'defined_output_combinational'
                or scope.get('caller_configurations') != [{'vaddr_width_p': 39}]
                or scope['editable_paths'] != ['bp_be/src/v/bp_be_calculator/bp_be_pipe_ctrl.v']
                or package['output_bits'] != 104):
            raise ValueError('The branch-unit evaluator needs the original 39-bit virtual-address configuration')
        configuration = 'retained issue configuration'
    if package['browser_id'] in ('3.2b-00101', '3.2b-00102'):
        feature_profiles = [{'COREV_PULP': pulp, 'FPU': fpu} for pulp in (0, 1) for fpu in (0, 1)]
        if (package['top'] != 'cv32e40p_core' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != feature_profiles or package['output_bits'] != 231):
            raise ValueError('The CV32E40P loop and implementation-ID repairs require all four CPU profiles')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00132':
        if (package['top'] != 'riscv_compressed_decoder' or scope['proof_mode'] != 'defined_output_combinational'
                or scope.get('caller_configurations') != [{'FPU': 0}, {'FPU': 1}] or package['output_bits'] != 34
                or scope['editable_paths'] != ['rtl/riscv_compressed_decoder.sv']):
            raise ValueError('The compressed-hint decoder requires both reviewed FPU configurations')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00097':
        profiles = [{'FPU': fpu, 'PULP_XPULP': pulp} for fpu in (0, 1) for pulp in (0, 1)]
        targets = ['rtl/cv32e40p_core.sv', 'rtl/cv32e40p_cs_registers.sv', 'rtl/cv32e40p_decoder.sv',
                   'rtl/cv32e40p_ex_stage.sv', 'rtl/include/cv32e40p_pkg.sv']
        if (package['top'] != 'cv32e40p_core' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != profiles or package['output_bits'] != 231
                or scope['editable_paths'] != targets):
            raise ValueError('The precision-register removal requires the original CPU and all four feature profiles')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00081':
        if (package['top'] != 'riscv_core' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != [{'PULP_HWLP': 0}, {'PULP_HWLP': 1}]
                or scope['editable_paths'] != list(HWLOOP_RECONCILED_PATCHES) or package['output_bits'] != 231):
            raise ValueError('The hardware-loop case requires both feature settings on the complete original CPU')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00038':
        if (package['top'] != 'ibex_core' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != [{'WritebackStage': 0}, {'WritebackStage': 1}]
                or package['output_bits'] != 104 or scope['editable_paths'] != ['rtl/ibex_id_stage.sv']):
            raise ValueError('The Ibex jump repair requires both writeback settings at the complete CPU interface')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00103':
        profiles = [{'FPU': fpu, 'FPU_ADDMUL_LAT': latency} for fpu, latency in ((0, 0), (1, 0), (1, 2))]
        if (package['top'] != 'cv32e40p_top' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != profiles or package['output_bits'] != 113
                or scope['editable_paths'] != ['rtl/cv32e40p_core.sv', 'rtl/cv32e40p_top.sv']):
            raise ValueError('The FPU clock evaluator requires the complete wrapper in all reviewed profiles')
        configuration = 'retained issue configurations'
    if package['browser_id'] == '3.2b-00058':
        if (package['top'] != 'prim_clock_meas' or scope['proof_mode'] != 'complete_event_transition'
                or scope.get('caller_configurations') != list(CLOCK_MEASUREMENT_CONFIGS.values())
                or package['output_bits'] != 5
                or scope['editable_paths'] != ['hw/ip/prim/rtl/prim_clock_meas.sv']):
            raise ValueError('The clock measurement evaluator requires the default and all deployed configurations')
        configuration = 'retained issue configurations'
    caller = ISSUE_CALLER_CONFIGS.get(package['browser_id'])
    if caller:
        top, parameters = caller
        if (package['top'] != top or scope.get('caller_configurations') != [parameters]
                or scope['proof_mode'] != 'complete_event_transition'):
            raise ValueError('The retained functional issue configuration differs')
        configuration = 'retained issue configuration'
    if package['browser_id'] == '3.2b-00118' and (
            scope['editable_paths'] != ['hw/ip/usb_fs_nb_pe/rtl/usb_fs_nb_out_pe.sv'] or package['output_bits'] != 39):
        raise ValueError('The USB timeout case requires the complete original endpoint interface')
    if (scope['proof_mode'] not in modes or scope['input_assumptions']
            or scope['clock_constraints'] != clock or scope['reset_assumptions'] != reset
            or scope['configuration'] != configuration or not scope['editable_paths']
            or scope['compare'] != 'all declared primary outputs' or scope['top'] != package['top']
            or package['defines'] not in ([], ['SYNTHESIS=1'])):
        raise ValueError('Unreviewed functional issue proof scope')
    for name, entry in package['files'].items():
        item = safe(path.parent, name)
        if item.stat().st_size != entry['size'] or digest(item) != entry['sha256']:
            raise ValueError('Functional package integrity mismatch: ' + name)
    for name, expected in generated_source_hashes(package).items():
        if name not in package['units'] or name not in package['original_files'] or (
                digest(safe(path.parent, 'original/' + name)) != expected):
            raise ValueError('Generated compilation inputs differ from the reviewed original context')
    if retained:
        validate_retained_memory(package)
    else:
        if i2c_depth and (package['browser_id'] != '3.2b-00064' or package['top'] != 'i2c_fifos'
                          or scope['editable_paths'] != ['hw/ip/i2c/rtl/i2c_fifos.sv']
                          or scope.get('memory_geometry') != {'original_depth': 472, 'required_depth': 464,
                                                               'width': 13, 'address_bits': 9}):
            raise ValueError('The original I2C FIFO storage contract differs')
        validate_functional_core(path.parent, package)
    editable = scope['editable_paths']
    if len(set(editable)) != len(editable) or not set(editable) <= package['project_files'].keys():
        raise ValueError('Functional repair targets differ from their original project context')
    if set(package['retained_target_patches']) != set(editable):
        raise ValueError('Every editable target needs its exact retained reference patch')
    amendments = package.get('reference_amendments', {})
    if type(amendments) is not dict or not set(amendments) <= set(editable):
        raise ValueError('Reference amendments must target only declared repair files')
    reconciled = package.get('reconciled_target_patches', {})
    patch_hashes = {
        '3.2b-00081': HWLOOP_RECONCILED_PATCHES,
        '3.2b-00039': IBEX_COUNTER_RECONCILED_PATCHES,
    }.get(package['browser_id'])
    if patch_hashes:
        if (amendments or type(reconciled) is not dict or set(reconciled) != set(patch_hashes)
                or any(not isinstance(body, str) or hashlib.sha256(body.encode()).hexdigest()
                       != patch_hashes[name] for name, body in reconciled.items())):
            raise ValueError('Bind the exact patch reconciliation for the published base')
    elif reconciled:
        raise ValueError('Unexpected reconciled reference patches')
    for name, patch in package['retained_target_patches'].items():
        before = safe(path.parent, 'original/' + name).read_bytes()
        reference = safe(path.parent, 'reference/' + name).read_bytes()
        retained = retained_hunks(before, reconciled.get(name, patch))
        if name in amendments:
            frozen_name = 'retained_reference/' + name
            if frozen_name not in package['files'] or safe(path.parent, frozen_name).read_bytes() != retained:
                raise ValueError('The preserved reference differs from the exact retained patch')
            amendment = amendments[name]
            if type(amendment) is not str or not amendment or retained == reference:
                raise ValueError('A reference amendment must contain an exact source change')
            retained = retained_hunks(retained, amendment)
        if retained != reference:
            raise ValueError('Scoring reference differs from the exact reference patch chain')
    return package


def validate_retained_memory(package):
    scope = package['contract']
    reference = package['retained_memory']['reference']
    root_files = package['files']
    required = {'configuration/wrapper.sv', 'configuration/tb.sv', 'picorv32_retained_scope.py',
                'sec_output_coverage.py', 'configuration/contract.json', 'original/picorv32.v',
                'reference/picorv32.v', 'functional_issue.py'}
    for name in package['retained_memory']['witness_programs']:
        required.add(f'configuration/{name}.hex')
    licensed = package['retained_memory']['licensed']
    for item in licensed.values():
        folder = 'licensed/' + item['identity']
        required.update(f'{folder}/{name}' for name in (
            item['closure'], 'receipt.json', 'transcript.log', 'proof.tcl',
        ))
    if (package['browser_id'] not in RETAINED_MEMORY_CASES or package['top'] != 'rtl_issue_top'
            or scope['editable_paths'] != ['picorv32.v'] or package['defines'] != ['SYNTHESIS=1']
            or scope['parameters'] != package['retained_memory']['parameters']
            or scope['memory'] != reference['memories']
            or set(licensed) != {'reference', 'equivalent', 'before', 'independent_fault'}
            or not required <= root_files.keys()):
        raise ValueError('The original retained memory scope or its scoring dependencies differ')


def validate_functional_core(root, package):
    scope = package['contract']
    manifest = read(root / 'functional_core/runtime_manifest.json')
    guards = read(root / 'functional_core/runtime_guards.json')
    event_profile = scope['proof_mode'] == 'complete_event_transition'
    guard_count = 45 if event_profile or scope['proof_mode'] == I2C_FIFO_DEPTH_MODE else 24
    if (guards['checks'], guards['passed']) != (guard_count, guard_count):
        raise ValueError('All frozen functional runtime guards are required')
    if event_profile:
        event = package['event_contract']
        state_bits = event['source_state_bits']
        reviewed_spi_geometry = (package['browser_id'] == '3.2b-00044' and package['top'] == 'spi_host'
                                 and scope['editable_paths'] == ['hw/ip/spi_host/rtl/spi_host.sv']
                                 and package['output_bits'] == 86 and state_bits == 5379)
        board_ram_geometry = (
            package['browser_id'] == '3.2b-00123' and package['top'] == 'ram_1p'
            and scope['editable_paths'] == ['examples/fpga/artya7-100/rtl/ram_1p.sv']
            and package['output_bits'] == 33 and state_bits == 4129
            and event['source_known_initial_bits'] == 0 and event['event_state_bits'] == 12357
        )
        reviewed_fpu_clock_geometry = (
            package['browser_id'] == '3.2b-00103' and package['top'] == 'cv32e40p_top'
            and package['output_bits'] == 113 and state_bits == 4113
            and event['source_known_initial_bits'] == 0
        )
        profile = CLOCK_MANAGER_PROFILE if package['browser_id'] == '3.2b-00049' else 'complete_event_transition_sec_v1'
        if (event['profile'] != profile
                or event['reset_assumptions'] or event['clock_constraints']
                or type(event['source_state_bits']) is not int
                or not (1 <= state_bits <= 4096 or reviewed_spi_geometry
                        or board_ram_geometry or reviewed_fpu_clock_geometry)
                or type(event['source_known_initial_bits']) is not int
                or not 0 <= event['source_known_initial_bits'] <= event['source_state_bits']
                or scope['state']['source_state_bits'] != event['source_state_bits']
                or scope['state']['source_known_initial_bits'] != event['source_known_initial_bits']
                or manifest['runtime_contract'] != guards['runtime_contract']):
            raise ValueError('Complete initialized event contract differs')
    for name, entry in guards['runtime_files'].items():
        if manifest['files'].get(name) != entry:
            raise ValueError('Functional proof runtime differs from its guarded source')
    for name, entry in manifest['files'].items():
        item = safe(root / 'functional_core', name)
        if item.stat().st_size != entry['size'] or digest(item) != entry['sha256']:
            raise ValueError('Functional proof runtime changed: ' + name)


def provided_file(root, name):
    path = root
    for part in PurePosixPath(name).parts:
        path = path / part
        if path.is_symlink():
            raise InvalidSubmission('Submitted path contains a symlink')
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise InvalidSubmission('Missing submitted target: ' + name)
    return path


def candidate_files(package, package_root, submission, control, output):
    editable = package['contract']['editable_paths']
    if control:
        side = 'reference' if control == 'positive' else 'original'
        return {name: safe(package_root, side + '/' + name).read_bytes() for name in editable}
    if submission.is_symlink():
        raise InvalidSubmission('Submission root is symlinked')
    if submission.is_dir():
        for path in submission.rglob('*'):
            if path.is_symlink():
                raise InvalidSubmission('Submission contains a symlink')
            if path.is_file():
                name = str(path.relative_to(submission))
                if name not in editable:
                    expected = package['project_files'].get(name)
                    if expected is None or digest(path) != expected['sha256']:
                        raise InvalidSubmission('Submission changes fixed project context: ' + name)
        return {name: provided_file(submission, name).read_bytes() for name in editable}
    if not submission.is_file():
        raise InvalidSubmission('Provide a repair patch or corrected project files')
    patch = output / 'submitted.patch'
    patch.write_bytes(submission.read_bytes().replace(b'\r\n', b'\n'))
    project = output / 'patched_project'
    project.mkdir()
    for name in editable:
        destination = safe(project, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(safe(package_root, 'original/' + name).read_bytes())
    # Explicit work-tree metadata prevents discovery of a surrounding checkout.
    git_dir = output / 'patch_git'
    subprocess.run(['git', 'init', '--bare', str(git_dir)], capture_output=True, check=True)
    command = ['git', '--git-dir=' + str(git_dir), '--work-tree=' + str(project),
               '-c', 'core.hooksPath=/dev/null', '-c', 'core.quotePath=false', 'apply']
    if patch.stat().st_size:
        listed = subprocess.run([*command, '--numstat', '-z', str(patch)], cwd=project,
                                capture_output=True, timeout=30)
        (output / 'patch_numstat.log').write_bytes(listed.stdout + listed.stderr)
        if listed.returncode:
            raise InvalidSubmission('Repair patch cannot be parsed')
        names = []
        for item in listed.stdout.split(b'\0'):
            if item:
                fields = item.decode().split('\t', 2)
                if len(fields) != 3 or fields[0] == '-' or fields[1] == '-':
                    raise InvalidSubmission('Only ordinary text repair hunks are supported')
                names.append(fields[2])
        if not names or len(set(names)) != len(names) or not set(names) <= set(editable):
            raise InvalidSubmission('Patch changes undeclared project paths')
        applied = subprocess.run([*command, str(patch)], cwd=project, capture_output=True, timeout=30)
        (output / 'patch_apply.log').write_bytes(applied.stdout + applied.stderr)
        if applied.returncode:
            raise InvalidSubmission('Repair patch does not apply to the exact original revision')
    return {name: provided_file(project, name).read_bytes() for name in editable}


def preprocess(package, package_root, target_bytes, output, pyslang_path):
    if pyslang_path:
        sys.path.insert(0, str(Path(pyslang_path).resolve(strict=True)))
    sv = importlib.import_module('pyslang')
    if sv.__version__ != package['preprocessor_version']:
        raise ValueError('Use the recorded pyslang version')
    output.mkdir()
    for name in package['original_files']:
        destination = safe(output, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(target_bytes.get(name, safe(package_root, 'original/' + name).read_bytes()))
    units = []
    for name in package['units']:
        rtl = safe(output, name).read_text()
        if package['browser_id'] in ('3.2b-00081', '3.2b-00082') and name == 'rtl/cv32e40p_sim_clock_gate.sv':
            marker = '`ifndef SYNTHESIS'
            if rtl.count(marker) != 1:
                raise ValueError('Unexpected original hardware-loop clock gate')
            rtl = rtl.replace(marker, '`ifndef RTL_BENCHLS_SYNTHESIZED_CLOCK_GATE')
        units.append(rtl)
    text = '\n'.join(package['prelude']) + '\n' + '\n'.join(units)
    options = sv.parsing.PreprocessorOptions()
    options.predefines = package['defines']
    options.additionalIncludePaths = [str(safe(output, name)) for name in package['include_directories']]
    tree = sv.syntax.SyntaxTree.fromText(text, sv.SourceManager(), path=str(output / 'input.sv'), options=sv.Bag([options]))
    if any(item.isError() for item in tree.diagnostics):
        raise InvalidSubmission('Submitted source preprocessing failed')
    printer = sv.syntax.SyntaxPrinter(tree.sourceManager)
    printer.setExpandIncludes(True).setExpandMacros(True).setIncludeDirectives(False).setIncludeComments(True)
    printer.print(tree)
    path = output / 'preprocessed.sv'
    path.write_text(printer.str())
    return path


def evaluate_package(package_path, submission, backend, output, *, control=None, pyslang_path=None,
                     yosys='yosys', slang_plugin=None, commercial_runner=None, server=None,
                     commercial_executable=None, timeout=60):
    package_path = Path(package_path).resolve(strict=True)
    package = load_package(package_path)
    output = Path(output).resolve()
    if submission is not None and Path(submission).is_symlink():
        raise ValueError('Submission root must not be symlinked')
    submission = Path(submission).resolve() if submission is not None else None
    if (output.exists() or output.is_relative_to(package_path.parent)
            or (submission is not None and output.is_relative_to(submission))):
        raise ValueError('Use a fresh scoring output outside the package and submission')
    if backend not in ('open_source', 'commercial') or control not in (None, 'positive', 'negative'):
        raise ValueError('Unknown evaluation route or calibration control')
    if not control and submission is None:
        raise ValueError('Provide the repair patch or corrected project files')
    output.mkdir(parents=True)
    result = {'schema': 'rtl_benchls.functional_issue_score.v1', 'task_id': '3.2b',
              'case_id': package['case_id'], 'backend': backend, 'control': control,
              'package_sha256': digest(package_path), 'benchmark_score': None,
              'reference_equivalence': 'inconclusive', 'status': 'hold', 'proof_scope': package['contract']}
    try:
        targets = candidate_files(package, package_path.parent, submission, control, output)
        if package['contract']['proof_mode'] == RETAINED_MEMORY_MODE:
            retained_memory_score(package, package_path.parent, targets, backend,
                                  output, result, yosys, slang_plugin, min(timeout, 60))
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            return result
        golden_targets = {name: safe(package_path.parent, 'reference/' + name).read_bytes()
                          for name in package['contract']['editable_paths']}
        try:
            golden = preprocess(package, package_path.parent, golden_targets, output / 'golden', pyslang_path)
        except InvalidSubmission as error:
            raise ValueError('Packaged reference preprocessing failed') from error
        if digest(golden) != package['reference_preprocessed_sha256']:
            raise ValueError('Packaged reference preprocessing differs from its qualified complete context')
        candidate = preprocess(package, package_path.parent, targets, output / 'candidate', pyslang_path)
        proof = output / 'proof'
        proof.mkdir()
        request = {'schema': 'rtl_benchls.functional_issue_request.v1', 'top': package['top'],
            'sources': {'golden': str(golden), 'revised': str(candidate)}, 'output': str(proof),
            'preprocessor_version': package['preprocessor_version'], 'pyslang_path': str(pyslang_path) if pyslang_path else None,
            'interface_signature': package['interface_signature'], 'ports': package['ports'],
            'output_bits': package['output_bits'], 'backend': backend, 'yosys': str(yosys),
            'slang_plugin': str(slang_plugin) if slang_plugin else None,
            'commercial_runner': str(commercial_runner) if commercial_runner else None,
            'server': server, 'commercial_executable': commercial_executable, 'timeout': min(timeout, 60)}
        request['proof_mode'] = package['contract']['proof_mode']
        request['defines'] = package['defines']
        if request['proof_mode'] == 'complete_event_transition':
            request['event_contract'] = package['event_contract']
        request_path = proof / 'request.json'
        request_path.write_text(json.dumps(request, indent=2) + '\n')
        command = [sys.executable, '-B', str(package_path.parent / 'functional_core/functional_issue_driver.py'),
                   '--request', str(request_path)]
        (proof / 'command.json').write_text(json.dumps(command, indent=2) + '\n')
        with (proof / 'driver.log').open('x') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=6 * min(timeout, 60) + 180, check=True)
        actual = read(proof / 'proof_result.json')
        if actual['sources'] != {'golden': digest(golden), 'revised': digest(candidate)} or actual['backend'] != backend:
            raise ValueError('Proof receipt differs from the actual submitted source/tool')
        result['proof'] = {'path': 'proof/proof_result.json', 'sha256': digest(proof / 'proof_result.json')}
        if actual['invalid_submission']:
            raise InvalidSubmission(actual['error'])
        if actual['reference_equivalence'] in ('equivalent', 'non_equivalent'):
            result.update(status='scored', reference_equivalence=actual['reference_equivalence'],
                          benchmark_score=int(actual['reference_equivalence'] == 'equivalent'))
        else:
            raise ValueError(actual.get('error', 'Whole-target formal comparison is incomplete'))
    except InvalidSubmission as error:
        result.update(status='invalid_submission', benchmark_score=0,
                      reference_equivalence='not_run_invalid_submission', error=str(error))
    except (OSError, ValueError, KeyError, ImportError, subprocess.SubprocessError) as error:
        result['error'] = f'{type(error).__name__}: {error}'
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def retained_memory_score(package, root, targets, backend, output, result, yosys, plugin, timeout):
    import picorv32_retained_scope as retained

    candidate = output / 'target.v'
    candidate.write_bytes(targets['picorv32.v'])
    try:
        verdict, evidence = retained.score(package, root, candidate, output, backend, yosys, plugin, timeout)
    except retained.InvalidDesign as error:
        raise InvalidSubmission(str(error)) from error
    proof = output / 'proof.json'
    proof.write_text(json.dumps(evidence, indent=2) + '\n')
    result.update(status='scored', reference_equivalence=verdict, benchmark_score=int(verdict == 'equivalent'),
                  proof={'path': proof.name, 'sha256': digest(proof)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission', type=Path)
    parser.add_argument('--control', choices=('positive', 'negative'))
    parser.add_argument('--backend', choices=('open_source', 'commercial'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--pyslang-path', type=Path)
    parser.add_argument('--yosys', default='yosys')
    parser.add_argument('--slang-plugin', type=Path)
    parser.add_argument('--commercial-runner', type=Path)
    parser.add_argument('--server')
    parser.add_argument('--commercial-executable')
    args = parser.parse_args()
    try:
        result = evaluate_package(Path(__file__).resolve().parent / 'package.json', args.submission,
            args.backend, args.output, control=args.control, pyslang_path=args.pyslang_path,
            yosys=args.yosys, slang_plugin=args.slang_plugin, commercial_runner=args.commercial_runner,
            server=args.server, commercial_executable=args.commercial_executable)
        print(json.dumps(result, indent=2))
        return 2 if result['benchmark_score'] is None else 0 if result['benchmark_score'] else 1
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, 'Functional issue evaluation failed: ' + str(error) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
