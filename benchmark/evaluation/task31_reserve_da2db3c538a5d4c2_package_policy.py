"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.1.review.f0089fa73b7c5b198eba0b89': 'b0605682c23db8d0de105493ca2084843a33a41068127e4cb34035cf9c64399a', 't3.1.review.3260f366ce42c0fdc4cf75f9': 'a5fd1df4c0cfdbb0313371441005ce96f465d7ad5e73ad7a42d52ba03964c2ab', 't3.1.review.ee18624fe4203b81ee8444d5': '1feac8d22e03cbd3048586d2489b52c8667dd45778ae17712d1486616baae350', 't3.1.review.1ab462a1111b73be3612842a': '969aa8f5ad7c6dee1b82e261a3318e2c17c980835e6145d429f31adbf46cfe1b', 't3.1.review.f64ea28ee76ba79a6c12eaac': '3deb9400dfe5da39170068a93d36233a82cd3b8b634fc77f9bf6801dc5c182b8', 't3.1.review.fbb067a2a85bbf8e11f48030': '32f4a8b2f87e9abe681734e3a10dd021b4d158679a3e2fc38f68b6843e1b9d07', 't3.1.review.745791b382dd419e7467df21': '7a833ed3fd84b57bf5f36e54d8fd643b27f51f6cf6d25bf95e6393df448c9768', 't3.1.review.59419fca9340512d10fe7c4f': 'ec3bcbc84171b4afb0d88963620e472c83db1ccf9f1a335c018899ac3429922b', 't3.1.review.be90343245fc32bfec35009b': 'b18a893f95dcade9564374f7b07e1cf6ddce1053d85b426a5fc834624c9ce2b2', 't3.1.review.46933fc9d05df00f2a0d1a1e': '30d7e6a598b336959b3f014dc189d0f5ac77143240aab1a378f3c78a6c81cfce', 't3.1.review.c33ab796ad1b28a51adb61a7': '39b58dd496aeddf044f3794db33c5565edeb8add34885d2a57adc7af46ad7533'}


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
