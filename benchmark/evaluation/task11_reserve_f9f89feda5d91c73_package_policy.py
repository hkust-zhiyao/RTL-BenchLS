"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.1.module.18c32204da7741bdb72c': '325e9d3bdee951a9a5239a49376f569ef55cdefe361af4b84f6ade705730baa1', 't1.1.module.beeecbe87b34dbc410ad': '52e118d0562872beb3b63129f323879b1b66161760c0019ccc9f12bd16508d97', 't1.1.module.92b6ee6a3b8e30e6d7f0': '6f61d8a79b697dff6668b74b228e70b8289d56f109a6276a58a1c723ce27bffd', 't1.1.module.3a8b7b97ec06aa00928e': '8942dcdad53b1b303ec95f8448e47bea012759f8f457dc0b15aa2ed5ce0f656d', 't1.1.module.cf12b65e4b7dab3fe3d7': '66b41a42eddf702247c077d9b54429b22316d07bb0470f779582ab47f19beecc', 't1.1.module.6921f59282da8a10c2ea': '38fea576284e180ee321a78d88cdc026e4a12daa2cb6672828fbee773adafdf4', 't1.1.module.dd1b391bd5fccffc3242': 'b91d297c6dbd9c87296b059e242bf9055cf3127610e8b34085b410f4c600f9e7', 't1.1.module.1449bdb54a1f27755c80': 'a87e5c2c4ad06e38eb0971dfecaa540c79cd37a863930134782aee815625cd6b'}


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
