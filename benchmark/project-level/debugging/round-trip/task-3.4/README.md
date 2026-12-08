# Task 3.4: Round-trip Project-level Debugging

**Cases: 596.** Parent cases: 26. Source roots: 25.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=3.4)

| Contract | Definition |
| --- | --- |
| Input | Clean project in Stage 1; validated derived specification and mutant project in Stage 2 |
| Output | Project repair patch |
| Score | Binary formal equivalence to the hidden clean project |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.
