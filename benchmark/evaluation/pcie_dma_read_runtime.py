"""Score the fixed PCIe DMA read project point in a staged workspace."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from run_event_transition_sec import verify
from run_project_event_sec import four_state_checks


TOP = 'dma_if_axi_rd'
ERROR = 'm_axis_read_desc_status_error'
REGISTER = ERROR + '_reg'
NEXT = ERROR + '_next'
ACTIVE_PORT = 'descriptor_error_before_nba'
SOURCE_STATE_BITS = 22979
STARTUP_SETTLED = 'INIT_POST_NBA'
STARTUP_PORT_CHANGE = 'INIT_PORT_CHANGE'
EDGE_SETTLED = 'EDGE_POST_NBA'
ARCHIVED_OBSERVATIONS = ('INIT', 'ACTIVE', 'POST_NBA')
OBSERVATIONS = ('INIT', STARTUP_SETTLED, 'ACTIVE', EDGE_SETTLED, 'POST_NBA')
IDENTIFIER = r'[A-Za-z_][A-Za-z_0-9$]*'
ZERO_LITERAL = re.compile(r"(?:0+|'0|[1-9][0-9_]*'[sS]?[bBoOdDhH]0[0_]*)")
RESET_PREDICATES = {'rst', "rst==1'b1", "1'b1==rst", "rst===1'b1", "1'b1===rst"}
SCOPE = re.compile(r'^([\w]+) \.scope (\w+), "([^"]+)" "([^"]+)" (.*);$')
PORT = re.compile(r'\s*\.port_info\s+\d+\s+/(\w+)\s+(\d+)\s+"([^"]+)";?')
PARAMETER = re.compile(r'^\w+ \.param(?:/\w+)?,? "([^"]+)" \d+ \d+(?: \d+)?, (\S+);$')
BINARY_PARAMETER = re.compile(r'[+\-]?C4<([01]+)>')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scopes(path):
    found = {}
    current = None
    lines = path.read_text().splitlines()
    for line in lines:
        hit = SCOPE.fullmatch(line)
        if hit:
            identity, kind, label, definition, tail = hit.groups()
            match = re.fullmatch(r'(\d+) (\d+)(?:, (\d+) (\d+)(?: \d+)?)?(?:, (\w+))?', tail)
            if not match:
                current = None
                continue
            instance_source, _, module_source, _, parent = match.groups()
            current = {'kind': kind, 'label': label, 'module': definition, 'parent': parent,
                       'file_id': int(module_source or instance_source), 'ports': {}, 'parameters': {}}
            found[identity] = current
        elif line.startswith('.scope '):
            current = None
        elif current is not None:
            port = PORT.fullmatch(line)
            parameter = PARAMETER.fullmatch(line)
            if port:
                direction, width, label = port.groups()
                current['ports'][label] = [direction, int(width)]
            if parameter:
                label, value = parameter.groups()
                current['parameters'][label] = value
    marker = next(index for index, line in enumerate(lines) if line.startswith(':file_names '))
    files = [json.loads(line.strip()[:-1]) for line in lines[marker + 1:] if line.lstrip().startswith('"')]
    return found, files


def instances(image, top, source_file, *, cwd=None):
    hierarchy, filenames = scopes(image)

    def name(identity):
        chain = []
        while identity in hierarchy:
            item = hierarchy[identity]
            chain.append(item['label'])
            identity = item['parent']
        return '.'.join(reversed(chain))

    selected = {}
    for identity, scope in hierarchy.items():
        if scope['kind'] != 'module' or scope['module'] != top:
            continue
        filename = Path(filenames[scope['file_id']])
        if cwd is not None:
            filename = cwd / filename
        if filename.resolve() != source_file.resolve():
            raise ValueError('The original active module does not elaborate from the candidate source')
        selected[name(identity)] = {'ports': scope['ports'], 'parameters': scope['parameters']}
    return selected


def settings(scope):
    def value(raw):
        match = BINARY_PARAMETER.fullmatch(raw)
        if not match:
            raise ValueError(f'Unsupported active parameter: {raw}')
        return int(match[1], 2) * (-1 if raw.startswith('-') else 1)

    return {'ports': scope['ports'], 'parameters': {name: value(raw) for name, raw in scope['parameters'].items()}}


def tokens(node):
    values = []
    node.visit(lambda part: values.append(part.rawText) if hasattr(part, 'rawText') else None)
    return ''.join(values)


def kind(node):
    return str(node.kind).removeprefix('SyntaxKind.')


def position(node):
    return node.sourceRange.start.offset, node.sourceRange.end.offset


def ancestors(node, kinds):
    parents = []
    for expected in kinds:
        node = node.parent
        require(node is not None and kind(node) == expected, 'The status register scheduling changed')
        parents.append(node)
    return parents


def status_schedule(module, raw):
    """Find the register and its next value from the actual public status output."""
    statements = {'ContinuousAssign': [], 'ExpressionStatement': [], 'DataDeclaration': []}
    names = {}

    def inspect(node):
        if hasattr(node, 'rawText'):
            if re.fullmatch(IDENTIFIER, node.valueText):
                names.setdefault(node.valueText, []).append(node.location.offset)
            return
        category = kind(node)
        if category in statements:
            statements[category].append((node, tokens(node)))

    module.visit(inspect)
    require(ACTIVE_PORT not in names, 'The submitted module uses the reserved observation name')

    def unique(matches, description):
        require(len(matches) == 1, f'Expected one original scheduling relation for {description}')
        return matches[0]

    outputs = []
    for node, signature in statements['ContinuousAssign']:
        match = re.fullmatch(fr'assign{ERROR}=({IDENTIFIER});', signature)
        if match:
            outputs.append((node, match[1]))
    output, register = unique(outputs, 'the status output')

    nba_writes = []
    for node, signature in statements['ExpressionStatement']:
        match = re.fullmatch(fr'{re.escape(register)}<=({IDENTIFIER});', signature)
        if match:
            nba_writes.append((node, match[1]))
    nba, next_value = unique(nba_writes, 'the status nonblocking write')
    require(register != next_value and all(name not in (ERROR, 'rst', 'clk') for name in (register, next_value)),
            'The status and next value must be distinct internal signals')

    declarations = {register: [], next_value: []}
    for node, _ in statements['DataDeclaration']:
        if position(node.parent) != position(module):
            continue
        for decl in node.declarators:
            name = getattr(getattr(decl, 'name', None), 'valueText', None)
            if name in declarations:
                declarations[name].append((node, tokens(decl)))
    register_decl, initializer = unique(declarations[register], 'the status declaration')
    next_decl, next_initializer = unique(declarations[next_value], 'the next-status declaration')
    prefix = register + '='
    require(all(tokens(node.type) in ('reg[3:0]', 'logic[3:0]') for node in (register_decl, next_decl))
            and initializer.startswith(prefix) and ZERO_LITERAL.fullmatch(initializer[len(prefix):])
            and next_initializer == next_value, 'The four-bit status declaration or its zero initialization changed')

    expressions = statements['ExpressionStatement']
    feedback = unique([node for node, text in expressions if text == f'{next_value}={register};'],
                      'the status feedback')
    resets = [node for node, text in expressions if text.startswith(prefix) and text.endswith(';')
              and ZERO_LITERAL.fullmatch(text[len(prefix):-1])]
    require(len(resets) <= 1 and len(names[register]) == 4 + len(resets),
            'The status register has an unreviewed reader or writer')
    reset = resets[0] if resets else None
    require(position(output.parent) == position(module), 'The status continuous assignment must remain module-level')
    aliases = {register: REGISTER, next_value: NEXT}
    require(not (set(aliases.values()) & (names.keys() - aliases.keys())),
            'The submitted RTL uses an internal name reserved by the reference status proof')
    for name in aliases:
        require(all(raw[offset:offset + len(name)] == name.encode() for offset in names[name]),
                'The status proof cannot rewrite a macro expansion or escaped identifier')
    return output, nba, feedback, reset, names, aliases


def projected_candidate(source):
    """Lower the checked Verilog scheduling while preserving the candidate source for replay."""
    from pyslang.syntax import SyntaxTree

    raw = source.read_bytes()
    tree = SyntaxTree.fromFile(str(source))
    require(not any(item.isError() for item in tree.diagnostics), 'Could not parse the submitted Verilog')
    members = list(tree.root.members)
    require(len(members) == 1 and kind(members[0]) == 'ModuleDeclaration'
            and members[0].header.name.valueText == TOP and not tree.getIncludeDirectives(),
            'The submitted source must define the original standalone module')
    module = members[0]
    output, nba, feedback, reset, names, aliases = status_schedule(module, raw)
    _, nba_event, nba_process = ancestors(nba, ('SequentialBlockStatement',
                                                         'TimingControlStatement', 'AlwaysBlock'))
    require(tokens(nba_event.timingControl) == '@(posedgeclk)' and position(nba_process.parent) == position(module),
            'The nonblocking status write must remain unconditional on the original rising clock edge')
    _, feedback_else, feedback_if, _, feedback_event, feedback_process = ancestors(
        feedback, ('SequentialBlockStatement', 'ElseClause', 'ConditionalStatement',
                            'SequentialBlockStatement', 'TimingControlStatement', 'AlwaysBlock'),
    )
    require(position(feedback_else.parent) == position(feedback_if)
            and tokens(feedback_event.timingControl) in ('@*', '@(*)')
            and position(feedback_process.parent) == position(module),
            'The status feedback must remain a combinational read')
    writes_active_zero = reset is not None
    predicate_edit = None
    if reset is not None:
        branch = reset.parent if kind(reset.parent) == 'SequentialBlockStatement' else reset
        guard, _, reset_event, _ = ancestors(
            branch, ('ConditionalStatement', 'SequentialBlockStatement', 'TimingControlStatement', 'AlwaysBlock'))
        predicate = tokens(guard.predicate)
        require(predicate in RESET_PREDICATES and position(guard.statement) == position(branch)
                and position(reset_event) == position(nba_event) and position(nba)[0] < position(guard)[0],
                'The active zero must follow the sampled nonblocking write in the original reset branch')
        # A procedural if on the scalar reset takes the then branch only for
        # a known 1. Normalize the predicate before synthesis so equivalent
        # spellings also use the same four-state proof model.
        if predicate != 'rst':
            predicate_edit = (*position(guard.predicate), 'rst')
    # The normal semantic proof augments the standalone interface with the
    # pre-NBA observation. Taking it from the original register detects a
    # submission that omitted the active zero.
    ports = module.header.ports
    require(ports is not None and kind(ports) == 'AnsiPortList', 'The candidate must use an explicit ANSI port list')
    ports_end = ports.getLastToken().location.offset
    require(raw[ports_end:ports_end+1] == b')', 'The candidate must use an explicit ANSI port list')
    declaration = f',\n    output wire [3:0] {ACTIVE_PORT}\n'
    expression = f"(rst === 1'b1) ? 4'b0 : {REGISTER}" if writes_active_zero else REGISTER
    assignment = f'\nassign {ACTIVE_PORT} = {expression};'
    edits = [(ports_end, ports_end, declaration),
             (position(output)[1], position(output)[1], assignment)]
    removed_start, removed_end = position(reset) if reset is not None else (-1, -1)
    if reset is not None:
        edits.append((removed_start, removed_end, ';'))
    if predicate_edit is not None:
        edits.append(predicate_edit)
    for name, canonical in aliases.items():
        if name != canonical:
            edits.extend((offset, offset + len(name), canonical) for offset in names[name]
                         if not removed_start <= offset < removed_end)
    for start, end, replacement in sorted(edits, reverse=True):
        raw = raw[:start] + replacement.encode() + raw[end:]
    return raw.decode(), writes_active_zero


def configured_ports(profile):
    inputs = {name: width for name, (direction, width) in profile['ports'].items() if direction == 'INPUT'}
    outputs = {name: width for name, (direction, width) in profile['ports'].items() if direction == 'OUTPUT'}
    require(len(inputs) + len(outputs) == len(profile['ports']) and outputs[ERROR] == 4,
            'The original activity profile requires the untouched typed ports')
    return inputs, outputs


def original_parameters(text, profile):
    declaration = re.search(r'\bmodule\s+' + TOP + r'\s*#\s*\((.*?)\n\)', text, re.S)
    require(declaration is not None, 'The original ANSI parameters must remain explicit')
    names = re.findall(r'^\s*parameter\s+(\w+)\s*=', declaration[1], re.M)
    return '#(' + ', '.join(f'.{name}({profile["parameters"][name]})' for name in names) + ')'


def trace_bench(original, profile, times, steps):
    inputs, outputs = configured_ports(profile)
    require(len(times) == len(steps) and times[0] == 0 and times == sorted(set(times))
            and all(set(row) == inputs.keys() for row in steps),
            'The replay must drive every original input in chronological order')
    for row in steps:
        require(all(type(row[name]) is int and 0 <= row[name] < 2**width for name, width in inputs.items()),
                'A replay step drives an input outside its original width')
    signal = {name: f'io_{index}' for index, name in enumerate(inputs | outputs)}
    fixed_inputs = {name for name in inputs if all(row[name] == steps[0][name] for row in steps)}

    def literal(name, value):
        return f"{inputs[name]}'h{value:x}"

    lines = ['`timescale 1ps/1ps', 'module replay_pcie_dma_read;']
    lines.extend(f'  reg [{width - 1}:0] {signal[name]} = {literal(name, steps[0][name])};'
                 for name, width in inputs.items() if name not in fixed_inputs)
    lines.extend(f'  wire [{width - 1}:0] {signal[name]};' for name, width in outputs.items())
    ports = ', '.join(f'.{name}({literal(name, steps[0][name]) if name in fixed_inputs else alias})'
                      for name, alias in signal.items())
    lines.append(f'  {TOP} {original_parameters(original, profile)} dut ({ports});')
    observation = '{' + ', '.join(signal[name] for name in outputs) + '}'
    public_width = sum(outputs.values())
    lines.extend([
        f'  wire [{public_width - 1}:0] settled_public = {observation};',
        "  reg watch_startup = 1'b0;",
        '  initial begin',
        f'    #0 $display("INIT %0t %b", $time, {observation});',
        "    watch_startup = 1'b1;",
        '  end',
    ])
    for name in outputs:
        port = signal[name]
        lines.extend([
            f'  always @({port})',
            f'    if ($time == 0 && watch_startup) '
            f'$display("{STARTUP_PORT_CHANGE} %0t {name} %b", $time, {port});',
        ])
    lines.extend([
        f'  initial $strobe("{STARTUP_SETTLED} %0t %b", $time, settled_public);',
        f"  always @(posedge {signal['clk']}) begin",
        f'    $strobe("{EDGE_SETTLED} %0t %b", $time, settled_public);',
        f'    #0 $display("ACTIVE %0t %b", $time, {observation});',
        f'    #1000 $display("POST_NBA %0t %b", $time, {observation});',
        '  end',
        f'  always @({signal[ERROR]}) $display("CHANGE %0t error=%h", $time, {signal[ERROR]});',
        '  initial begin',
    ])
    for time, prior, current, start in zip(times[1:], steps, steps[1:], times):
        changes = [f'{signal[name]} = {literal(name, current[name])};'
                   for name in inputs if current[name] != prior[name]]
        require(changes, 'Unexpected empty input event in the retained trace')
        lines.append(f'    #{time - start} ' + ' '.join(changes))
    lines.extend(['    #2000 $finish;', '  end', 'endmodule', ''])
    return '\n'.join(lines)


def raw_replay(work, source, bench, profile, iverilog):
    work.mkdir()
    image = work / 'trace.vvp'
    run([str(iverilog), '-g2012', '-s', 'replay_pcie_dma_read', '-o', str(image),
         str(source), str(bench)], work, 'compile')
    bindings = list(instances(image, TOP, source).values())
    require(len(bindings) == 1 and settings(bindings[0])['ports'] == profile['ports'],
            'The physical replay requires the original typed public interface')
    run([str(iverilog.with_name('vvp')), image.name], work, 'replay')
    log = work / 'replay.log'
    return log, [line for line in log.read_text().splitlines()
                 if line.startswith(tuple(prefix + ' ' for prefix in (*OBSERVATIONS, STARTUP_PORT_CHANGE, 'CHANGE')))]


def repeated_reset_trace(times, steps):
    """Replay a second descriptor after reset release, with an AXI decode error."""
    release = next(index for index in range(1, len(steps)) if steps[index - 1]['rst'] and not steps[index]['rst'])
    period = times[2] - times[0]
    offset = times[-1] + period // 2 - times[release]
    require(period > 2000 and steps[-1]['clk'] == 1 and steps[-1]['rst'] == 1
            and steps[release]['clk'] == 0 and steps[release]['s_axis_read_desc_valid'] == 1,
            'The original startup trace cannot seed the reset recovery replay')
    repeat = [{**step, 'm_axi_rresp': 0b11, 's_axis_read_desc_tag': 0x94} for step in steps[release:]]
    return times + [time + offset for time in times[release:]], steps + repeat


def observed_difference(reference, revised, outputs, sample_count):
    def samples(rows):
        samples = [(phase, time, bits) for phase, time, bits in
                   (row.split() for row in rows if row.split()[0] in OBSERVATIONS)]
        require(len(samples) == sample_count and len({(phase, time) for phase, time, _ in samples}) == sample_count,
                'The physical comparison lost or duplicated a phase sample')
        return samples

    left, right = map(samples, (reference, revised))
    identifiers = [(name, bit) for name, width in outputs.items() for bit in reversed(range(width))]
    for (sample, time, reference_bits), (candidate_sample, candidate_time, bits) in zip(left, right, strict=True):
        require((sample, time) == (candidate_sample, candidate_time), 'The physical comparison changed phase ordering')
        require(len(bits) == len(reference_bits) == len(identifiers), 'The public observation width changed')
        for (name, bit), gold, gate in zip(identifiers, reference_bits.lower(), bits.lower(), strict=True):
            if gold in '01' and gold != gate:
                return {'phase': sample, 'time_ps': int(time), 'port': name, 'bit': bit,
                        'reference': gold, 'candidate': gate}
    return None


def startup_port_difference(reference, revised, outputs):
    """Check transient differences on bits that stay defined and stable in the reference."""
    def changes(rows):
        for row in rows:
            if row.startswith(f'{STARTUP_PORT_CHANGE} '):
                _, time, port, bits = row.split()
                require(time == '0' and port in outputs and len(bits) == outputs[port],
                        'Malformed startup port observation')
                yield port, bits.lower()

    initial = {}
    for row in reference:
        if row.startswith(('INIT ', f'{STARTUP_SETTLED} ')):
            phase, time, bits = row.split()
            require(time == '0' and len(bits) == sum(outputs.values()) and phase not in initial,
                    'Malformed reference startup sample')
            initial[phase] = bits.lower()
    require(initial.keys() == {'INIT', STARTUP_SETTLED}, 'Missing reference startup samples')
    stable = {}
    offset = 0
    for port, width in outputs.items():
        early = initial['INIT'][offset:offset + width]
        late = initial[STARTUP_SETTLED][offset:offset + width]
        stable[port] = [a if a in '01' and a == b else None for a, b in zip(early, late, strict=True)]
        offset += width
    for port, observed in changes(reference):
        stable[port] = [gold if gold == value else None
                        for gold, value in zip(stable[port], observed, strict=True)]
    for port, observed in changes(revised):
        for index, (gold, gate) in enumerate(zip(stable[port], observed, strict=True)):
            if gold is not None and gold != gate:
                return {'phase': STARTUP_PORT_CHANGE, 'time_ps': 0, 'port': port,
                        'bit': outputs[port] - 1 - index, 'reference': gold, 'candidate': gate}
    return None


def check_physical_replay(work, source, candidate, profile, times, steps, expected_prefix, iverilog):
    work.mkdir()
    bench = work / 'trace.sv'
    bench.write_text(trace_bench(source.read_text(), profile, times, steps))
    with ThreadPoolExecutor(max_workers=2) as pool:
        gold_task = pool.submit(raw_replay, work / 'golden', source, bench, profile, iverilog)
        gate_task = pool.submit(raw_replay, work / 'candidate', candidate, bench, profile, iverilog)
        gold_log, gold = gold_task.result()
        gate_log, gate = gate_task.result()
    extra_phases = tuple(f'{phase} ' for phase in (STARTUP_SETTLED, EDGE_SETTLED, STARTUP_PORT_CHANGE))
    archived_rows = [line for line in gold if not line.startswith(extra_phases)]
    require(archived_rows[:len(expected_prefix)] == expected_prefix,
            'The replay does not reproduce the frozen startup observations')
    rising_edges = sum(not prior['clk'] and current['clk'] for prior, current in zip(steps, steps[1:]))
    _, outputs = configured_ports(profile)
    sample_count = 2 + 3 * rising_edges
    difference = observed_difference(gold, gate, outputs, sample_count)
    if difference is None or difference['time_ps'] > 0:
        difference = startup_port_difference(gold, gate, outputs) or difference
    original_phases = [line for line in gold if not line.startswith(f'{STARTUP_PORT_CHANGE} ')]
    candidate_phases = [line for line in gate if not line.startswith(f'{STARTUP_PORT_CHANGE} ')]
    files = {'golden': pin(gold_log), 'candidate': pin(gate_log), 'bench': pin(bench), 'samples': sample_count}
    return files, difference, original_phases == candidate_phases


def lower(work, profile, text, iverilog, yosys, slang_plugin):
    work.mkdir(parents=True)
    source = work / 'input.v'
    source.write_text(text)
    declaration = re.search(r'\bmodule\s+' + TOP + r'\s*#\s*\((.*?)\n\)', text, re.S)
    require(declaration is not None, 'The original ANSI module parameter list is missing')
    parameters = re.findall(r'^\s*parameter\s+(\w+)\s*=', declaration[1], re.M)
    require(parameters and len(parameters) == len(set(parameters)), 'The submitted parameter declaration is ambiguous')
    settings_argv = [f'{name}={profile["parameters"][name]}' for name in parameters]
    image = work / 'model.vvp'
    run([str(iverilog), '-g2012', '-s', TOP, '-o', str(image),
         *(word for value in settings_argv for word in ('-P', f'{TOP}.{value}')),
         str(source)], work, 'compile')
    active, = instances(image, TOP, source).values()
    require(settings(active) == profile, 'The standalone control differs from its original project configuration')
    arguments = ' '.join(f'-G {value}' for value in settings_argv)
    (work / 'lower.ys').write_text(f'''read_slang input.v --top {TOP} {arguments} --no-synthesis-define
hierarchy -check -top {TOP}
select -assert-none A:blackbox
proc -noopt; flatten; opt_expr -keepdc; opt_clean
memory_collect; write_json memories.json
memory_map; opt_expr -keepdc; opt_clean; check -assert
write_json model.json
''')
    run([yosys, '-m', str(slang_plugin), '-s', 'lower.ys'], work, 'lower')
    model = work / 'model.json'
    ports = json.loads(model.read_text())['modules'][TOP]['ports']
    actual = {name: [port['direction'].upper(), len(port['bits'])] for name, port in ports.items()}
    require(actual == profile['ports'], 'The compiler changed the active public port interface')
    return model


def pin(path):
    return {'path': str(path), 'sha256': sha256(path.read_bytes()).hexdigest()}


def run(command, work, label, timeout=30):
    (work / f'{label}.command.json').write_text(json.dumps(command, indent=2) + '\n')
    with (work / f'{label}.log').open('w') as log:
        subprocess.run(command, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=timeout)


def score_submission(args, result):
    profile = json.loads(Path('scope/profile.json').read_text())
    original = Path('rtl/golden.v').resolve(strict=True)
    submission = Path('rtl/revised.v').resolve(strict=True)
    bench_inputs = Path('scope/drive.json')
    drive = json.loads(bench_inputs.read_text())
    template = Path('scope/original_observations.txt').read_text().splitlines()
    iverilog = Path(shutil.which(args.iverilog) or args.iverilog).resolve(strict=True)
    candidate = args.output / 'preprocessed.v'
    run([str(iverilog), '-g2012', '-E', '-o', str(candidate), str(submission)],
        args.output, 'preprocess')
    times, steps = drive['ordered_times_ps'], drive['steps']
    recovery_times, recovery_steps = repeated_reset_trace(times, steps)
    result.update(source=pin(original), submission_sha256=pin(submission)['sha256'],
                  preprocessed_source=pin(candidate), original_inputs=pin(bench_inputs))
    for name, drive_times, drive_steps in (('physical_replay', times, steps),
                                           ('reset_recovery_replay', recovery_times, recovery_steps)):
        files, difference, identical = check_physical_replay(
            args.output / name, original, candidate, profile, drive_times, drive_steps, template, iverilog,
        )
        result[name] = files
        if difference is not None:
            result.update(status='non_equivalent', counterexample=True, public_counterexample=difference)
            return
        require(identical, 'The status event trace changed outside the sampled phase observations')
    if args.pyslang_path:
        sys.path.insert(0, str(args.pyslang_path.resolve(strict=True)))
    projected, active_zero = projected_candidate(candidate)
    result['candidate_active_reset_write'] = active_zero
    extended = {**profile, 'ports': {**profile['ports'], ACTIVE_PORT: ['OUTPUT', 4]}}
    revised = lower(args.output / 'candidate_model', extended, projected, iverilog,
                    args.yosys, args.slang_plugin.resolve(strict=True))
    reference = args.output / 'compiled_reference.json'
    with gzip.open('scope/reference.json.gz', 'rb') as source, reference.open('wb') as handle:
        shutil.copyfileobj(source, handle)
    proof_dir = args.output / 'proof'
    proof = verify(reference, revised, TOP, proof_dir, args.yosys, args.timeout)
    result['proof'] = pin(proof_dir / 'result.json')
    require(proof['status'] == 'equivalent' and proof['complete_transition_induction_proven']
            and proof['source_state_bits'] == SOURCE_STATE_BITS and proof['initial_correspondence_proven'],
            'The full initialized event transition proof is inconclusive')
    checks = four_state_checks(proof_dir, args.yosys, args.timeout)
    result['four_state_transition_checks'] = checks
    require(checks == {'outputs_equal': True, 'next_equal': True}, 'Four-state transition equality is unproven')
    result.update(status='equivalent', equivalent=True, startup_checked=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('proof_result'))
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--iverilog', default='iverilog')
    parser.add_argument('--yosys', default='yosys')
    parser.add_argument('--slang-plugin', type=Path, required=True)
    parser.add_argument('--pyslang-path', type=Path)
    args = parser.parse_args()
    # Verify uses the same binary from proof subdirectories.
    args.yosys = str(Path(shutil.which(args.yosys) or args.yosys).resolve(strict=True))
    args.output = args.output.resolve()
    args.output.mkdir()
    result = {'status': 'hold', 'counterexample': False, 'equivalent': None, 'startup_checked': False}
    try:
        score_submission(args, result)
    except (ImportError, OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        result['hold'] = str(error)
    (args.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(result['status'], result.get('hold', ''), flush=True)
    return {'equivalent': 0, 'non_equivalent': 1, 'hold': 2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
