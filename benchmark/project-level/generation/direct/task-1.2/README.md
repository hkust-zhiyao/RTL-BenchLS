# Task 1.2: Direct Project-level Generation

**Cases: 50.** Parent cases: 50. Source roots: 41.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=1.2)

| Contract | Definition |
| --- | --- |
| Input | Project specification, interfaces, and permitted public assets |
| Output | Required project RTL |
| Score | Passed testpoints divided by total testpoints, using testbenches or formal verification |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.
