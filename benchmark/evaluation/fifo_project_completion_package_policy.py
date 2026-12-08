"""Gateway for exact reviewed generic complete-event module package versions."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import artifacts
import issue_preservation as runtime

MODE = 'complete_event_transition_sec'
APPROVED_TABLE_SHA = 'd34b9980ed13a4839f8721dc71c95252ec3c259aa858c882816b13d4e85c9f58'


def require(value, message):
    if not value:
        raise ValueError(message)


def validate_bound_package(path, package):
    path = Path(path).resolve(strict=True)
    table = Path(__file__).with_name('fifo_project_completion_approved_packages.json')
    require(artifacts.digest(table) == APPROVED_TABLE_SHA,
            'Reviewed generic complete-event package scope changed')
    approved = json.loads(table.read_text())['packages']
    digest = artifacts.digest(path)
    require(digest in approved and package == approved[digest],
            'Only the exact reviewed original-source package is supported')
    require(package.get('proof_mode') == MODE
            and package['control_evidence']['both_tools_control_pairs_verified'] is True
            and package['control_evidence']['complete_event_transition_reviewed'] is True
            and package['event_contract']['profile'] == 'complete_event_transition_sec_v1',
            'Actual generic complete-event source and native controls must be reviewed')


def validate_registered_identity(root, package_path, package):
    import module_formal as public
    root = Path(root).resolve(strict=True)
    require(public.registered_package(root, package['case_id'])
            == Path(package_path).resolve(strict=True),
            'The exact new-profile package must be the registered case version')
    source = artifacts.safe_path(root, package['source_binding']['source_asset'])
    require(artifacts.digest(source) == package['source_binding']['source_sha256'],
            'Actual retained source asset differs from the original')


def validate_returned_result(result, package, package_digest, backend, control,
                             submission_digest, collected_digest):
    expected = {'schema': 'rtl_benchls.module_score.v1', 'task_id': package['task_id'],
                'case_id': package['case_id'], 'backend': backend, 'control': control,
                'package_sha256': package_digest}
    require(all(result.get(key) == value for key, value in expected.items()),
            'Completion score changed its actual case/backend/package binding')
    require(result.get('status') in ['scored', 'hold', 'invalid_submission'], 'Unknown completion status')
    if result.get('status') == 'scored':
        require(type(result.get('benchmark_score')) is int and result['benchmark_score'] in [0, 1], 'Scored completion needs an integer score')
        require(result.get('behavior_preservation') == ('equivalent' if result['benchmark_score'] else 'non_equivalent'), 'Completion verdict and score disagree')
    if result.get('status') == 'hold':
        require(result.get('benchmark_score') is None, 'A held completion cannot earn a score')
    if result.get('status') == 'invalid_submission':
        require(control is None and submission_digest is not None,
                'Only an actual submitted completion may fail its interface')
        require(type(result.get('benchmark_score')) is int and result.get('benchmark_score') == 0
                and result.get('behavior_preservation') == 'not_run_invalid_source_or_interface'
                and isinstance(result.get('error'), str) and bool(result['error']),
                'Invalid completion must fail closed before formal scoring')
        return
    require(result.get('proof_scope') == package['scope'], 'Completion proof scope changed')
    require(result.get('submission_sha256') == collected_digest,
            'Completion score must bind the original target collection')
    if submission_digest is not None:
        require(result.get('submitted_file_sha256') == submission_digest,
                'Completion score must bind the caller original submitted bytes')


def collected_digest_for(package_path, package, submission):
    if submission is None:
        return None
    import importlib.util
    helper = Path(__file__).with_name('fifo_project_completion_collection.py')
    require(artifacts.digest(helper) == 'd6592c45572024943dbb11531d20d36f4b2a0c9e70cf55c5f867e4ec8bc2ad8c', 'Original completion collector changed')
    specification = importlib.util.spec_from_file_location('_exact_FIFO_completion_collector', helper)
    collector = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(collector)
    contract = package['project_completion_contract']
    require(not contract.get('pinned_headers'), 'This exact FIFO family has no include expansion')
    context = artifacts.safe_path(package_path.parent, 'fixed_project/' + contract['target_path'])
    return hashlib.sha256(collector.collect_target(context.read_text(), submission.read_text(),
                                                 package['top']).encode()).hexdigest()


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
    collected_digest = collected_digest_for(package_path, package, submission) if result.get('status') != 'invalid_submission' else None
    validate_returned_result(result, package, package_digest, backend, control, submission_digest, collected_digest)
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
    if backend == 'commercial':
        command += ' --commercial-executable jg'
    configuration = {'task_id': package['task_id'], 'case_id': package['case_id'],
                     'backend': backend, 'control': control, 'top': package['top'],
                     'contract': package['scope'], 'commands': [command],
                     'package_sha256': artifacts.digest(path),
                     'tool': 'Yosys/Slang complete-event SEC' if backend == 'open_source'
                             else 'JasperGold event FPV'}
    runtime.write_json(output / 'evaluation.json', configuration)
    return configuration
