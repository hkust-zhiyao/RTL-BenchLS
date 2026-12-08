"""Replay closed licensed verdicts for byte-identical PCIe DMA read controls."""

from hashlib import sha256
import json
from pathlib import Path
import re


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replay(scope, candidate):
    source_hash = digest(candidate)
    role = scope['submissions'].get(source_hash)
    if role is None:
        return {'status': 'hold', 'submission_sha256': source_hash,
                'reason': 'No licensed receipt for these exact submission bytes'}
    root = Path('native') / role
    receipt = json.loads((root / 'receipt.json').read_text())
    closure = json.loads((root / 'closure.json').read_text())
    log = root / 'native.log'
    text = log.read_text(errors='replace')
    fixture = digest(root / 'combined.v')
    prop = re.escape(scope['property'])
    proven = bool(re.search(r'(?m)^INFO \(IPF057\):[^\n]*The property "' + prop + r'" was proven\b', text))
    faulty = bool(re.search(r'(?m)^INFO \(IPF055\):[^\n]*counterexample \(cex\)[^\n]*for the property "'
                            + prop + '"', text))
    if (not closure['closed'] or closure['native_active_jobs'] != 0
            or closure['native_identities'] != [receipt['case_id']]
            or receipt['server'] != 'acf3036' or receipt['top_module'] != scope['top']
            or receipt['clock'] != 'formal_step_clk' or receipt['elaborated_tops'] != 1
            or receipt['properties_considered'] != 1 or receipt['fatal_error']
            or receipt['golden_sha256'] != fixture or receipt['revised_sha256'] != fixture
            or receipt['custom_tcl']['sha256'] != digest(root / 'equivalence.tcl')
            or receipt['classification_source_log']['sha256'] != digest(log)
            or proven == faulty or bool(re.search(r'(?im)^ERROR\b|automatically black boxed', text))
            or proven != (role == 'equivalent')):
        raise ValueError('The retained licensed verdict is not bound to the closed proof')
    return {'status': 'equivalent' if proven else 'non_equivalent', 'submission_sha256': source_hash,
            'property': scope['property'], 'role': role, 'licensed_fixture_sha256': fixture,
            'licensed_receipt_sha256': digest(root / 'receipt.json'), 'new_licensed_starts': 0}


def main():
    scope = json.loads(Path('scope/native_candidates.json').read_text())
    result = replay(scope, Path('rtl/revised.v'))
    Path('native_result.json').write_text(json.dumps(result, indent=2) + '\n')
    return {'equivalent': 0, 'non_equivalent': 1, 'hold': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
