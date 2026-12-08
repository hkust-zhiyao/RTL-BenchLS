"""Pure metadata policy for the explicit initialized-induction package mode.

The complete predicate is byte-exact to its reviewed portable implementation.
Its only helper dependency is the three fixed rule names, without importing a
portable artifacts module or replacing any global evaluator namespace.
"""
import re
from types import SimpleNamespace
PROOF_MODE = 'paired_inductive_state_event_sec'
PROFILE = 'paired_inductive_state_event_sec_v1'
INITIALIZATION_DOMAIN = 'all_original_known_INIT_and_every_free_source_initial_valuation'
TRANSITION_DOMAIN = 'proven_joint_relation_R_and_I_gold_and_I_candidate'

def helpers():
    rules = {'count_0_through_13': ['count'],
        'fifo_pointer_0_through_7': ['wraddr', 'rdaddr'],
        'mode_specific_index_ranges': ['mode', 'index']}
    return SimpleNamespace(RULES=rules), None, None, None


def validate_package_contract(package):
    contracts, _, _, _ = helpers()
    if package.get('proof_mode') != PROOF_MODE:
        raise ValueError('The initialized inductive profile must be explicit')
    if not package['control_evidence'].get('paired_inductive_state_semantics_reviewed'):
        raise ValueError('Initialized induction requires the reviewed four universal lemmas')
    contract = package['event_contract']
    expected_keys = {'profile', 'source_state_bits', 'source_known_initial_bits',
        'source_free_initial_bits', 'event_state_bits', 'event_known_initial_bits',
        'reset_assumptions', 'clock_constraints', 'initialization_domain', 'transition_domain'}
    if (set(contract) != expected_keys or contract['profile'] != PROFILE
            or contract['reset_assumptions'] != [] or contract['clock_constraints'] != []
            or contract['initialization_domain'] != INITIALIZATION_DOMAIN
            or contract['transition_domain'] != TRANSITION_DOMAIN):
        raise ValueError('The original initialized state/input domain differs')
    counts = [contract[key] for key in ('source_state_bits', 'source_known_initial_bits',
        'source_free_initial_bits', 'event_state_bits', 'event_known_initial_bits')]
    if (any(type(value) is not int for value in counts) or not 0 < counts[0] <= 128
            or not 0 <= counts[1] <= counts[0] or counts[2] != counts[0] - counts[1]
            or not counts[3] >= counts[0] or counts[4] != counts[3] - counts[2]):
        raise ValueError('Complete original source/event INIT cardinalities differ')
    descriptor = package['inductive_state_contract']
    if (set(descriptor) != {'profile', 'formula', 'registers', 'golden_source_fingerprint'}
            or descriptor['profile'] != PROFILE or descriptor['formula'] not in contracts.RULES
            or descriptor['registers'] != contracts.RULES[descriptor['formula']]
            or not re.fullmatch(r'[0-9a-f]{64}', descriptor['golden_source_fingerprint'])):
        raise ValueError('A fixed golden-bound reviewed invariant descriptor is required')
    if sum(len(port['bits']) for port in package['ports'].values()
            if port['direction'] == 'output') != package['output_bits']:
        raise ValueError('Every frozen physical output bit must be included')

import hashlib
import json
from pathlib import Path
import subprocess
import shutil
import sys
import artifacts
import issue_preservation as runtime

APPROVED_TABLE_SHA = 'fadfc92a94b37b8a0c13fe3b9b84a7fac69987518cd1c1888eb27c5693d1bf5b'


def validate_bound_package(path, package):
    path = Path(path).resolve(strict=True)
    table = Path(__file__).with_name('paired_inductive_approved_packages.json')
    if hashlib.sha256(table.read_bytes()).hexdigest() != APPROVED_TABLE_SHA:
        raise ValueError('Reviewed initialized-induction package scope changed')
    approved = json.loads(table.read_text())['packages']
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest not in approved:
        raise ValueError('Only the exact four audited initialized-induction packages are supported')
    expected = approved[digest]
    if any(package.get(key) != value for key, value in expected.items()):
        raise ValueError('Audited source, descriptor, full INIT or case identity changed')
    validate_package_contract(package)


def validate_registered_identity(package_path, package):
    import module_formal as public
    root = artifacts.ROOT.resolve(strict=True)
    if public.registered_package(root, package['case_id']) != Path(package_path).resolve(strict=True):
        raise ValueError('The exact new-profile package is not the registered source/case version')
    source = artifacts.safe_path(root, package['source_binding']['source_asset'])
    if artifacts.digest(source) != package['source_binding']['source_sha256']:
        raise ValueError('The actual retained source asset differs from the audited original')


