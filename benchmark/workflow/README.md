# Evaluation workflow

Start with the task README and its case index. The original `case_id` is the
benchmark identity; a browser ID is only a convenient file-manifest name.
`payload_manifest` points to the portable case files. `backing_payload` and
`backing_index` are retained engineering provenance, not required public paths.

## Inspect and materialize inputs

`benchmark/materialize.py` exports the selected benchmark case's files into a
local folder. Files from all cases are stored centrally, with identical contents
stored once. `--view full` is for human inspection. `--view public` selects only
packaged `public/` or `visible/` inputs and removes that directory prefix.
`--view stage1` and `--view stage2` select the corresponding stage templates.
Private references and oracle scripts are never included in an agent input view.

Additional instructions and project context in `benchmark/inputs/` are loaded
automatically. Use `--mode easy` or `--mode hard` where a case provides both.
For Round-trip Stage 2, pass accepted Stage 1 text with `--generated-text PATH`.
The materializer validates pinned source dependencies before creating an agent workspace.

## Agent-facing case contract

Read the selected case's starting instruction first, then follow its input and
output requirements. Direct tasks use supplied instructions and context.
Round-trip tasks have separate instructions for specification generation and
the subsequent implementation, completion, or debugging task.

| Task | Starting instruction |
| --- | --- |
| 1.1 | visible/TASK.json |
| 1.2 | public/instruction.md |
| 1.3 | Separate specification and reconstruction instructions |
| 1.4 | Separate specification and project-generation instructions |
| 2.1 | public/TASK.md |
| 2.2 | public/TASK.md |
| 2.3 | stage1/TASK.md + stage2_template/TASK.md |
| 2.4 | Separate abstraction and completion instructions |
| 3.1 | public/TASK.md |
| 3.2a | public/task.md |
| 3.2b | Direct issue-repair instruction |
| 3.2c (Direct Project-level mutant debugging) | public/TASK.md; select --mode easy or --mode hard |
| 3.3 | stage1/TASK.md + stage2_template/TASK.md |
| 3.4 | Separate specification and debugging instructions |

## Task 1.2: agent entry point

| Item | Agent-facing contract |
| --- | --- |
| Entry | Read `/workspace/instruction.md` first |
| Context | Read its specification files, declaration-only interfaces, output contract, and permitted public configuration |
| Tools | The harness supplies file reading, editing, and shell tools; the agent chooses which calls to make |
| Output | Write every required RTL file at the paths declared in `output_contract.json` |
| Feedback | Public checks and agent-written tests are permitted; hidden oracle feedback is withheld during generation |
| Score | Passed complete testbenches divided by total retained testbenches; each complete bench is one testpoint |

The Codex launcher gives a short initial message directing the agent to these
files. The OpenHands launcher passes the stored instruction through `TASK.md`.
Supporting files are available for tool-based reading; they are not automatically
concatenated into the initial message. Inspect the run's `prompt.txt`,
`visible_inputs.json`, and `events.jsonl` to distinguish what was requested,
what was available, and what the agent actually read. The public case reviewer
shows a recorded Codex launch example; experiment trajectories remain separate.

## Direct and Round-trip protocols

| Task type | Direct input → output | Round-trip stages |
| --- | --- | --- |
| Generation | Validated specification and declared interfaces → complete RTL | Clean RTL → generated specification; fresh specification/interface context → reconstructed RTL |
| Completion | Parent specification and masked RTL/context → completed RTL | Clean target and permitted context → generated intent; fresh generated intent and masked context → restored RTL |
| Debugging | Original specification or issue and buggy/pre-fix RTL → repair | Clean RTL → generated specification; fresh specification and buggy RTL → repair |

Stage 1 produces prose; Stage 2 produces RTL. The accepted intermediate text is
generated per model/attempt, not a supplied golden description. Stage 2 receives
neither clean RTL nor the Stage 1 conversation. The recorded protocol sets the
token-length cap and RTL-leakage gate; abstraction rejection stops Stage 2.

Task 2.3 has two retained variants: whole-module case-package descriptions and
specialist/targeted masked-region abstractions. Their prompts and denominators
must remain separate. The targeted region variant uses the recorded cap
`max(15, floor(r × masked-region tokens))`; the campaign determines `r` and
tokenizer. A golden description is an optional human reference, not Stage 1 output.

## Round-trip Module-level stages

| Task / variant | Stage 1 input → output | Stage 2 input → output |
| --- | --- | --- |
| 1.3 Generation | Clean module RTL → whole-module specification | Generated specification and required top name → complete reconstructed RTL |
| 2.3 Case-package variant | Clean module RTL → whole-module specification | Generated specification and masked RTL → complete restored RTL |
| 2.3 Specialist/targeted variant | Clean RTL and masked RTL → masked-region abstraction | Generated region abstraction and masked RTL → complete restored RTL |
| 3.3 Debugging | Clean module RTL → whole-module specification | Generated specification and buggy RTL → complete repaired RTL |

