"""Gateway for exact reviewed stateless RTL packages with protected source context."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import artifacts
import issue_preservation as runtime

_BOUND_PATHS = {}
MODE = 'reference_defined_refinement'
APPROVED_TABLE_SHA = '07bdc13ea29c7138b04bf83f91dedf46eae38ed11972764b7b0b7ce0373144d3'


def require(value, message):
    if not value:
        raise ValueError(message)


def validate_bound_package(path, package):
    original_path = Path(path).absolute()
    require(not any(part.is_symlink() for part in [original_path, *original_path.parents]),
            'Descriptor and parent-directory symlinks are unsupported')
    path = original_path.resolve(strict=True)
    table = Path(__file__).with_name('source_context_approved_packages.json')
    require(artifacts.digest(table) == APPROVED_TABLE_SHA,
            'Reviewed immutable-source-context package scope changed')
    approved = json.loads(table.read_text())['packages']
    digest = artifacts.digest(path)
    require(digest in approved and package == approved[digest],
            'Only the exact reviewed original-source package is supported')
    require(package.get('proof_mode') in (MODE, 'static_carry_four_state_refinement') and (package.get('proof_mode') != 'static_carry_four_state_refinement' or package['control_evidence'].get('static_carry_semantics_reviewed') is True)
            and package['control_evidence']['both_tools_control_pairs_verified'] is True
            and package['control_evidence']['reference_bit_semantics_reviewed'] is True
            and package['source_context']['schema'] == 'rtl_benchls.immutable_source_context.v1'
            and package['source_context']['policy'] == 'immutable_dependency_rtl'
            and package['defines'] == package['source_context']['defines'] == ['SYNTHESIS=1'],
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
    legacy_rejection = (
        'proof_scope' not in result
        and package.get('project_repair_contract', {}).get('schema') == 'rtl_benchls.six_file_project_repair.v1'
        and package.get('proof_mode') == 'complete_event_transition_sec'
        and package['task_id'] in ('3.2c', '3.4')
        and submission is not None
        and result.get('status') == 'invalid_submission'
        and type(result.get('benchmark_score')) is int
        and result['benchmark_score'] == 0
        and result.get('behavior_preservation') == 'not_run_invalid_source_or_interface'
        and 'assembled_unit_sha256' in result
        and result['assembled_unit_sha256'] is None
        and isinstance(result.get('error'), str)
        and bool(result['error'])
    )
    # The immutable six-file wrapper can reject input before constructing the
    # formal unit. That path has no proof scope and still binds every identity.
    if legacy_rejection:
        del expected['proof_scope']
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
        'legacy_six_file_rejection_without_proof': legacy_rejection,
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
    table = Path(__file__).with_name('source_context_approved_packages.json')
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
        and binding['immutable_context']['context_preprocessed_independently'] is True
        and binding['immutable_context']['models'] == {row['module']: row['sha256']
            for row in package['source_context']['models']}, 'Immutable context preprocessing receipt differs')
    return result

PREPROCESS_API_SHA = '803062a0d214f104052aace14e10801b196009b1ee8a242c6df769fed22c8754'
