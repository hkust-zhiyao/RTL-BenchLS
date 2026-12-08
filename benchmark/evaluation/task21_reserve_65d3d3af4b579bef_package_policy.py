"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t2.1.review.9149d632b0a8935fb56d3fe0': '8bed9c202b512d970dee8b791ebb56cfa81c8eebfe71fe66e17a40dc47748cd0', 't2.1.review.d32b16fc52f4597b6a7d8144': 'e1d11c097feeea1b94c9bbf03c4ad77e5f8cbdcd3b1902a8dcd3dc037a06c827', 't2.1.review.c54d426936c0df7b5674b5b0': 'cb7d761c7c54bd77eeabe6f46c65e590f6d6fafd699eb0da7cd75ccddc13e731', 't2.1.review.a21b02ddf7f655d66d9965b5': '7f1885413d1db97349e80ffa5b010c0cfb654e7e807c59c2f028e48bc38d574f', 't2.1.review.88e47d2c80c9edf26cfd37c8': 'f4457d5ab7a2b4d458b68166a49573a900d5901c69fc0b828dfddf13d345d17b', 't2.1.review.fcff972642470e51b656b72f': '1ff930a777e375b90e0d20dee59b434f2db10b4c3597fca63fa8839ffd02e441', 't2.1.review.cebedc014a61d742f1e2c676': '0f91963655c92a90425165cbe52d3c5dd659341acb110c16a22b9f40e747cc8f', 't2.1.review.c00c0568ebcdb1fb93f8e20f': '76676e2a26fbfd4b997d23323640e62c4022f815afdc83b57e9e9d8332229303', 't2.1.review.67c7aa1ce53cfa449210ad9a': '9d653f8ac02edfafb8180ef00f95bd472d1935ae3a0892b2e09175221c672195', 't2.1.review.e23d826bb3682dfc3066cdfd': '3b56fe8a254bb1d2710f5f32b7facbd3fc9934826cea1123cea5cdd26295e6c4', 't2.1.review.7c837ec7fb25d7acde898609': '44ff036d097eb4f30fe7958b39a3ce8e5dcc39062c32292ca5b7113da7ab6d77', 't2.1.review.48d850e7dc42e42a5a05c522': '3cfd3ad65fcb25d5be32d50c515d1935a6de0d123028792bdbc4943e0ccd9d6a'}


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
