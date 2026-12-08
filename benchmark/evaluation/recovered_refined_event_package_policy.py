"""Bind the finite recovered sequential packages to the normal module evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged, stage_bound_package as stage_packaged


APPROVED = {'t1.3.s1p.08f2dd18369709bb43e6': '09181c69ec668073a041ddab8ef899b7189ba9eb0b2d37bb49cfa7bd96687513', 't1.3.s1p.939a33563a226651da4a': '05d7fa527b834c8a22d9b9fa9adf4562fb9ece697bec3d1936585f6ec6da3d02', 't1.3.s1p.e314c3a22d8a3a2e3953': '0ecf734df8d93f53f6c2e3a62e741c6374101ba802429c3f243a38d6118e50f1'}


def validate_bound_package(path, package):
    path = Path(path)
    if (APPROVED.get(package.get('case_id')) != artifacts.digest(path)
            or package['proof_mode'] != 'complete_event_transition_sec'
            or package['control_evidence']['closed_original_conformal_source_pairs'] != 4):
        raise ValueError('Only the exact recovered sequential package descriptors are supported')
    membership = list(path.parent.rglob('*'))
    if (any(item.is_symlink() for item in membership)
            or {str(item.relative_to(path.parent)) for item in membership if item.is_file()}
            != set(package['files']) | {'package.json'}):
        raise ValueError('The recovered sequential package has incomplete or unreviewed files')
    for name, entry in package['files'].items():
        item = artifacts.safe_path(path.parent, name)
        if item.stat().st_size != entry['size'] or artifacts.digest(item) != entry['sha256']:
            raise ValueError('A recovered source or portable evaluator file changed')


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public

    path = public.registered_package(artifacts.ROOT, package['case_id'])
    validate_bound_package(path, package)
    driver = Path(artifacts.ROOT) / 'benchmark/evaluation/source_context_preprocess_api.py'
    if artifacts.digest(driver) != '803062a0d214f104052aace14e10801b196009b1ee8a242c6df769fed22c8754':
        raise ValueError('The immutable-context preprocessing entrypoint changed')
    command = [sys.executable, '-B', str(driver), '--package', str(path), '--source', str(source),
               '--output', str(output)]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    if submitted:
        command.append('--submitted')
    process = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if process.returncode != 0:
        error = public.InvalidSubmission if submitted else ValueError
        raise error(process.stderr[-2000:])
    binding = runtime.read_json(output / 'source_binding.json')
    candidate = output / 'preprocessed.sv'
    if (binding['input_sha256'] != artifacts.digest(source)
            or binding['preprocessed_sha256'] != artifacts.digest(candidate)
            or binding['immutable_context']['context_preprocessed_independently'] is not True
            or binding['immutable_context']['models']
            != {row['module']: row['sha256'] for row in package['source_context']['models']}):
        raise ValueError('Preprocessing changed the original dependency context')
    return candidate


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = stage_packaged(root, relative, backend, control, output,
                                  submission=submission, identity=identity)
    configuration['tool'] = 'Yosys/Slang complete-event transition SEC' if backend == 'open_source' else 'Conformal LEC'
    if backend == 'commercial':
        configuration['commands'][0] += ' --commercial-executable lec'
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
