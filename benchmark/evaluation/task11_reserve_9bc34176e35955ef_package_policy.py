"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.1.module.010976a84593f48fa770': '6a47cdbb7f8981689caefa569799368914d1e31b700521d30bcc46d6bae9027d', 't1.1.module.61bfab01d2e8cb3ee76b': 'c6ca77e70ff6c2d266b638bde3b3e67ae9313ba9a40f3f74057934c6201f3a3d', 't1.1.module.4b55f6aeee72bb125adf': 'fcea2d4aa7d9c6782a8a3c3770aa82957596cf74badf51e42a3315f2d10c7365', 't1.1.module.18dc5356bdef698f57f1': '344d7c07fe72204abf4dec0866b4660b67df4a66a658432d298c0cb494e6576e', 't1.1.module.d4a7d9533b3e82d2baeb': '35fc226564b05fc8cfb2f79591ec8b794341986ac434f3112e1189c3fa3faf1d', 't1.1.module.44e198c4d522ffa43560': 'e5be15f1ab8330c2d25f4984dca466a4f4dc36884f3f87f974bde8e52b07d765', 't1.1.module.032fd40382d3de6c627a': '7bc6449c7121b29e5ad1c393510203f684d1f137c74482d808b1c9602d983e49', 't1.1.module.182c54fcd8e0654c7589': '8e27321f12f852f26cbc856d6fbd0da4306c8c45dfbe0cb17bea10523dff2bbc', 't1.1.module.ec2cc496ba5e6a1898d6': '6c31d90a1524e4c31c30f4da150eba64c28e088258685523cbcdadd62792ca7f'}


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
