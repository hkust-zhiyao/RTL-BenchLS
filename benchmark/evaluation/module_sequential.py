#!/usr/bin/env python3
"""Checked no-reset SEC for registered module packages and actual submissions.

The commercial proof consumes preprocessed SystemVerilog independently of Slang.
Local lowering validates the named-state/initialization domain before either tool
may prove it. Changes outside that domain are held for review, never accepted by
reset-X refinement or a combinational substitute for SEC.
"""

from __future__ import annotations

import hashlib
import importlib
from pathlib import Path
import re
import sys

import artifacts
import issue_preservation as runtime


def normalize_metadata(text, contract):
    if contract != {'trailing_attribute': 'CORE_GENERATION_INFO'}:
        raise ValueError('Unsupported source normalization')
    pattern = r'\(\* CORE_GENERATION_INFO = "[^"\n]*" \*\)(?=\s*endmodule\s*$)'
    matches = list(re.finditer(pattern, text))
    if len(matches) > 1:
        raise ValueError('Trailing metadata attribute was not uniquely resolved')
    removed = []
    if matches:
        match = matches[0]
        removed.append(match.group())
        text = text[:match.start()] + text[match.end():]
    return text, {'removed_metadata': removed, 'rule': contract}


def helpers():
    folder = Path(__file__).parent / 'formal_support'
    if not folder.is_dir():
        folder = Path(__file__).resolve().parents[2] / 'common/tools/formal'
    sys.path.insert(0, str(folder))
    checked = importlib.import_module('run_checked_sec')
    domain = importlib.import_module('validate_native_state_domain')
    coverage = importlib.import_module('sec_output_coverage')
    return checked, domain, coverage


def lower_sources(package, sources, output, yosys, plugin, timeout):
    if not plugin:
        raise ValueError('The recorded Slang plugin is required for state-domain validation')
    plugin = Path(plugin).resolve(strict=True)
    runtime.write_json(output / 'frontend.json', {'plugin_sha256': artifacts.digest(plugin)})
    lowered = {}
    for side, source in sources.items():
        work = output / ('lower_' + side)
        work.mkdir()
        (work / 'input.sv').write_bytes(source.read_bytes())
        script = '\n'.join([
            f'read_slang input.sv --top {package["top"]} --no-synthesis-define --ignore-assertions',
            f'hierarchy -check -top {package["top"]}',
            'select -assert-none A:blackbox',
            'proc -noopt; flatten; opt_expr -keepdc; opt_clean',
            'memory_collect; memory_map; opt_expr -keepdc; opt_clean; check -assert',
            'write_json design.json', 'write_verilog -noattr lowered.v', '',
        ])
        (work / 'lower.ys').write_text(script)
        code, _ = runtime.run_command([yosys, '-m', str(plugin), '-s', 'lower.ys'],
                                      work, timeout, 'lower')
        if code != 0:
            raise ValueError('Sequential source lowering did not complete: ' + side)
        lowered[side] = work / 'lowered.v'
    return lowered


def check_domain(package, sources, output):
    _, validator, _ = helpers()
    folder = output / 'state_domain'
    folder.mkdir()
    # Use the same lowered source models as checked SEC, while keeping the native
    # proof inputs as independently parsed SystemVerilog.
    for side in ('golden', 'revised'):
        destination = folder / side
        destination.mkdir()
        (destination / 'design.json').write_bytes((output / ('lower_' + side) / 'design.json').read_bytes())
    domain = validator.validate(folder, sources['golden'], sources['revised'],
                                package['top'], package['sequential_contract']['clock'])
    state = validator.state
    modules = [runtime.read_json(folder / side / 'design.json')['modules'][package['top']]
               for side in ('golden', 'revised')]
    if domain['named_state_bits'] != package['sequential_contract']['state_bits']:
        raise ValueError('Submission changed the reviewed state domain')
    if any(state.initialization(module) for module in modules):
        raise ValueError('Known RTL initialization requires an explicit native shared-domain review')
    runtime.write_json(folder / 'result.json', domain)
    return domain


