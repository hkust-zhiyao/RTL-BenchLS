# Task 2.3: Round-trip Module-level Completion

**Cases: 1,669.** Parent cases: 451.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=2.3)

| Contract | Definition |
| --- | --- |
| Input | Clean module in Stage 1; validated derived intent and masked module in Stage 2 |
| Output | Missing RTL block |
| Score | Binary formal equivalence of the completed module to the hidden clean module |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.

`source_wise/` contains S1–S5 memberships; `balanced_20/` contains 20 balanced slice memberships. Both partition exactly the same case IDs.
