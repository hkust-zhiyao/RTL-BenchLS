"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.6ba271fa11c2aede8fd': '799060186c10268e114d842231bd350a8528dbc711db7bcde87109e2e704ed49', 't1.3.s1p.1aa460d5e2ad999b1ee': 'f57b1abe1b95dd87678dc8059abf88cb6bad5ecea088f8faaea74e136e2663b0', 't1.3.s1p.8a62ef3ed46a96c3290': 'a892b03225576763581c7366fd9fba7f08bb25f28f51f51b392f74741dc02002', 't1.3.s1p.acb42775d8dbb442b8b': '12b0205e827e78494d2f902a7c954323897362450877eeea46c6ad85e33313b0', 't1.3.s1p.3b77bca28cbd6bc807d': '230f639b1b5caecc8831e56d1790112bc32879f8e1edf7838327250d44df6596', 't1.3.s1p.ae7a99341a8de12930a': 'a80ff580420b79974d74191d39e0a9455cf2108330a044f81d9ce27fc6421a7c', 't1.3.s1p.4d2982c3aaf59aa3479': 'aa00a3da932d9ca8999f9f393a2eca8315531c6901d7d63489aee8e32409276b', 't1.3.s1p.05b680a23d256b3fe1a': 'de1743e14ce71204f344110144d707e9c69d0252ad5003804f6ace739d37a893', 't1.3.s1p.d9284085d7df95d3ca5': 'aa4b2b5c9390243c3cd9f962cf7564637ce3afbbe49b37c54f04bb76f8d8b3a4'}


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
