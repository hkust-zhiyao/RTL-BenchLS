# Task 3.2a: Direct Project-level Debugging (nonfunctional issue)

**Cases: 36.** Parent cases: 36.

[Review these cases](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html#task=3.2a)

| Contract | Definition |
| --- | --- |
| Input | Nonfunctional issue report and buildable pre-fix project |
| Output | Issue-specific patch |
| Score | Requested developer-edit/commit match while preserving functionality |

## Case files

`cases.jsonl` records the original case IDs and their portable file manifests under `payloads/`. Each manifest lists the exact file names, content hashes, entry instructions, and public/private labels. Shared file contents are stored once under `benchmark/assets/`.

Use [`benchmark/materialize.py`](../../../../materialize.py) to inspect a case as ordinary files. Private references and oracles are for human inspection and scoring; evaluated agents receive only declared inputs.

See the [evaluation workflow](../../../../workflow/README.md) for inputs, outputs, stage isolation, scoring, and required verification tools. Follow the case's starting instruction and output contract when staging the agent workspace.
