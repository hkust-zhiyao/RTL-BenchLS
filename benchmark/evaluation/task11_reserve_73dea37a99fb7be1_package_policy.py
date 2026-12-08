"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.1.module.118e66f1bb434b684216': '536725d2c129dd7e43ac0c6b2560075410938a1bc96e2d3e7b0c90000896d843', 't1.1.module.6f4a8049ce61358abd56': 'f7fc95d46554716b061e02a7a945f4a60f24553d47db0865aa512a40c27fa098', 't1.1.module.3ec6dd79e75183ac1a70': '5a1dd615f8e86e9e35f2bb94019f87bf4eb62b6f4acfe39dc01c70e671ea91c1'}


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
    configuration['tool'] = ('Yosys/Slang complete four-state combinational SAT' if backend == 'open_source'
                             else 'JasperGold event FPV')
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
