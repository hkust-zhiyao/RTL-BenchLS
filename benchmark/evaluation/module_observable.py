#!/usr/bin/env python3
"""Compare stateless RTL after proving every output defined for all source inputs.

Internal X values may be unreachable or masked by real RTL guards. Both source
models are lowered conservatively and checked for defined outputs before native
LEC can tolerate unmapped internal E points. No input constraint, constant-X
replacement, source edit, state abstraction or output omission is introduced.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import sys

import artifacts
import issue_preservation as runtime
import module_sequential as support


OBSERVATION_TOP = '__benchmark_output_observation'
OBSERVATION_CLOCK = '__benchmark_observation_clock'


def observation_source(source, module, top, destination):
    if OBSERVATION_CLOCK in module['ports'] or re.search(r'\bmodule\s+' + OBSERVATION_TOP + r'\b', source.read_text()):
        raise ValueError('Observation harness identifier collision')
    state = [cell['type'] for cell in module['cells'].values()
             if any(word in cell['type'].lower() for word in ('ff', 'latch', 'mem'))]
    if state:
        raise ValueError('Stateless output contract rejects retained state: ' + str(sorted(set(state))))
    declarations = []
    connections = []
    for name, port in module['ports'].items():
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_$]*', name) or port['direction'] not in ('input', 'output'):
            raise ValueError('Unsupported observation interface')
        declarations.append(f'{port["direction"]} wire [{len(port["bits"])-1}:0] {name}')
        connections.append(f'.{name}({name})')
    declarations.append('input wire ' + OBSERVATION_CLOCK)
    wrapper = '\n'.join([
        'module ' + OBSERVATION_TOP + '(' + ',\n'.join(declarations) + ');',
        top + ' dut(' + ', '.join(connections) + ');', 'endmodule', '',
    ])
    destination.write_text(source.read_text() + '\n' + wrapper)
    return destination


def checked_proof(golden, revised, output, yosys, timeout):
    checked, _, _ = support.helpers()
    return checked.verify(golden, revised, OBSERVATION_TOP, OBSERVATION_CLOCK,
                          'state_correspondence_sec', output, yosys=yosys, timeout=timeout)


def defined_outputs(package, sources, output, yosys, plugin, timeout):
    lowered = support.lower_sources(package, sources, output, yosys, plugin, timeout)
    observed = {}
    receipts = {}
    for side, source in lowered.items():
        model = runtime.read_json(output / ('lower_' + side) / 'design.json')['modules'][package['top']]
        interface = {name: (port['direction'], len(port['bits'])) for name, port in model['ports'].items()}
        expected = {name: (port['direction'], len(port['bits'])) for name, port in package['ports'].items()}
        if interface != expected:
            raise ValueError('Lowered observation interface differs')
        observed[side] = observation_source(source, model, package['top'], output / (side + '_observed.v'))
        work = output / ('definedness_' + side)
        result = checked_proof(observed[side], observed[side], work, yosys, timeout)
        if not (result.get('equivalent') is True and result.get('startup_checked')
                and result.get('initial_domain_nonempty') and result.get('reference_domain_defined')):
            raise ValueError(side + ' outputs are undefined or their full domain is unproven')
        receipts[side] = {'source_sha256': artifacts.digest(sources[side]),
                          'proof_sha256': artifacts.digest(work / 'result.json'),
                          'all_outputs_defined': True}
    runtime.write_json(output / 'output_domain.json', receipts)
    return observed, receipts


def review_native_mapping(log, domain):
    if set(domain) != {'golden', 'revised'} or not all(row['all_outputs_defined'] for row in domain.values()):
        raise ValueError('Both exact tool inputs need all-output definedness proofs')
    result = review_internal_e_points(log)
    if result['internal_x_exception_used']:
        result['basis'] = 'Both RTL models have defined outputs for all defined source inputs; all PIs/POs mapped'
    return result


def review_internal_e_points(log):
    """Validate mapping diagnostics; the caller must separately prove its domain."""
    if not re.search(r'key point mapping is incomplete', log, re.I):
        return {'internal_x_exception_used': False}
    command = re.search(r'Command:\s*report unmapped points -notmapped -both\s*$', log, re.M)
    compare = re.search(r'Command:\s*compare\s*$', log, re.M)
    if not command or not compare or command.end() >= compare.start():
        raise ValueError('Missing complete pre-comparison unmapped-point diagnostics')
    report = log[command.end():compare.start()]
    points = re.findall(r'^\s*\(([GR])\)\s+(\d+)\s+(\S+)\s+(\S+)\s*$', report, re.M)
    count = re.findall(r'(?m)^\s*(\d+) unmapped points reported\s*$', report)
    if len(count) != 1 or not points or len(points) != int(count[0]):
        raise ValueError('Unmapped-point report is incomplete')
    if any(kind != 'E' or not path.startswith('/') for _, _, kind, path in points):
        raise ValueError('Only internal X-generated E points may remain unmapped')
    if len({(side, identity) for side, identity, _, _ in points}) != len(points):
        raise ValueError('Unmapped-point identities are not unique')
    return {'internal_x_exception_used': True, 'unmapped_internal_e_points': len(points),
            'log_sha256': hashlib.sha256(log.encode()).hexdigest(), 'points': points}


def native_proof(package, sources, domain, output, executable, runner, server, timeout):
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
        identity = 'observable_' + hashlib.sha256(str(output).encode()).hexdigest()[:16]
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
    mapping = review_native_mapping(log, domain)
    verdict = runtime.commercial_verdict(log, top, package['output_bits'],
                                         reviewed_internal_x=mapping['internal_x_exception_used'])
    runtime.write_json(output / 'mapping_review.json', mapping)
    return verdict


def prove(package, original, candidate, output, backend, *, fault=False,
          yosys='yosys', slang_plugin=None, commercial_executable='lec',
          commercial_runner=None, server=None, timeout=120):
    sources = {}
    for side, path in [('golden', original), ('revised', candidate)]:
        source = output / (side + '.sv')
        source.write_text(runtime.wrap_boundary(path.read_text(), package, fault=fault and side == 'revised'))
        sources[side] = source
    observed, domain = defined_outputs(package, sources, output, yosys, slang_plugin, timeout)
    bindings = {side: artifacts.digest(source) for side, source in sources.items()}
    bindings['output_domain'] = domain
    if backend == 'open_source':
        result = checked_proof(observed['golden'], observed['revised'], output / 'checked_equivalence', yosys, timeout)
        if not result.get('startup_checked'):
            raise ValueError('Combinational observation check did not complete')
        if result.get('equivalent') is True and result.get('reference_domain_defined'):
            return 'equivalent', bindings
        if result.get('counterexample') is True:
            return 'non_equivalent', bindings
        raise ValueError(result.get('hold', 'Combinational proof is incomplete'))
    if backend == 'commercial':
        verdict = native_proof(package, sources, domain, output, commercial_executable,
                               commercial_runner, server, timeout)
        return verdict, bindings
    raise ValueError('Unknown verification backend')
