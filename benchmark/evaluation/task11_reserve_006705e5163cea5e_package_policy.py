"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.1.module.318b0a7268a2b19fd2cb': 'b0377dc4311dab7978c1eca2f516e55f1fc8979c122048a1c32438df4959d49a', 't1.1.module.088080fd8603c2d1aa9a': '1d514ea27cb2a18ca58f7088a3177eeb34fd57dc0c6d3dc6bbc4785c64f8b108', 't1.1.module.fcdae9385f685e53599f': '6801ab46801c0cf39ef954bb9bfdc02a06c7e554f2cfd96481fd0b4f7fd0a89c', 't1.1.module.9d1b46d7447c469e11d9': 'adbd48bf43a7d124c447033555dc7ee82ebfb6bffa059f62d1ef7a9d3f68d7d6', 't1.1.module.235635f36d5d6e30dadf': '48956ba6b3a49940b676bf896f9f5d5bfa12b7dfac1e120a2f9205958f109573', 't1.1.module.b4363aa94ddc0c67b053': 'bcd8ff8588bfda994e7dd9e7c6975310c1a62979c41d0f44dd0f93cafef85a79', 't1.1.module.943c8e5bdf63b336493e': 'ec484c787e13c39f106e4c0278ebacc9ca126baa93e8c736c6b3a021171b8825', 't1.1.module.a4de65bdfe4124a4094f': '833507102e2a0d15388e2c208ad077f937d63fc225f280146776e2e08c133b01', 't1.1.module.483719a3f6225ce56bcc': 'e6bc57528cfb0848e1f6016c7452bf7885c64f629ea894227822ef3fa1d20880', 't1.1.module.c261b2a4ec9b2a1509a4': 'b33e139e5736e5c41fa907c86fcb984e91e7ceba2643146fcef16e63c9cc23c4', 't1.1.module.5705adcd4c18b48b77ff': '693b90674b463feef6f3fa9be1a60e05c2aa87194652d33f80664df8ef1ae075', 't1.1.module.0a503885b19645dd1409': 'f19abf727667a76546a52f5a9e70bf3384a98dee8eda565e667342f328dff400', 't1.1.module.5755a4fb76814d9760d9': '8b7969785846489e4ea054fc9279736502cb8b53359f9d67f62cd8b8b0a66e96', 't1.1.module.d7c96a5889aff7496174': 'b73ea3280ee5a815a045760b4f54c21176a586e6a0407fbca9d02fc9019745fe', 't1.1.module.4259b2ea855ba415db23': 'cf3e71a6a84e7d04953c61e84d54ee55ab638c2bcb2ec8e817c8d32e3c0533b1', 't1.1.module.7ab9713870804c6fb048': '18b84eac56f2f71d9d9fec959a747db86b7d84037b7b21eff00cee7cc6643859', 't1.1.module.e2625fadb5f0ef75f049': 'b754afab1584158a3815cc0cbad9e120ddf654b2bf4c9a4670b7fa0abbfff32f', 't1.1.module.4b9d5ac9da64026c0d5a': '7f3666d9f0ebc13622592d19d9cc71f0cedff10aa7525e45b15ff1d7d388ff05'}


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
