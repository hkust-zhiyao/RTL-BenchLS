"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t2.1.review.3e21280937320534230a1616': '840b829974e551712f80bd3ccaf96689d0447941ffb799ec12c357ce96996c52', 't2.1.review.84bb1eff26877ed7484616c7': '3888122d43e9ea41b8eb361353f3da68aadbc8a25434df0e3bbb609efc53a38b', 't2.1.review.24f8b2e51a46c5089aa04266': 'dd9a9621b288375399118763be0be1b62601486f1abbb5efebbdd288d3f03e95', 't2.1.review.fdab13a3816d5294b07921c1': 'd291e70ae5db40c1aabd5e4224fff77427ee54e269cdbbd6c11b2bb81977cec5', 't2.1.review.e5f6bf26124d181c7dee7667': '067300b3bce37203315a33e84d7bf0ccd1a8b8239f081f60a676fec88b499222', 't2.1.review.997fc7d1c2e0d35640123d1f': 'a69a0290b08697bbdb2ef145cc8241e143d2b34aa8f7f353f12dceacb5f92862', 't2.1.review.1a213c08c361c5290938dc9b': '953834e2b21f2b038a9ba4a92bcc0a4b98f158cc549358dad0a3cc1742f2c4c5', 't2.1.review.67c09ea0b59c14bf038c597e': '1afdc77bcf55c4727bffd67da6840b8d5114ff2d63a60e7a2d9799cfacf9cd18', 't2.1.review.2ed07c98219674046c96bd54': '4824fc94273ac086c52610c665a72d64309a70e4227da4aba353f1edc2e124f5', 't2.1.review.596b83c9f4d60f19eca6a327': '937e8ec90c466857bfa313922fa5a3821fd5c51db0aeba954d7fe796ca52eb84', 't2.1.review.63362452af6e04096abf3030': '51a7dd4acfb3ed41319e216d94c34639db90375df48ff4b6cc32f84c5315fee1', 't2.1.review.96438187445148ca7727101a': '43193eadd265f2ace45195206b58c7f8000eb88e60d8fc67b28a1c18e6201f26', 't2.1.review.38d4581563f5b70feb2164e9': 'd187bae90abba129d1f1a68f5bee4f3a851e1417e1ee2c264338d4b2c232b32f', 't2.1.review.1ba0e961b605220e564ec5a0': '7406ae1caf5a399cb7d08415b2b5ed1008cc18c9520ee8e8e3fc76071dc64220', 't2.1.review.cb34c1ebbb1cfb4288b92f5f': '540bc72c70fa53c9ff7b3747d63e8a889b8354dd3663e1ceb165631e212a3265', 't2.1.review.73ff3572943c1a76107cb2ab': '02659b33592ffb7225582433abff169ab41022393fef8088ced8067f130293da'}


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
