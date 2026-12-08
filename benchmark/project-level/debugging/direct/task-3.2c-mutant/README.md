# Task 3.2c: Direct Project-level Debugging (mutant)

**Cases: 681.** Parent cases: 29. Source roots: 28.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=3.2c)

| Contract | Definition |
| --- | --- |
| Input | Original project specification and mutant project RTL |
| Output | Mutant repair patch |
| Score | Binary formal equivalence to the hidden clean project reference |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.
