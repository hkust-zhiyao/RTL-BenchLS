"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.5ca863c3b28901a1595': 'f276d610c2e3211ea9946b20a4fea825e8e6d0f26939776d0cfc1181f6704af8', 't1.3.s1p.bc599077c2a877b04ce': '5454bcaf3224c61bf5e21a241dbb394f021588f0cedceb5d8d8a493aee79e256', 't1.3.s1p.0cc022ea34740f8c5b7': '2b66978e0a99895e0f8756b473b7d671e7db3aab6c2a3f4a8a840189021c7e92', 't1.3.s1p.dca7e274d1a2c7e51a0': 'ed467e8ef9b62c709b6583e8617ae2c17c23ad2542e0654a401b8fcb9e43425f', 't1.3.s1p.b7c9da190f1d30ee01b': 'd398e3fcdca1ff71862ee4f834ceb1ff5ad0afbc9420827ce0e2a0c68c2a322c', 't1.3.s1p.b0cdb85ad1923901a8e': '7d5cb1fe2ba68ae57a7140f44866ff5512109fc8cffcfe59f4e148a27a884901', 't1.3.s1p.69d63810cd47ceb86de': '2733324c073d91d3c6779a13b485cf9e734701a1ee99a44cd91df0ae58a66d36', 't1.3.s1p.357cd6b5722638e827a': 'ff8f92052923f9a55bd14dcd836be7cd9052bb1df92e65c7e29e8f2f8c0677ef'}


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
