# Task 1.3: Round-trip Module-level Generation

**Cases: 9,696.** Parent cases: 9,696.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=1.3)

| Contract | Definition |
| --- | --- |
| Input | Clean RTL module in Stage 1; validated intermediate specification alone in Stage 2 |
| Output | Reconstructed RTL module |
| Score | Binary formal equivalence to the hidden clean module |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.

`source_wise/` contains S1–S5 memberships; `balanced_20/` contains 20 balanced slice memberships. Both partition exactly the same case IDs.
