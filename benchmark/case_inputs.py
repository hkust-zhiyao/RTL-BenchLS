"""Load additional agent inputs without changing retained scoring payloads."""

import hashlib
import json
from pathlib import Path


def functional_verification(root, payload):
    """Expose the registered functional proof scope with the supplied project."""
    registry = root / 'benchmark/evaluation/functional_issue/cases.jsonl'
    if payload['task_id'] != '3.2b' or not registry.exists():
        return []
    rows = [json.loads(line) for line in registry.read_text().splitlines() if line.strip()]
    matches = [row for row in rows if row['case_id'] == payload['case_id']]
    if not matches:
        return []
    if len(matches) != 1:
        raise ValueError('Duplicate functional verification binding')
    row = matches[0]
    relative = Path(row['package'])
    package_path = (root / relative).resolve(strict=True)
    if relative.is_absolute() or '..' in relative.parts or not package_path.is_relative_to(root.resolve()):
        raise ValueError('Functional verification package escapes the benchmark')
    if hashlib.sha256(package_path.read_bytes()).hexdigest() != row['package_sha256']:
        raise ValueError('Functional verification package changed')
    package = json.loads(package_path.read_text())
    if (package['schema'] != 'rtl_benchls.functional_issue_package.v1'
            or (package['task_id'], package['case_id'], package['browser_id']) !=
            (payload['task_id'], payload['case_id'], payload['browser_id'])):
        raise ValueError('Functional verification scope differs from the case')
    name = 'public/verification.json'
    entry = package['files'].get(name)
    if entry is None:
        # Older registered packages carry the verification contract in their
        # manifest and do not ship a separate public artifact.
        return []
    path = package_path.parent / name
    contents = path.read_bytes()
    if len(contents) != entry['size'] or hashlib.sha256(contents).hexdigest() != entry['sha256']:
        raise ValueError('Public functional verification scope changed')
    public = json.loads(contents)
    expected = dict(package['contract'])
    # Some packages document reference-defined bit semantics separately in
    # their public scope. Bind that field to the package's refinement contract.
    field = 'reference_defined_outputs'
    if isinstance(public, dict) and field in public and field not in expected and 'refinement_contract' in package:
        expected[field] = package['refinement_contract']
    if public != expected:
        raise ValueError('Public functional verification scope changed')
    return [{'name': name, 'asset': str(path.relative_to(root)), **entry}]


def load(root, payload_path, payload, mode=None):
    path = root / 'benchmark/inputs' / (payload['browser_id'] + '.json')
    if not path.exists():
        if mode is not None:
            raise ValueError('This case has no packaged mode override')
        round_trip = payload['task_id'] in {'1.3', '1.4', '2.3', '2.4', '3.3', '3.4'}
        return {**payload, 'task_protocol': 'round_trip' if round_trip else 'direct',
                'generated_text_name': 'specification.md' if round_trip else None}
    inputs = json.loads(path.read_text())
    if (inputs['case_id'], inputs['task_id']) != (payload['case_id'], payload['task_id']):
        raise ValueError('Agent input identity mismatch')
    if inputs['payload_sha256'] != hashlib.sha256(payload_path.read_bytes()).hexdigest():
        raise ValueError('Retained payload changed after input packaging')
    selected = list(inputs['files']) + functional_verification(root, payload)
    if inputs.get('modes'):
        mode = mode or inputs['default_mode']
        if mode not in inputs['modes']:
            raise ValueError('Unsupported packaged input mode: ' + mode)
        selected += inputs['modes'][mode]
    elif mode is not None:
        raise ValueError('This case does not define input modes')
    names = [entry['name'] for entry in selected]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate packaged agent input paths')
    overlay = set(names)
    files = [entry for entry in payload['files'] if entry['name'] not in overlay] + selected
    return {**payload, 'files': files, 'entry_points': inputs['entry_points'],
            'packaged_input_roots': inputs['packaged_input_roots'],
            'input_requires_runner_assembly': inputs.get('input_requires_runner_assembly', False),
            'agent_input_version': inputs['version'], 'agent_input_mode': mode,
            'task_protocol': inputs['protocol'],
            'generated_text_name': inputs.get('generated_text_name'),
            'source_context_complete': inputs.get('source_context_complete', True)}
