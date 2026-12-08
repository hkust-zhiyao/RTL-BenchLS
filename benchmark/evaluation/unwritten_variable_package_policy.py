"""Gateway for exact reviewed unwritten-variable sequential packages."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import artifacts
import issue_preservation as runtime

MODE = 'matched_procedure_unwritten_endpoint_four_state_bisimulation'
CONTRACT = {'profile': 'matched_primary_edge_NBA_unwritten_endpoint_four_state_v1',
 'underlying_unbounded_kernel': {'profile': 'matched_primary_edge_nba_bisimulation_v5',
                                 'state_relation': 'identity_on_every_original_procedurally_written_bit',
                                 'source_initialization': 'all_original_state_bits_free',
                                 'inputs': 'all_binary_primary_input_values_unconstrained',
                                 'events': 'identical_scalar_primary_edge_sensitivities_per_state_bit',
                                 'maximum_original_primary_sensitivity_events_per_procedure': 3,
                                 'procedures': 'disjoint_original_variable_owners_with_whole_or_packed_nonblocking_writes',
                                 'case_statements': 'plain_ordered_known_integral_labels_whole_binary_selectors_no_Z_constants',
                                 'positive': 'universal_complete_update_and_physical_observation_equality',
                                 'negative': 'physical_one_event_counterexample_and_original_RTL_replay',
                                 'undefined_domain': 'hold_without_negative_credit',
                                 'positive_input_clock_reset_assumptions': [],
                                 'scope': 'at_most_512_original_state_bits_no_initializers_or_delays'},
 'static_endpoints': 'unread_uninitialized_wire_or_unwritten_four_state_variable_or_exact_width_literal',
 'reference_static_endpoint_values': 'original_Z_nets_and_original_X_unwritten_variables',
 'observations': 'injective_per_bit_Z000_X100_0_110_1_111',
 'physical_outputs': 'every_original_physical_output_observed',
 'state_relation': 'identity_on_every_original_procedurally_written_bit',
 'initialization': 'all_original_procedural_state_bits_free',
 'positive_input_clock_reset_assumptions': [],
 'negative': 'exact_SAT_seed_replayed_in_every_original_physical_output_and_register'}
APPROVED_TABLE_SHA = '4115a0c59db02c3e1c71b30a42b0af2e96fcf60ce47e727fe6b9f96124f2a8b9'


def require(value, message):
    if not value:
        raise ValueError(message)


def validate_bound_package(path, package):
    path = Path(path).resolve(strict=True)
    table = Path(__file__).with_name('unwritten_variable_approved_packages.json')
    require(artifacts.digest(table) == APPROVED_TABLE_SHA,
            'Reviewed root-confirmed package scope changed')
    approved = json.loads(table.read_text())['packages']
    digest = artifacts.digest(path)
    require(digest in approved and package == approved[digest],
            'Only the exact reviewed original-source package is supported')
    require(package.get('proof_mode') == MODE
            and package['control_evidence']['both_tools_control_pairs_verified'] is True
            and package['control_evidence']['procedural_bisimulation_reviewed'] is True
            and package['bisimulation_contract'] == CONTRACT
            and package['control_evidence']['static_net_observation_semantics_reviewed'] is True
            and 0 < package['source_state_domain']['bits'] <= 512
            and package['source_state_domain'] == {'bits':package['source_state_domain']['bits'],
                'known_initial_bits':0,'free_initial_bits':package['source_state_domain']['bits']}
            and package['task_id'] in ('1.1', '1.3')
            and package['defines'] == package['source_binding']['defines']
                == {'1.1': [], '1.3': ['SYNTHESIS=1']}[package['task_id']]
            and 'source_context' not in package,
            'Exact original source, matched-procedure theorem and fresh both-tool controls are required')

    require(not any(item.is_symlink() for item in path.parent.rglob('*'))
        and {str(item.relative_to(path.parent)) for item in path.parent.rglob('*') if item.is_file()}
            == set(package['files']) | {'package.json'}, 'Exact ordinary evaluator file membership changed')
    for name, entry in package['files'].items():
        selected = artifacts.safe_path(path.parent, name)
        require(selected.stat().st_size == entry['size'] and artifacts.digest(selected) == entry['sha256'],
            'Original source or qualified root-confirm runtime bytes changed')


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
                     'tool': 'Yosys complete procedural bisimulation' if backend == 'open_source'
                             else 'Conformal LEC'}
    runtime.write_json(output / 'evaluation.json', configuration)
    return configuration
