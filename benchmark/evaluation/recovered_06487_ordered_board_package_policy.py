"""Route the exact reviewed Nexys board package through common module scoring."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged, stage_bound_package as common_stage


APPROVED = '9cf449904191a8a4c6c1ab7c5e4f312ea5bcd58b0f17464bd1a595c7119b884b'


def validate_bound_package(path, package):
    path = Path(path)
    if (artifacts.digest(path) != APPROVED or package['proof_mode'] != 'complete_event_transition_sec'
            or package['control_evidence']['closed_named_jaspergold_queue_controls'] != 5):
        raise ValueError('Only the exact reviewed Nexys board package is supported')
    members = list(path.parent.rglob('*'))
    if (any(item.is_symlink() for item in members) or {
            str(item.relative_to(path.parent)) for item in members if item.is_file()
    } != set(package['files']) | {'package.json'}):
        raise ValueError('The original-source board package file membership changed')


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public

    output = Path(output)
    path = public.registered_package(artifacts.ROOT, package['case_id'])
    validate_bound_package(path, package)
    command = [sys.executable, '-B', str(path.parent / 'module_formal.py'), '--package', str(path),
               '--preprocess', str(source), '--output', str(output)]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=130)
    if completed.returncode != 0:
        error = public.InvalidSubmission if submitted and completed.returncode != 3 else ValueError
        raise error(completed.stderr[-2000:])
    receipt = runtime.read_json(output / 'source_binding.json')
    preprocessed = output / 'preprocessed.sv'
    frozen = {model['module']: model['sha256'] for model in package['source_context']['models']}
    if (receipt['input_sha256'] != artifacts.digest(Path(source))
            or receipt['preprocessed_sha256'] != artifacts.digest(preprocessed)
            or receipt['immutable_context']['models'] != frozen
            or receipt['immutable_context']['original_compilation_order_preserved'] is not True):
        raise ValueError('Preprocessing changed the original board context')
    return preprocessed


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = common_stage(root, relative, backend, control, output,
                                 submission=submission, identity=identity)
    configuration['commands'][0] = configuration['commands'][0].removesuffix(
        ' --slang-plugin "$RTL_BENCHLS_SLANG_PLUGIN"')
    configuration['tool'] = ('Icarus ordered four-state event program and physical replay'
                             if backend == 'open_source' else 'Source-bound JasperGold property replay')
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
