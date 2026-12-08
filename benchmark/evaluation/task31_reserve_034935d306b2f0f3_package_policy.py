"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.1.review.74ac2fa77f0af0c76d0081c5': 'c32ecc71fd8abb42b83eddbfc5db3d46653c690f63a7fdc940c1a1f2fa8c33ba', 't3.1.review.db717df93b3e3247ce9424f9': '75d5b99bcb502fcd5c48899dd6098e6b57bb06825124880a3a1d81320ef6ab64', 't3.1.review.738848a7009b68e7f127502e': 'aed30dbc966698dc2799fecf02f8fc0998b1e36afe9b0c95b8b705d70269b3d4', 't3.1.review.a83256729e1482717096be73': '3d8ab8d4ec20c20592c0cde1833c85d9428716fbce3915b57b898c1863f37db0', 't3.1.review.14f5699b0d531bf79e3c56d8': 'a7a306531148c279e71ed06abfc1d2f5f82d079e6e7076d9977a99a489b759fc', 't3.1.review.5a7babe258623cae5ba1c57e': '5dff42353b80ff174ffa88d9878a3f17d570787f47179e15f0291a11af38fdf3', 't3.1.review.5b99abe4a2007024c2563a53': '37b17b33e72aa582e8524ffc4afa56e9963d14ee0267de07db24c4fae50af991', 't3.1.review.c64be7ba76a70481d203e68e': 'd5c3a41f64660d0f31c5ee85bd8f3ec63b0a4bf3028b9b9d0bdc90043103c1b1', 't3.1.review.830ceb752d333c120903660b': 'd811cc80d3e3c68c3f073dda8298d567a69982102f3fbcaf40b158a6c2fb37dc'}


def validate_bound_package(path, package):
    files = list(path.parent.rglob('*'))
    if (artifacts.digest(path) != APPROVED.get(package['case_id']) or package['proof_mode'] != 'defined_output_combinational'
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
    configuration['tool'] = ('Yosys/Slang defined-output combinational proof' if backend == 'open_source'
                             else 'Conformal exact whole-output comparison')
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
