"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.5799674003264f87488': 'fc8b25a8f597d99b87d76daa6d27a6fc13784cba8d92dde3055955814bfa51c0', 't1.3.s1p.ed3619ddf69043e9120': '04b74bfc01003c0e4a2061cbc4c1a89b3d07bf3772c26bd142aed6afa364ca09', 't1.3.s1p.e12f40d6fb5fb16c4a1': 'ffe031622b6449a70f1709595df5a1f8afa3a0d11ca02bd82b164e5e052c9e43', 't1.3.s1p.799813391f105e7c9ba': '028131ae1ff1fdd54ed582c81f867724c9e212e4bad91902af8c5120d2f48058', 't1.3.s1p.b65efc5136255b3a520': '06458f8fdf6aa2eab73996226579d9a14a250890c4c0343e61777cd48e3eb89d', 't1.3.s1p.6adf491763d124cde3d': '8c697458b73d17f41cbd221507859eb1a3313abc9176c00db9a6e07f388035dd', 't1.3.s1p.1703e0f7dba6b55ee0f': '380669ead0cc0cbe2f202bbe30409265304e118a3c921d6cfe4479c587b9ccaf', 't1.3.s1p.8bb0baa8ffc538bbb37': '8e863709d27c51714faad21c238c53e890101cd4dad72be23fa9f46966e59ed7', 't1.3.s1p.959217586f7a4e80181': 'd2f3ab80c35a91932db100c1d7263199cf397e345cf3472c17143c725e81bdcd', 't1.3.s1p.80cde78972fc3eb8a4b': '20168a9c571e4e6ccff0d60ad284a8339ba76cd1a72b155a76fb0f674c24ffa7', 't1.3.s1p.5fc923fffba4f461659': '53fb162447627620de1bc912a5f7a2dc1d0276aaf80d30a31fa1056a2f242738', 't1.3.s1p.800de8e6bc16a145241': '8f107a69c16a911a30d0bec13f9eee3fe357c1f5932163ce2204c1ae07dd7839', 't1.3.s1p.3703b2e1359199f3d25': '17a7c758e2abaa5d55f7e6eeef11783c3f4b0b06dab4664b376bac4c00b97356', 't1.3.s1p.2b0060f4d8a56f0ec84': 'b98269f964ada09e20cf94a534c32f6390c8fcaab4fe6c3f02c3bbe32b215534', 't1.3.s1p.70bddd49c4941b3da36': '43e22bb91e0cf856c4185b33c74cf3cf867f8b218b59e6fc75d57979eb2113ef', 't1.3.s1p.5fc5e268bd5ea826bd2': '3369fd368f5ed347e42bc3803a232c336e98684816e6639644f24e97d1408a3b', 't1.3.s1p.ad2f6a9e32145832ea8': '7ae04b5fa2b6b812efe5036a7b4726afeefbf0d1b6beed5c5d341939575e9933', 't1.3.s1p.5e5f250f4986d91c94e': '65c6f84a2870f0541e50087d1962775ff51117c94b34d29c2643fa74630ee1ac', 't1.3.s1p.98f460c3275cdfa9ba6': 'e7a9debfb34f2d2b95d325c4c95d8b928aa9329c0dd263d59d0dc4f934874b8e', 't1.3.s1p.47aa2bb6103b023b7b7': '39f678ef9a7d6aa18805cb70ba0cca18dea27d8e962ff7cb1b28b8921a2d10f7', 't1.3.s1p.0a96f9452501d427acf': 'a5e4112609d555554a1847fe4abec7ca3c3cc04926439bad9d5d65d788841694', 't1.3.s1p.18a288b1ca2a156a278': 'a4e521169d942e6ac255964cf69d59f0ca8241eebf6c89a1ec8791f27cf90390', 't1.3.s1p.59c691f1486a84afaff': '64d3f8fef2df932b9e8286d85917f80ddae64ef18fcdaf6b7b28bd0253dac689', 't1.3.s1p.279fb6a690dffe5000f': '48d459f46293d09a7f62d01b26acb046c683299238951a48fe673745b90eaed1', 't1.3.s1p.2e9fd595f831ac67fd2': 'aa1ee482ff35d373f51eb314840478e302271a9382c2d93aede902c795caf93c', 't1.3.s1p.a9b111c1cb984335a58': '082295520cddecafb8e1f6550a480c36142185a674c80714f8111b633ff3fb5f'}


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