def evaluate_via_packaged(package_path, submission, backend, output, *, control=None,
                          pyslang_path=None, **tools):
    import module_formal as public
    package_path = Path(package_path).resolve(strict=True)
    package = public.load_package(package_path)
    validate_bound_package(package_path, package)
    validate_registered_identity(package_path, package)
    output = Path(output).resolve()
    submission = Path(submission).resolve(strict=True) if submission else None
    if output.exists() or output.is_relative_to(package_path.parent):
        raise ValueError('Use a fresh output outside the module package')
    if backend not in ('open_source', 'commercial'):
        raise ValueError('Use a declared evaluation backend')
    if submission is not None and not submission.is_file():
        raise ValueError('Module evaluation requires a submitted RTL file')
    if (submission is None) == (control is None) or (control is not None and control not in ('positive', 'negative')):
        raise ValueError('Use one submitted design or one explicit calibration control')
    command = [sys.executable, '-B', str(package_path.parent / 'module_formal.py'),
        '--package', str(package_path), '--backend', backend, '--output', str(output)]
    command += ['--submission', str(submission)] if submission else ['--control', control]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    known_tools = {'yosys', 'slang_plugin', 'commercial_executable', 'commercial_runner', 'server', 'timeout'}
    if set(tools) - known_tools:
        raise ValueError('Unknown delegated tool option')
    selected = dict(tools)
    if backend == 'commercial' and selected.get('commercial_executable') in (None, 'lec'):
        selected['commercial_executable'] = 'jg'
    for name in sorted(selected):
        if selected[name] is not None:
            command += ['--' + name.replace('_', '-'), str(selected[name])]
    # The verified package retains all original per-tool budgets and owned
    # cleanup. No new parent timeout truncates a native ownership finally block.
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        universal_newlines=True)
    result_path = output / 'result.json'
    if not result_path.is_file():
        raise ValueError('The verified packaged evaluator did not produce a score receipt')
    result = json.loads(result_path.read_text())
    expected = {'schema': 'rtl_benchls.module_score.v1', 'task_id': package['task_id'],
        'case_id': package['case_id'], 'backend': backend, 'control': control,
        'package_sha256': artifacts.digest(package_path), 'proof_scope': package['scope'],
        'submission_sha256': artifacts.digest(submission) if submission else None}
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError('The actual packaged score has changed source/case/backend/contract bindings')
    score = result.get('benchmark_score')
    expected_code = 2 if score is None else 0 if score == 1 else 1
    if completed.returncode != expected_code:
        raise ValueError('The actual packaged evaluator exit differs from its score receipt')
    (output / 'global_delegate.stdout.log').write_text(completed.stdout)
    (output / 'global_delegate.stderr.log').write_text(completed.stderr)
    runtime.write_json(output / 'global_delegate.json', {
        'actual_command': command, 'returncode': completed.returncode,
        'entrypoint_sha256': artifacts.digest(package_path.parent / 'module_formal.py'),
        'all_package_hashes_checked_before_execution': True,
        'old_global_event_kernel_used': False, 'native_proof_arguments_or_budgets_modified': False})
    return result

def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    if backend not in ('open_source', 'commercial'):
        raise ValueError('Use a declared evaluation backend')
    if control not in ('positive', 'negative', 'submission'):
        raise ValueError('Use a declared evaluation control')
    import module_formal as public
    _public_load_package = public.load_package
    _public_registered_package = public.registered_package
    path = artifacts.safe_path(root, relative)
    package = _public_load_package(path)
    validate_registered_identity(path, package)
    if _public_registered_package(root, package['case_id']) != path:
        raise ValueError('Requested module package is not the registered package')
    if identity and identity != {'task_id': package['task_id'], 'case_id': package['case_id']}:
        raise ValueError('Requested module evaluation identity differs')
    if output.exists() or (control == 'submission' and (submission is None or not submission.is_file())):
        raise ValueError('Use a fresh workspace and a submitted RTL file for submission evaluation')
    output.mkdir(parents=True)
    evaluator = output / 'evaluator'
    evaluator.mkdir()
    for name in [*package['files'], 'package.json']:
        target = artifacts.safe_path(evaluator, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(artifacts.safe_path(path.parent, name), target)
    if control == 'submission':
        shutil.copyfile(submission, output / 'submission.v')
    selected = '--submission submission.v' if control == 'submission' else '--control ' + control
    command = f'python3 -B evaluator/module_formal.py {selected} --backend {backend} --output result'
    if backend == 'open_source':
        command += ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"'
    sequential = True
    defined_output = False
    if defined_output and backend == 'commercial':
        command += ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"'
    if sequential and backend == 'commercial':
        command += ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN" --commercial-executable jg'
    configuration = {'task_id': package['task_id'], 'case_id': package['case_id'], 'backend': backend, 'tool': ('Yosys/Slang checked SEC' if backend == 'open_source' else 'JasperGold SEC') if sequential else 'Yosys/Slang combinational SAT' if backend == 'open_source' else 'Conformal LEC', 'control': control, 'top': package['top'], 'contract': package['scope'], 'commands': [command], 'package_sha256': artifacts.digest(path)}
    if package.get('proof_mode') in ('unconstrained_event_sec', 'complete_event_transition_sec'):
        configuration['tool'] = 'Yosys/Slang global-event SEC' if backend == 'open_source' else 'JasperGold event FPV'
    runtime.write_json(output / 'evaluation.json', configuration)
    configuration['tool'] = 'Yosys initialized inductive-state SEC' if backend == 'open_source' else 'JasperGold original initialized event FPV'
    runtime.write_json(output / 'evaluation.json', configuration)
    return configuration
