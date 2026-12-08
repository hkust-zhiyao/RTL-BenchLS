"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.1.module.3cd84844763bdd97a677': 'f52cea7aaa6dabd6c64fd7da6fb10b326bb870219bbc84c5019ddd393f731399', 't1.1.module.3cc0353f903221345853': 'd1023044be31bdf397ae72797b0b7f53a586e7665e90d54255a1e5b73285c937', 't1.1.module.f4ee55b0727ab0c2c057': 'cad94098ba23ed334b59a0c9675945a4342fd60a4619583e250a406508309a3d', 't1.1.module.2442a7652f8b220c7215': '4b9e78de7a0a2c67019d8331d4f6bf79ae6dca9bfc88d15e476fc868c3e8b364', 't1.1.module.eeae105682ebabbf8d89': 'a947c4b6467006bb5bca058cbbd5decdb3508fddffda427a8d5ea9d455d32ff5', 't1.1.module.320af5cab33062586182': '9e8b8288987a3916dea288a5a4cb88ae436e9adb87ee32acd5dbdc75fc2fcca5', 't1.1.module.463ecd5004b2ef68e26a': '9ffa8dad6ecbc466f6e0142e049ca793b1203ed420ba43597fb942081b16a867', 't1.1.module.640af666f8abab0e371d': 'da956c91599417b7feb0bfe83ea3676516e46ffe17e37eb58b0fb8a40444d8ac', 't1.1.module.06697385cf618791bfb9': '6ada64f40270a0b03bc0f0e2d9a093d27390a67570f55710121cb68afd27debf', 't1.1.module.8d72d821975eb036ee25': '6174146d4d3d07774926a5305a4305aee564cf3ba139d08c9ce1f8bbbc50fbb1', 't1.1.module.87e98c2563ae8a206414': '4823683e5978caf618450c725d3daed2ea0681720ee58c9e3fd78f0a877ae465', 't1.1.module.468bbaaf4a1794de09dc': '890e212ae42d589b8fe445d7f012ed48afd88390fd9f9fc3dd8461ea1c276ece', 't1.1.module.d3f87cfa293efcfa5cd6': '3be9b879e57f78e452602739a9963b19036bab37bc0d8fbaccadfbcb13abe44a', 't1.1.module.7ccb7716f654ec6e3072': '9786e58cfba1675e9375ef034842d21e074c6099e0a6904ef0c2cc5060730554', 't1.1.module.b10986559e87560e1b7d': 'd526c5e9d9c2bb1863fdd615295d5900f127275cbb2dd66827dcc4a961324ec9', 't1.1.module.c7e62d19b46a73efb0bf': 'a0ee0538d593a3a8c940e728993cd21058aa187cc474c6441ec18d1c54e5ec0e', 't1.1.module.c7e62f60bc71f6e9dbc2': '0dd0cec6710a9a88f4ebdce3f97a482d437b77121049c89a64a36109ebb587ab', 't1.1.module.03c54e21efa7f19791ac': 'f8e4ab194242aeaaf2e3269853259c0e4614890df73295c46afc4fc9686f6e02', 't1.1.module.37cd244cdd27a386a8ba': '3095cc8cf40cf602183f717179eca22e4d9d59dae834c667bb0f27a0446f216a', 't1.1.module.81c7ae1d3ee6b86852fb': 'e09171f1b416b85e9d96eb8aa1a94dcd977cee02e4872f39f97c659ed3ea86fb'}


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
