"""Gateway for exact reviewed closed-hierarchy four-state packages with protected source context."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import artifacts
import issue_preservation as runtime

_BOUND_PATHS = {}
MODE = 'stateless_resolved_inout_four_state_refinement'
CONTRACT = {'profile': 'stateless_ordinary_inout_drive_and_exact_output_alias_v1',
 'underlying_reference_bit_kernel': {'profile': 'reference_defined_bit_refinement_v1',
                                     'inputs': 'all_defined_unconstrained',
                                     'outputs': 'all_primary_output_bits',
                                     'reference_x': 'per_input_per_bit_dont_care',
                                     'candidate_x': 'reject_where_reference_defined',
                                     'state': 'none',
                                     'nonvacuity': 'exists_input_with_all_reference_outputs_defined'},
 'observations': 'injective_per_bit_Z000_X100_0_110_1_111',
 'outputs': 'every_original_physical_output_and_bidirectional_bit',
 'external_environment': 'every_ordinary_wire_environment_by_equal_drive_composition',
 'inout_reads': 'exact_whole_same_width_physical_output_aliases_with_identical_pin_identity',
 'drivers': 'one_whole_ordinary_module_local_drive_per_driven_pin',
 'reference_definedness': 'all_encoded_reference_outputs_defined_for_every_binary_primary_input',
 'procedures': 'none_in_original_or_candidate',
 'state': 'none',
 'positive_assumptions_added': [],
 'negative': 'actual_SAT_input_replayed_in_every_original_physical_output_and_inout_with_external_Z'}
UNREAD_UNDRIVEN_CONTRACT = {'profile': 'stateless_ordinary_unread_undriven_and_output_alias_v2',
 'underlying_reference_bit_kernel': {'profile': 'reference_defined_bit_refinement_v1',
                                     'inputs': 'all_defined_unconstrained',
                                     'outputs': 'all_primary_output_bits',
                                     'reference_x': 'per_input_per_bit_dont_care',
                                     'candidate_x': 'reject_where_reference_defined',
                                     'state': 'none',
                                     'nonvacuity': 'exists_input_with_all_reference_outputs_defined'},
 'observations': 'injective_per_bit_Z000_X100_0_110_1_111',
 'outputs': 'every_original_physical_output_and_bidirectional_bit',
 'external_environment': 'every_ordinary_wire_environment_by_equal_drive_composition',
 'inout_reads': 'exact_whole_same_width_physical_output_aliases_with_identical_pin_identity',
 'drivers': 'one_whole_ordinary_module_local_drive_per_driven_pin',
 'unread_undriven_pins': 'exact_Z_drive_observation_with_explicit_nonstatic_ordinary_output',
 'reference_definedness': 'all_encoded_reference_outputs_defined_for_every_binary_primary_input',
 'procedures': 'none_in_original_or_candidate',
 'state': 'none',
 'positive_assumptions_added': [],
 'negative': 'actual_SAT_input_replayed_in_every_original_physical_output_and_inout_with_external_Z'}
APPROVED_TABLE_SHA = 'daec73d33c8fad8feba426a7398e91fada5782538cb04b43070f867345791176'


def require(value, message):
    if not value:
        raise ValueError(message)


def validate_bound_package(path, package):
    original_path = Path(path).absolute()
    require(not any(part.is_symlink() for part in [original_path, *original_path.parents]),
            'Descriptor and parent-directory symlinks are unsupported')
    path = original_path.resolve(strict=True)
    table = Path(__file__).with_name('stateless_inout_approved_packages.json')
    require(artifacts.digest(table) == APPROVED_TABLE_SHA,
            'Reviewed immutable-source-context package scope changed')
    approved = json.loads(table.read_text())['packages']
    digest = artifacts.digest(path)
    require(digest in approved and package == approved[digest],
            'Only the exact reviewed original-source package is supported')
    require(package.get('proof_mode') == MODE
            and package['control_evidence']['both_tools_control_pairs_verified'] is True
            and package['control_evidence']['reference_bit_semantics_reviewed'] is True
            and package['control_evidence']['inout_drive_and_alias_semantics_reviewed'] is True
            and package['refinement_contract'] == (UNREAD_UNDRIVEN_CONTRACT if package['case_id'] in ('t1.3.s1p.fdf99270f69625dc0c39',) else CONTRACT)
            and package['source_state_domain'] == {'bits': 0, 'known_initial_bits': 0, 'free_initial_bits': 0}
            and package['task_id'] == '1.3' and 'source_context' not in package
            and package['defines'] == package['source_binding']['defines'] == ['SYNTHESIS=1']
            and any(port['direction'] == 'inout' for port in package['ports'].values())
            and package['output_bits'] == sum(len(port['bits']) for port in package['ports'].values()
                                              if port['direction'] in ('output', 'inout')),
            'Only reviewed no-power-pin original source contexts are supported')
    require(not any(item.is_symlink() for item in path.parent.rglob('*'))
        and {str(item.relative_to(path.parent)) for item in path.parent.rglob('*')
        if item.is_file()} == set(package['files']) | {'package.json'},
        'Complete original context evaluator file membership differs')
    for name, entry in package['files'].items():
        source = artifacts.safe_path(path.parent, name)
        require(not (path.parent / name).is_symlink() and source.stat().st_size == entry['size']
            and artifacts.digest(source) == entry['sha256'], 'Original packaged context or scorer bytes changed')
    _BOUND_PATHS[package['case_id']] = path


def validate_registered_identity(root, package_path, package):
    import module_formal as public
    root = Path(root).resolve(strict=True)
    require(public.registered_package(root, package['case_id'])
            == Path(package_path).resolve(strict=True),
            'The exact new-profile package must be the registered case version')
    source = artifacts.safe_path(root, package['source_binding']['source_asset'])
    require(artifacts.digest(source) == package['source_binding']['source_sha256'],
            'Actual retained source asset differs from the original')


def evaluate_via_packaged(package_path, submission, backend, output, *, control=None,
                          pyslang_path=None, **tools):
    import module_formal as public
    package_path = Path(package_path).resolve(strict=True)
    package = public.load_package(package_path)
    validate_registered_identity(artifacts.ROOT, package_path, package)
    output = Path(output).resolve()
    submission = Path(submission).resolve(strict=True) if submission else None
    require(not output.exists() and not output.is_relative_to(package_path.parent),
            'Use a fresh output outside the module package')
    require(backend in ('open_source', 'commercial'), 'Use a declared evaluation backend')
    require(submission is None or submission.is_file(), 'A submitted RTL file is required')
    require((submission is None) != (control is None)
            and (control is None or control in ('positive', 'negative')),
            'Use one submitted design or one explicit calibration control')
    known_tools = {'yosys', 'slang_plugin', 'commercial_executable', 'commercial_runner', 'server', 'timeout'}
    require(not set(tools) - known_tools, 'Unknown delegated tool option')
    package_digest = artifacts.digest(package_path)
    submission_digest = artifacts.digest(submission) if submission else None
    command = [sys.executable, '-B', str(package_path.parent / 'module_formal.py'),
               '--package', str(package_path), '--backend', backend, '--output', str(output)]
    command += ['--submission', str(submission)] if submission else ['--control', control]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    for name in sorted(tools):
        if tools[name] is not None:
            command += ['--' + name.replace('_', '-'), str(tools[name])]
    # The packaged tool runner owns its original timeout and exact cleanup.
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True)
    result_path = output / 'result.json'
    require(result_path.is_file(), 'The reviewed packaged evaluator produced no score receipt')
    result = json.loads(result_path.read_text())
    expected = {'schema': 'rtl_benchls.module_score.v1', 'task_id': package['task_id'],
                'case_id': package['case_id'], 'backend': backend, 'control': control,
                'package_sha256': package_digest, 'proof_scope': package['scope'],
                'submission_sha256': submission_digest}
    require(all(result.get(key) == value for key, value in expected.items()),
            'Packaged score changed its actual source/case/backend/contract bindings')
    score = result.get('benchmark_score')
    require(score is None or (type(score) is int and score in (0, 1)), 'Invalid score value')
    code = 2 if score is None else 0 if score == 1 else 1
    require(completed.returncode == code, 'Packaged evaluator exit differs from its score')
    public.load_package(package_path, package_digest)
    require(submission is None or artifacts.digest(submission) == submission_digest,
            'Submitted bytes changed while scoring')
    (output / 'global_delegate.stdout.log').write_text(completed.stdout)
    (output / 'global_delegate.stderr.log').write_text(completed.stderr)
    runtime.write_json(output / 'global_delegate.json', {
        'actual_command': command, 'returncode': completed.returncode,
        'entrypoint_sha256': artifacts.digest(package_path.parent / 'module_formal.py'),
        'all_package_hashes_checked_before_execution': True,
        'global_module_namespace_replaced': False,
        'native_arguments_or_budgets_modified': False})
    return result


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    import module_formal as public
    require(backend in ('open_source', 'commercial'), 'Unknown evaluation backend')
    require(control in ('positive', 'negative', 'submission'), 'Unknown evaluation control')
    path = artifacts.safe_path(root, relative)
    package = public.load_package(path)
    validate_registered_identity(root, path, package)
    require(identity is None or identity == {'task_id': package['task_id'], 'case_id': package['case_id']},
            'Requested module evaluation identity differs')
    output = Path(output).resolve()
    require(not output.exists() and not output.is_relative_to(path.parent),
            'Use a fresh workspace outside the module package')
    require((control == 'submission') == (submission is not None),
            'Only submission scoring takes a submitted RTL file')
    require(submission is None or Path(submission).is_file(), 'A submitted RTL file is required')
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
    command += ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"'
    configuration = {'task_id': package['task_id'], 'case_id': package['case_id'],
                     'backend': backend, 'control': control, 'top': package['top'],
                     'contract': package['scope'], 'commands': [command],
                     'package_sha256': artifacts.digest(path),
                     'tool': 'Yosys/Slang reference-defined bit refinement' if backend == 'open_source'
                             else 'Conformal LEC'}
    runtime.write_json(output / 'evaluation.json', configuration)
    return configuration


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public
    table = Path(__file__).with_name('stateless_inout_approved_packages.json')
    require(artifacts.digest(table) == APPROVED_TABLE_SHA, 'Exact reviewed context table changed')
    approved = json.loads(table.read_text())['packages']
    require(any(package == value for value in approved.values()), 'Unknown source-context package metadata')
    path = _BOUND_PATHS.get(package['case_id'])
    if path is None:
        path = public.registered_package(artifacts.ROOT, package['case_id'])
    validate_bound_package(path, package)
    driver = Path(__file__).with_name('source_context_preprocess_api.py')
    require(artifacts.digest(driver) == PREPROCESS_API_SHA, 'Reviewed context preprocessing bridge changed')
    command = [sys.executable, '-B', str(driver), '--package', str(path), '--source', str(source),
        '--output', str(output)]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    if submitted:
        command.append('--submitted')
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if completed.returncode != 0:
        error = public.InvalidSubmission if submitted else ValueError
        raise error('Packaged immutable-context preprocessing rejected the source: ' + completed.stderr[-2000:])
    result = Path(output) / 'preprocessed.sv'
    binding = runtime.read_json(Path(output) / 'source_binding.json')
    require(result.is_file() and binding['input_sha256'] == artifacts.digest(source)
        and binding['preprocessor_version'] == package['preprocessor_version']
        and binding['defines'] == package['defines']
        and binding['ports'] == {name: {'direction': port['direction'], 'width': len(port['bits'])}
                                 for name, port in package['ports'].items()},
        'Exact original physical input/output/inout preprocessing receipt differs')
    return result

PREPROCESS_API_SHA = '803062a0d214f104052aace14e10801b196009b1ee8a242c6df769fed22c8754'
