"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t2.1.review.c42bb767fbc87502da674398': '000091598c6a77517df714605375acf05cbaeeebd0a959ecb804d3e313eabad2', 't2.1.review.526ef3e92236df26963f33e1': '5cc370e1668502b2e5fa60794d543b7f3aca9316e5e99d11d47580267b42abcf', 't2.1.review.ec3c848522b6654c436a6b4b': '8af14b7d12aa501e5fc15788af843fe83ae57e5a17fcf4c85d300e7bfebf7ec9', 't2.1.review.c0f6cc3478c5c0ab3ff3609e': '082d978af6e9e6ad7aa21447e832826eaf2c7a43b6500843148a60060ac2571b', 't2.1.review.dd1f6624e26bcbfa388c1125': '5f54a03106591f7fc9740596879c994b8cff300f3cae9d8258b5ea78d39b5975', 't2.1.review.611fde34afce7a183bacdce0': '370eef570cdabda3060ab4b575903aaf0c61aef1701c6dd4b3bdd2d33f14659a'}


def validate_bound_package(path, package):
    files = list(path.parent.rglob('*'))
    if (artifacts.digest(path) != APPROVED.get(package['case_id']) or package['proof_mode'] != 'complete_event_transition_sec'
            or any(item.is_symlink() for item in files)
            or {str(item.relative_to(path.parent)) for item in files if item.is_file()}
            != set(package['files']) | {'package.json'}):
        raise ValueError('The reviewed declaration evaluator or its file membership changed')


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public

    path = public.registered_package(artifacts.ROOT, package['case_id'])
    public.load_package(path, APPROVED[package['case_id']])
    command = [sys.executable, '-B', str(path.parent / 'module_formal.py'),
               '--package', str(path), '--preprocess', str(Path(source).resolve(strict=True)),
               '--output', str(Path(output).resolve())]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    if submitted:
        command.append('--submitted')
    checked = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if checked.returncode:
        error = public.InvalidSubmission if checked.returncode == 1 and submitted else ValueError
        raise error(checked.stderr[-2000:])
    return Path(output) / 'preprocessed.sv'


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = common_stage(root, relative, backend, control, output, submission, identity)
    configuration['tool'] = ('Yosys/Slang complete-event transition SEC' if backend == 'open_source'
                             else 'JasperGold exact generated event-property replay')
    if backend == 'commercial':
        configuration['commands'][0] += ' --commercial-executable jg'
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
