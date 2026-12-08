"""Bind the finite recovered sequential packages to the normal module evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged, stage_bound_package as stage_packaged


APPROVED = {'t1.3.s1p.81a073688450fc4a0bb4': '9c7a398b8da72b6fa3c4664c0e91da1bb1e0de04e8d6c04465b66c22bf2f295d', 't1.3.s1p.a597a1b45907ee90d4e7': '528bd09bddc20548f7c168029b2957d9d8df646577502bbe052c6abb1a26d5cb', 't1.3.s1p.bde7d02dcb579b6c22f4': '6985e3d603a7451bab7b131d2e46a44440aa5b8d58c3e88ef0ac8ce54f7cc504', 't1.3.s1p.db27600d097aa572fe68': '46dba567b7fd348fd7c09ea76d6b93b1032c850bf33f8f71a5385d833b706f2f', 't1.3.s1p.fb7b732b32458a628019': 'ee47355b6cd20b170b324d067a9cb69c917a9bf1e089831385a987a18c0a3828'}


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
