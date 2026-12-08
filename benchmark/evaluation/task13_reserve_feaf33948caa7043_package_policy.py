"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.00816739a8f42b8d511': '1c4e454238923daf43c87d25ae9a26d219b4f5c2f370d10d033680d731839a2a', 't1.3.s1p.8d052a4c9cee9d4bec1': 'd82f1916032be3fdd3b19589a86483a2230548dd1c99954d899c587d88945d7c', 't1.3.s1p.6dece6cf691159c3163': '501c4ff568bea14e23cf4248c623a41420aaf97daa6e3f0ad1c1641694df9686', 't1.3.s1p.39463389e4404d343c5': 'ce737344f87007d1dfba331aa3509609e6429e6c68b65fcde6e37be7575e9725', 't1.3.s1p.4a7ba72dae136e9590a': '35d5dd5ce67e827245516d93714eb2e5c40f3702d8a2183b875e4a5f63e68b88', 't1.3.s1p.251183288f06a152a70': '80f87da7a21a866509120c34588f01d235fba39754e7f81c20de400519b3b5f7', 't1.3.s1p.3a543759bcc47614262': '52c397f60c8e49d51e7034ceea6870ae06d5c4f2400344c683056a3f60ad8cd2', 't1.3.s1p.adea3293e4ef0a6749d': '5ed0c3e9d0844af5ee85ebe6c31552de3768cf8612ecf93a88b521e0730d8012'}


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
