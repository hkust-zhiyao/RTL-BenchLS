#!/usr/bin/env python3
"""Stateless refinement on every reference-defined output bit.

Masks are derived from each exact reference expression for all defined inputs.
Neither source is rewritten to replace X values. Candidate X bits are rejected
where the reference is defined. A separate reference-domain witness prevents
vacuous qualification. Native LEC independently reads the same source pair.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

import artifacts
import issue_preservation as runtime
import module_observable
import module_sequential as support


CONTRACT = {
    'profile': 'reference_defined_bit_refinement_v1',
    'inputs': 'all_defined_unconstrained',
    'outputs': 'all_primary_output_bits',
    'reference_x': 'per_input_per_bit_dont_care',
    'candidate_x': 'reject_where_reference_defined',
    'state': 'none',
    'nonvacuity': 'exists_input_with_all_reference_outputs_defined',
}


def read(path):
    return json.loads(path.read_text())


def local_proof(top, golden, revised, work, timeout, yosys, plugin, expected_ports=None):
    """Derive a per-bit definedness predicate from the unmodified source model."""
    work.mkdir(parents=True)
    sources = {'golden': golden, 'revised': revised}
    support.lower_sources(
        {'top': top}, sources, work, yosys, plugin, timeout,
    )
    models = {}
    interface = None
    for side in sources:
        model = read(work / ('lower_' + side) / 'design.json')['modules'][top]
        actual = {name: (port['direction'], len(port['bits']), port.get('offset', 0),
                         port.get('upto', 0)) for name, port in model['ports'].items()}
        if interface is not None and actual != interface:
            raise ValueError('Source interfaces differ')
        if expected_ports is not None:
            expected = {name: (port['direction'], len(port['bits']))
                        for name, port in expected_ports.items()}
            if {name: value[:2] for name, value in actual.items()} != expected:
                raise ValueError('Lowered interface differs from the frozen interface')
        interface = actual
        if any(any(word in cell['type'].lower() for word in ('ff', 'latch', 'mem'))
               for cell in model['cells'].values()):
            raise ValueError('Reference-bit refinement requires stateless source models')
        if any(port['direction'] not in ('input', 'output') for port in model['ports'].values()):
            raise ValueError('Bidirectional ports require another contract')
        model = deepcopy(model)
        model['attributes'].pop('top', None)
        models['source_' + side] = model
    runtime.write_json(work / 'models.json', {'modules': models})
    inputs = []
    declarations = []
    connections = {side: [] for side in sources}
    defined_terms = []
    checks = []
    outputs = 0
    for index, (name, (direction, width, _, _)) in enumerate(interface.items()):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', name):
            raise ValueError('Unsupported source port identifier')
        if direction == 'input':
            shared = f'in_{index}'
            inputs.append(f'input wire [{width-1}:0] {shared}')
            for side in sources:
                connections[side].append(f'.{name}({shared})')
            continue
        for side in sources:
            declarations.append(f'wire [{width-1}:0] {side}_{index};')
            connections[side].append(f'.{name}({side}_{index})')
        for bit in range(width):
            reference = f'golden_{index}[{bit}]'
            candidate = f'revised_{index}[{bit}]'
            defined = f'!({reference} === 1\'bx)'
            defined_terms.append('(' + defined + ')')
            checks.append(f'(!({defined}) || (!({candidate} === 1\'bx) && ({reference} === {candidate})))')
            outputs += 1
    if not checks:
        raise ValueError('No primary outputs')
    lines = ['module refinement_contract(' + ',\n'.join(inputs + [
        'output wire reference_all_defined', 'output wire refinement_ok']) + ');']
    lines.extend(declarations)
    for side in sources:
        lines.append('source_' + side + ' instance_' + side + '(' + ', '.join(connections[side]) + ');')
    lines.extend(['assign reference_all_defined = ' + ' &&\n'.join(defined_terms) + ';',
                  'assign refinement_ok = ' + ' &&\n'.join(checks) + ';', 'endmodule', ''])
    (work / 'contract.sv').write_text('\n'.join(lines))
    setup = '\n'.join([
        'read_json models.json', 'read_verilog -formal -sv contract.sv',
        'hierarchy -check -top refinement_contract',
        'proc -noopt; flatten; opt_expr -keepdc; opt_clean; check -assert',
        '',
    ])
    stages = {
        # This existence query is deliberately separate from the functional proof.
        'nonvacuity': 'sat -set-def-inputs -set reference_all_defined 1 -show-ports -dump_json domain_witness.json',
        'functional': 'sat -set-def-inputs -prove refinement_ok 1 -show-ports -dump_json counterexample.json',
    }
    logs = {}
    for stage, command in stages.items():
        script = work / (stage + '.ys')
        script.write_text(setup + command + '\n')
        code, log = runtime.run_command([yosys, '-s', script.name], work, timeout, stage)
        if code != 0:
            raise ValueError(stage + ' did not complete')
        logs[stage] = log
    nonempty = 'SAT solving finished - model found:' in logs['nonvacuity']
    equivalent = 'SAT proof finished - no model found: SUCCESS!' in logs['functional']
    rejected = 'SAT proof finished - model found: FAIL!' in logs['functional']
    if rejected and not (work / 'counterexample.json').is_file():
        raise ValueError('Rejection lacks a counterexample')
    if not nonempty or not (equivalent or rejected):
        raise ValueError('Reference domain is empty or proof has no complete verdict')
    result = {'verdict': 'equivalent' if equivalent else 'non_equivalent',
              'reference_all_defined_domain_nonempty': nonempty, 'output_bits': outputs,
              'golden_sha256': artifacts.digest(golden), 'revised_sha256': artifacts.digest(revised),
              'contract': 'reference_defined_bit_refinement', 'input_constraints': []}
    runtime.write_json(work / 'result.json', result)
    return result


def native_proof(package, sources, local, output, executable, runner, server, timeout):
    if not local['reference_all_defined_domain_nonempty']:
        raise ValueError('Reference-bit domain witness is missing')
    for side, source in sources.items():
        if artifacts.digest(source) != local[side + '_sha256']:
            raise ValueError('Native input differs from the checked reference-bit model')
    rtl = output / 'rtl'
    rtl.mkdir()
    for side, source in sources.items():
        (rtl / (side + '.v')).write_bytes(source.read_bytes())
    top = package['top']
    script = output / 'equivalence.do'
    script.write_text('\n'.join([
        'set undefined cell black_box',
        'read design ./rtl/golden.v -SystemVerilog -sv09 -Golden',
        f'set root module {top} -Golden',
        'read design ./rtl/revised.v -SystemVerilog -sv09 -Revised',
        f'set root module {top} -Revised',
        'set system mode lec', 'report unmapped points -notmapped -both',
        'add compared points -all', 'compare', 'exit -force', '',
    ]))
    if runner:
        if not server:
            raise ValueError('Provide --server with the commercial runner')
        path = output / 'commercial_result.json'
        identity = 'refinement_' + hashlib.sha256(str(output).encode()).hexdigest()[:16]
        command = [sys.executable, '-B', str(Path(runner).resolve(strict=True)),
                   '--mode', 'lec', '--server', server, '--golden', str(rtl / 'golden.v'),
                   '--revised', str(rtl / 'revised.v'), '--top', top, '--case-id', identity,
                   '--custom-tcl', str(script), '--timeout', str(timeout), '--result', str(path)]
        runtime.run_command(command, output, timeout + 180, 'commercial_runner')
        raw = runtime.read_json(path)
        for side in sources:
            if raw.get(side + '_sha256') != artifacts.digest(rtl / (side + '.v')):
                raise ValueError('Native tool input hash differs')
        if raw.get('top_module') != top or raw.get('custom_tcl', {}).get('sha256') != artifacts.digest(script):
            raise ValueError('Native root/script binding differs')
        log = Path(raw['log_local']).read_text(errors='replace')
        (output / 'equivalence.log').write_text(log)
    else:
        code, log = runtime.run_command([executable, '-nogui', '-dofile', 'equivalence.do'], output, timeout, 'equivalence')
        if code != 0:
            raise ValueError('Native LEC executable failed')
    mapping = module_observable.review_internal_e_points(log)
    mapping['basis'] = ('Exact source pair checked with source-derived reference-bit predicates; '
                        'all native primary outputs must independently compare')
    verdict = runtime.commercial_verdict(log, top, package['output_bits'],
                                         reviewed_internal_x=mapping['internal_x_exception_used'])
    runtime.write_json(output / 'mapping_review.json', mapping)
    if verdict != local['verdict']:
        raise ValueError('Local reference-bit and native LEC verdicts disagree')
    return verdict


def prove(package, original, candidate, output, backend, *, fault=False,
          yosys='yosys', slang_plugin=None, commercial_executable='lec',
          commercial_runner=None, server=None, timeout=120):
    if package.get('refinement_contract') != CONTRACT:
        raise ValueError('Unsupported reference-bit refinement contract')
    sources = {}
    for side, path in [('golden', original), ('revised', candidate)]:
        source = output / (side + '.sv')
        source.write_text(runtime.wrap_boundary(path.read_text(), package, fault=fault and side == 'revised'))
        sources[side] = source
    local = local_proof(package['top'], sources['golden'], sources['revised'],
                        output / 'reference_bit_proof', timeout, yosys, slang_plugin, package['ports'])
    if local['output_bits'] != package['output_bits']:
        raise ValueError('Reference-bit proof did not cover every primary output bit')
    bindings = {side: artifacts.digest(source) for side, source in sources.items()}
    bindings['reference_bit_proof'] = {
        'sha256': artifacts.digest(output / 'reference_bit_proof/result.json'),
        'reference_all_defined_domain_nonempty': True,
        'contract': CONTRACT,
    }
    if backend == 'open_source':
        return local['verdict'], bindings
    if backend == 'commercial':
        verdict = native_proof(package, sources, local, output, commercial_executable,
                               commercial_runner, server, timeout)
        return verdict, bindings
    raise ValueError('Unknown verification backend')

