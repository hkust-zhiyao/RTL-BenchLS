"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.6daff9bfbca7f0c6c83': 'bf13193909d4bd9211063622f664cdf90f1e290c780994afaf2b0d784276b5ad', 't1.3.s1p.efbc98720e8d2d01f7f': 'c429afd9094c6677db8ffd635fcd17df7515673ebd506eb57a519a8b403a0153', 't1.3.s1p.6b2d0807650486ea6fd': '245ba69be74ee39ed902f61b05ebd54491883bced869b3b474d2957ca21be340', 't1.3.s1p.8dddb89bef6f56133fa': 'd82feccfec177777cda2683e82bbb4702d0e7b7e7d976c1229e9a6ec7ccc30c4', 't1.3.s1p.0c9705f27d8d716b3c6': 'fed9c6d3197c26d33baf1b9c74d94d4bcbbf5eb98ae5e4596c2f86d3b3ff8c5c', 't1.3.s1p.c28cdc3f95e667f2577': 'db18467e2f17b7c319ed760de81c90780204d4a790f626a93b0097bcf8d7e40a', 't1.3.s1p.3ca78687cecc5aafb29': '3073d5303f14eb149485644c235ca101fdcdf108d4500240a206c7176c36a27d'}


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