The specialist/targeted campaign records `r=0.5` for Task 2.3 using its Qwen
tokenizer; other campaigns retain their own recorded settings. Whole-module
package instructions must not be substituted for masked-region launch prompts.
The formal oracle compares the complete Stage 2 module with the clean private
reference. Optional golden descriptions remain human references.

## Scoring and result records

Module tasks use binary functional verification against the clean reference.
Project generation/completion use passed testpoints divided by all testpoints;
vectors or configurations within one bench do not create additional testpoints.
Formal project cases may have a single binary point.

Project debugging separates nonfunctional issues (requested edit plus functional
preservation), functional issues (comparison with the developer-fixed reference),
and mutants (comparison with the clean reference). Keep easy, medium, and hard
location-disclosure modes explicit. Where localization is required, an incorrect
location fails that attempt before repair.

Record case IDs, model/harness, prompt/protocol version, reasoning effort,
attempt, visible inputs, output, oracle version, testpoint verdicts, tool calls,
time, and token usage. Provider errors,
unavailable dependencies, and budget interruptions are engineering holds,
not functional model failures.

## Verification tools

Case scripts use Conformal, JasperGold, VCS, or case-specific Yosys/Icarus
routes. Install the tool required by the selected case and resolve its script
paths against the materialized workspace before invoking the oracle. A case
file manifest supplies files and input boundaries; it does not launch an agent.

For cases with packaged Yosys and commercial evaluators, export a fresh
verification workspace:

```bash
python3 benchmark/evaluation/artifacts.py stage --task 1.1 \
  --case s1quality.26f3512a5b7e468b7f45.b01d5f8b3a5e \
  --backend open_source --control positive \
  --output /tmp/rtlbenchls-regr-positive
```

Run the commands listed in the workspace's `evaluation.json` from that directory.
Use `--backend commercial` for Conformal/JasperGold, or `--control submission
--submission candidate.v` for a candidate. Use a new directory for each run.
For sequential commercial evaluation, run every listed command in order to
preserve the initialization and timing contract. Read the formal proof verdict;
a tool exit code alone does not establish equivalence. Dual-tool formal
verification packages for all 17,881 formal cases are indexed in
[the evaluation index](../evaluation/formal/cases.jsonl).

Additional project-generation formal testpoints have a separate versioned score.
Run `python3 benchmark/evaluation/project_points.py evaluate --task 1.2
--case CASE_ID --submission PROJECT_ROOT --output NEW_DIRECTORY` with Yosys and
Icarus Verilog installed. The command scores the packaged additional points;
the retained score stays unchanged. Use `stage --point POINT_ID --backend commercial
--control positive` with the same task, case, and output options to export its
commercial verification commands.

Cases with additional behavior suites use `benchmark/evaluation/simulation_suites.py
evaluate` with the same task, case, submission, and output options. Install Icarus
Verilog and `vvp`; the suite reports its own testpoint score.
Each point runs a distinct behavior check with its own fault-control qualification.

The case browser lists the fixed project-generation testpoints for each case and
shows its evaluator command. To score the registered formal points for a case, run

```bash
python3 benchmark/evaluation/project_points.py --fixed evaluate \
  --task 1.2 --case CASE_ID --submission PROJECT_ROOT --output NEW_DIRECTORY
```

For simulation, use `simulation_suites.py --shared evaluate` for shared suites
or `simulation_suites.py --fixed-roundtrip evaluate` for Round-trip-only suites.
Pass the task, case, submission directory, output directory and the suite's
`--version`. For original project benches, supply `--toolchain-prefix TOOLCHAIN_ROOT`.
The suite checks the installed tool files against its packaged `toolchain.json`.
The TinyGPU dispatcher and scheduler formal points use `sv2v` from the executable
search path or the path supplied through `RTL_BENCHLS_SV2V`.

For Task 3.2a, run `python3 benchmark/evaluation/issue_edits.py evaluate
--case CASE_ID --submission PROJECT_ROOT --output NEW_DIRECTORY` to match the
submission's edits to the retained reference diff. This string-matching protocol
normalizes CRLF and the final newline; other spacing, comments and code must match.
Add `--backend open_source --slang-plugin SLANG_PLUGIN` or `--backend commercial`
to run the registered preservation evaluator and produce `benchmark_score`.
Install `pyslang==11.0.0`; the open-source route uses Yosys with Slang, and the
commercial route uses Conformal LEC. Results include submitted-file hashes and
separate edit and preservation verdicts.