def native_proof(package, sources, output, executable, runner, server, timeout):
    _, _, coverage = helpers()
    top = package['top']
    identity = 'module_sec_' + hashlib.sha256(str(output).encode()).hexdigest()[:16]
    if runner:
        inputs = {side: f'./input/rtl/{identity}' + ('.v0.v' if side == 'golden' else '.negative.v')
                  for side in sources}
    else:
        inputs = {side: str(path) for side, path in sources.items()}
    script = output / 'equivalence.tcl'
    script.write_text('\n'.join([
        'clear -all',
        f'check_sec -analyze -spec -sv {inputs["golden"]}',
        f'check_sec -analyze -imp -sv {inputs["revised"]}',
        f'check_sec -elaborate -spec -top {top} -disable_auto_bbox',
        f'check_sec -elaborate -imp -top {top} -disable_auto_bbox',
        'check_sec -setup', 'check_sec -map -auto',
        'clock ' + package['sequential_contract']['clock'],
        'reset -none', 'check_sec -gen', 'check_sec -prove -strategy proof', '',
    ]))
    if runner:
        if not server:
            raise ValueError('Provide --server with the commercial runner')
        result_path = output / 'commercial_result.json'
        command = [sys.executable, '-B', str(Path(runner).resolve(strict=True)),
                   '--mode', 'sec', '--server', server, '--golden', str(sources['golden']),
                   '--revised', str(sources['revised']), '--top', top, '--case-id', identity,
                   '--custom-tcl', str(script), '--clock', 'retained_custom_tcl',
                   '--timeout', str(timeout), '--result', str(result_path)]
        runtime.run_command(command, output, timeout + 180, 'commercial_runner')
        raw = runtime.read_json(result_path)
        for side, source in sources.items():
            if raw.get(side + '_sha256') != artifacts.digest(source):
                raise ValueError('Native SEC source binding differs')
        if raw.get('top_module') != top or raw.get('custom_tcl', {}).get('sha256') != artifacts.digest(script):
            raise ValueError('Native SEC top/script binding differs')
        log = Path(raw['log_local']).read_text(errors='replace')
        (output / 'equivalence.log').write_text(log)
        verdict = raw.get('verdict')
        if raw.get('fatal_error') or not raw.get('proof_completed'):
            raise ValueError('Native SEC did not complete')
        if verdict == 'non_equivalent' and raw.get('negative_control_rejected') is not True:
            raise ValueError('Native SEC rejection lacks counterexample evidence')
    else:
        code, log = runtime.run_command([executable, '-batch', str(script)], output, timeout, 'equivalence')
        # Local Jasper logs have the same proof summaries; use the frozen, shared
        # classifier rather than accepting an isolated success-looking line.
        classifier = importlib.import_module('commercial_log_classifier')
        raw = classifier.classify_sec(log, code == 0)
        verdict = raw.get('verdict')
        if code != 0:
            raise ValueError('Native SEC executable failed')
        raw['mode'] = 'sec'
    if verdict not in ('equivalent', 'non_equivalent'):
        raise ValueError('Native SEC has no complete proof/counterexample')
    if raw.get('fatal_error') or not raw.get('proof_completed'):
        raise ValueError('Native SEC did not complete')
    if verdict == 'equivalent' and any(raw.get(name) for name in ('cex', 'ar_cex', 'undetermined', 'unknown', 'errors')):
        raise ValueError('Native SEC has unfinished or failed properties')
    if verdict == 'equivalent':
        record = coverage.complete_output_coverage(raw, log, package['ports'], package['dimensions'])
        runtime.write_json(output / 'output_coverage.json', record)
    return verdict


def prove(package, original, candidate, output, backend, *, fault=False,
          yosys='yosys', slang_plugin=None, commercial_executable='jg',
          commercial_runner=None, server=None, timeout=120):
    sources = {}
    for side, path in [('golden', original), ('revised', candidate)]:
        wrapped = output / (side + '.sv')
        wrapped.write_text(runtime.wrap_boundary(path.read_text(), package,
                                                 fault=fault and side == 'revised'))
        sources[side] = wrapped
    lowered = lower_sources(package, sources, output, yosys, slang_plugin, timeout)
    domain = check_domain(package, sources, output)
    bindings = {side: artifacts.digest(path) for side, path in sources.items()}
    bindings['state_domain'] = domain
    if backend == 'open_source':
        checked, _, _ = helpers()
        raw = checked.verify(lowered['golden'], lowered['revised'], package['top'],
                             package['sequential_contract']['clock'], 'state_correspondence_sec',
                             output / 'checked_sec', yosys=yosys, timeout=timeout)
        if not raw.get('startup_checked'):
            raise ValueError('Sequential startup observation check did not complete')
        if raw.get('equivalent') is True and raw.get('initial_domain_nonempty') and raw.get('reference_domain_defined'):
            return 'equivalent', bindings
        if raw.get('counterexample') is True:
            return 'non_equivalent', bindings
        raise ValueError(raw.get('hold', 'Checked sequential proof is incomplete'))
    if backend == 'commercial':
        # Native reset-X semantics must not turn a submitted X assignment into a
        # permitted refinement. Prove that the actual candidate defines every
        # output at startup and through induction before native comparison.
        checked, _, _ = helpers()
        defined = checked.verify(
            lowered['revised'], lowered['revised'], package['top'],
            package['sequential_contract']['clock'], 'state_correspondence_sec',
            output / 'candidate_definedness', yosys=yosys, timeout=timeout,
        )
        if not (defined.get('equivalent') is True and defined.get('startup_checked')
                and defined.get('initial_domain_nonempty') and defined.get('reference_domain_defined')):
            raise ValueError('Submitted output definedness did not qualify for native SEC')
        return native_proof(package, sources, output, commercial_executable,
                            commercial_runner, server, timeout), bindings
    raise ValueError('Unknown sequential verification backend')
