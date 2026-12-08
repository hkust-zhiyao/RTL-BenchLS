# Task 2.4: Round-trip Project-level Completion

**Cases: 618.** Parent cases: 62. Source roots: 45.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=2.4)

| Contract | Definition |
| --- | --- |
| Input | Clean masked region in project context in Stage 1; derived intent and retained project in Stage 2 |
| Output | Missing region or module |
| Score | Declared project testpoints or binary formal verification after reinsertion |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.
