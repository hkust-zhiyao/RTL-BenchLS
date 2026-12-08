#!/usr/bin/env python3
"""Score complete submitted RTL with checked, unconstrained global-event SEC."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys

import artifacts
import issue_preservation as runtime
import module_sequential as support


PROFILE = 'unconstrained_global_event_sec_v1'
TRANSITION_PROFILE = 'complete_event_transition_sec_v1'


def helpers(profile=PROFILE):
    support.helpers()
    if profile == TRANSITION_PROFILE:
        import run_event_transition_sec
        import replay_event_transition_native
        return run_event_transition_sec, replay_event_transition_native
    if profile != PROFILE:
        raise ValueError('Unsupported global-event profile')
    import run_unconstrained_event_sec
    import replay_unconstrained_event_native
    return run_unconstrained_event_sec, replay_unconstrained_event_native


def port_shape(dtype):
    """Retain fixed packed/unpacked ranges, signedness and scalar width."""
    dimensions = []
    dtype = dtype.canonicalType
    while dtype.isArray:
        if not dtype.hasFixedRange:
            raise ValueError('Dynamic port dimensions require another event profile')
        dimensions.append({'kind': 'packed' if dtype.isPackedArray else 'unpacked',
                           'range': str(dtype.fixedRange), 'signed': dtype.isSigned})
        dtype = dtype.arrayElementType.canonicalType
    if not dtype.isIntegral or dtype.bitWidth < 1:
        raise ValueError('Event ports require integral scalar elements')
    return {'dimensions': dimensions, 'scalar_width': dtype.bitWidth, 'signed': dtype.isSigned}


def native_proof(local, output, yosys, executable, runner, server, timeout, profile=PROFILE):
    event, native = helpers(profile)
    preparation = native.prepare(local, output / 'native_model', yosys, timeout)
    identity = 'async_event_' + hashlib.sha256(str(output).encode()).hexdigest()[:16]
    script = output / 'equivalence.tcl'
    model = output / 'native_model/combined.v'
    text = native.script(identity, preparation)
    if not runner:
        text = text.replace(f'./input/rtl/{identity}.v0.v', str(model))
    script.write_text(text)
    if runner:
        if not server:
            raise ValueError('Provide --server with the commercial runner')
        result_path = output / 'commercial_result.json'
        command = [sys.executable, '-B', str(Path(runner).resolve(strict=True)),
                   '--mode', 'sec', '--server', server, '--golden', str(model), '--revised', str(model),
                   '--top', 'event_contract', '--clock', 'retained_custom_tcl', '--case-id', identity,
                   '--custom-tcl', str(script), '--timeout', str(timeout), '--result', str(result_path)]
        runtime.run_command(command, output, timeout + 180, 'commercial_runner')
        raw = runtime.read_json(result_path)
        if any(raw.get(side + '_sha256') != artifacts.digest(model) for side in ('golden', 'revised')):
            raise ValueError('Native compiled event-model hash differs')
        if raw.get('top_module') != 'event_contract' or raw.get('custom_tcl', {}).get('sha256') != artifacts.digest(script):
            raise ValueError('Native event property root/script binding differs')
        log = Path(raw['log_local']).read_text(errors='replace')
        (output / 'equivalence.log').write_text(log)
    else:
        code, log = runtime.run_command([executable, '-batch', str(script)], output, timeout, 'equivalence')
        if code != 0:
            raise ValueError('Native event proof executable failed')
    result = native.classify(log, preparation['known_initial_bits'])
    runtime.write_json(output / 'native_verdict.json', result)
    if result['verdict'] not in ('equivalent', 'non_equivalent'):
        raise ValueError('Native event proof or complete initialization transfer is unproven')
    return result['verdict']


def prove(package, original, candidate, output, backend, *, fault=False,
          yosys='yosys', slang_plugin=None, commercial_executable='jg',
          commercial_runner=None, server=None, timeout=120):
    contract = package['event_contract']
    event, _ = helpers(contract['profile'])
    if contract['reset_assumptions'] or contract['clock_constraints']:
        raise ValueError('Unsupported global-event contract')
    sources = {}
    for side, path in [('golden', original), ('revised', candidate)]:
        text = path.read_text()
        if fault and side == 'revised':
            edit = package['calibration_fault']
            if text.count(edit['old']) != 1:
                raise ValueError('Frozen RTL calibration edit is not unique')
            text = text.replace(edit['old'], edit['new'], 1)
        source = output / (side + '.sv')
        source.write_text(text)
        sources[side] = source
    support.lower_sources(package, sources, output, yosys, slang_plugin, timeout)
    for side in sources:
        model = runtime.read_json(output / ('lower_' + side) / 'design.json')['modules'][package['top']]
        actual = {name: (port['direction'], len(port['bits'])) for name, port in model['ports'].items()}
        expected = {name: (port['direction'], len(port['bits'])) for name, port in package['ports'].items()}
        if actual != expected:
            raise ValueError('Event frontend interface differs from the frozen source')
    local = output / 'checked_event'
    trace_options = {}
    if contract['profile'] == TRANSITION_PROFILE:
        if 'negative_trace' in contract:
            trace_options['negative_trace'] = contract['negative_trace']
        depths = package.get('reachable_counterexample_contract', {}).get('depths')
        if depths is not None:
            trace_options['reachable_depths'] = depths
    result = event.verify(output / 'lower_golden/design.json', output / 'lower_revised/design.json',
                          package['top'], local, yosys, timeout=timeout, **trace_options)
    if (result.get('source_state_bits'), result.get('source_known_initial_bits')) != (
            contract['source_state_bits'], contract['source_known_initial_bits']):
        raise ValueError('Submission changed the reviewed source state/initialization domain')
    verdict = result['status']
    if verdict not in ('equivalent', 'non_equivalent'):
        raise ValueError(result.get('hold', 'Unbounded event proof remains unproven'))
    if backend == 'commercial':
        native = native_proof(local, output, yosys, commercial_executable,
                              commercial_runner, server, timeout, contract['profile'])
        if native != verdict:
            raise ValueError('Local and native global-event verdicts disagree')
    elif backend != 'open_source':
        raise ValueError('Unknown event verification backend')
    bindings = {side: artifacts.digest(path) for side, path in sources.items()}
    bindings['event_proof'] = {'sha256': artifacts.digest(local / 'result.json'),
                               'contract': contract, 'frontend_shared': True}
    return verdict, bindings
