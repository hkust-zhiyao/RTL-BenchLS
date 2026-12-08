"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.aa06d4ea1ff3170eeae': '41dc7fd9d9521db2b62363230467f66520dc17e4c1cfd6d2238a4933b813e991', 't1.3.s1p.5c127ecd1671d076bca': 'c3638e6f9a095efcce5195dccf9cebf9b135d8786cf775fa0f9feeabcc75b8d6', 't1.3.s1p.af2577bcdfb6f8c0f75': 'b79b8216961cdd09f6aa6edd77e09b94d12d380c08fe90b3e50a0dae73642d51', 't1.3.s1p.7aa8e55893b6ebdb9eb': 'a872bb28fab0f86b2d1f8528b5b341410b42e7a03c72409af8f52796dbe296bf', 't1.3.s1p.60d5eacc746f5891b17': '5b32a92ae7e9d8058634363649383da7e8570151051b8af0e52cf785b9d21ba1', 't1.3.s1p.06593aef67b3e9979dc': 'a4ba7b45a5a12a6296c12e6107f39df207affb5a173d0872edb729b10db400f9', 't1.3.s1p.1684b2f120fa0947597': '3777342e5b5668465b23c34fbc39c7d3a574e19cd406e4477f62cc9c9185f6bc', 't1.3.s1p.4b62115b81ac2b6290a': 'f5b36735f2ea938f856abeaef0816cfdb5ee2e0df5f8df0f942545bba12e73be', 't1.3.s1p.6dd5da5c6d400d2da6c': 'd369dd922226b08fcb315241f3d2166f95e26088bca3952e1a67e3fe40906564', 't1.3.s1p.5d53f6f172cba48c0e3': '51ee3408823838ac7ec32273bd8ff74a9d8ff08c0e1297bc798d5fd12cd16bf3', 't1.3.s1p.dbc20ffe83f367d3036': '0638ffebedacba135ea5e0dc87621f59c01130988563e9fa24f1a60ba13c0ab5', 't1.3.s1p.c3b28caf00e709e2e8d': 'e997001b68d564f2b28a93e95157714fd9ef4fde2f6220b009255d7bb3f95467', 't1.3.s1p.f9e13573e403b838c75': '2b398385a8cb008b495682a38de9451c23740a6a4c3f54bcb677585b4aa98dc8', 't1.3.s1p.b8ac850ddcd05bd3dc7': '6ec8a8183ec5691dfc9922e2ed991d20820437d10d052510dba846084e7c5feb', 't1.3.s1p.03ce4271f46f9d2f511': '090cef106814e2132abd687f80ef89e37aeff4455d5bb2793ce28b091e93a11d', 't1.3.s1p.f9ba472dd3e1342d9b5': 'd8d7fff45f0dc625eb8c196915627614f251d52d79dade3e81ab0127eb18ae8d', 't1.3.s1p.42d2fa00b9fb634a1ef': '806dcf1bdf5fa86f387732fcb03c78b4b610eab2a37d4e5e5cdb3b2b8c83fa21', 't1.3.s1p.a928aca73cde20ca4f6': '7d160ea5d306a266370d2e59c460e76dacd0423e1ed3790c55c356b2ae8a67d4', 't1.3.s1p.e2702d4d0676c3c7402': '112ae44d9c1ce7df3f855ff008dff908c84e0b6e51414004b26872e4fa34a51d', 't1.3.s1p.687b298f42f987f80f1': '6504e080231a66eec348b4479c9b8eb1fc5311d63aec27288b1a0441c05293c7', 't1.3.s1p.ab82abcdc3b73ed0883': 'c10d61581d2c652cbf7364d1467067a9365de43835155ec3817c9ee706cfd447', 't1.3.s1p.72fbf3e5de885aff4b6': '86902ef8554f2e735256b617f21416134035ad6416fb3bce1c50d565f3070d12', 't1.3.s1p.2cee122e729fda619b8': 'b0571c5dbca1e7e75b3301f3e702c2c425dde304b8d115ae52ddb8ee08430127', 't1.3.s1p.c533dc5babb0e0c5e70': '3a6b57667e08b5698fab4583948cac4a2aacaf93e73116d253f4445048bde627'}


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
