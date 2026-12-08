# RTL-BenchLS

## Our website: [RTL-BenchLS overview and case browser](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/)

Explore the benchmark overview and design-size figures, and inspect each case’s
agent entry point, input files, required output, reference RTL, and verification
assets in the
[case browser](https://jing-wang-1999.github.io/RTL-BenchLS-Preview/review.html).

We provide **18,851 cases** for RTL generation, completion, and debugging at
Module-level and Project-level scopes, using Direct and Round-trip protocols.
The benchmark includes **12 task formulations**, organized into **14 task
entries** with the three Direct Project-level debugging subtypes listed separately.

## Task index and case counts

| Scope | Task type | Direct | Round-trip |
| --- | --- | --- | --- |
| Module-level | Generation | [Task 1.1](benchmark/module-level/generation/direct/task-1.1/README.md): **705** | [Task 1.3](benchmark/module-level/generation/round-trip/task-1.3/README.md): **9,696** |
| Module-level | Completion | [Task 2.1](benchmark/module-level/completion/direct/task-2.1/README.md): **1,296** | [Task 2.3](benchmark/module-level/completion/round-trip/task-2.3/README.md): **1,669** |
| Module-level | Debugging | [Task 3.1](benchmark/module-level/debugging/direct/task-3.1/README.md): **1,564** | [Task 3.3](benchmark/module-level/debugging/round-trip/task-3.3/README.md): **1,648** |
| Project-level | Generation | [Task 1.2](benchmark/project-level/generation/direct/task-1.2/README.md): **50** | [Task 1.4](benchmark/project-level/generation/round-trip/task-1.4/README.md): **72** |
| Project-level | Completion | [Task 2.2](benchmark/project-level/completion/direct/task-2.2/README.md): **110** | [Task 2.4](benchmark/project-level/completion/round-trip/task-2.4/README.md): **618** |
| Project-level | Debugging | [Task 3.2](benchmark/project-level/debugging/direct/README.md): **827** | [Task 3.4](benchmark/project-level/debugging/round-trip/task-3.4/README.md): **596** |

Task 3.2 consists of [nonfunctional issue fixing: 36](benchmark/project-level/debugging/direct/task-3.2a-nonfunctional-issue/README.md),
[functional issue fixing: 110](benchmark/project-level/debugging/direct/task-3.2b-functional-issue/README.md),
and [mutant debugging: 681](benchmark/project-level/debugging/direct/task-3.2c-mutant/README.md).
Together, these subtypes contain **827** Direct Project-level debugging cases.

## Repository structure

Folders follow **scope → task type → protocol → task index**.

```text
benchmark/
├── module-level/{generation,completion,debugging}/{direct,round-trip}/task-*/
├── project-level/{generation,completion,debugging}/{direct,round-trip}/task-*/
├── assets/             Shared case-file contents, addressed by SHA-256
├── inputs/             Additional case instructions and stage input manifests
├── evaluation/         Testbench/formal indexes and dual evaluation artifacts
├── release.json        Counts and case-index hashes
├── materialize.py      Export one case as ordinary files
├── validate.py         Validate counts, memberships, manifests, and assets
└── workflow/README.md  Agent inputs, outputs, stage isolation, and scoring
```

Each task contains a README, `release.json`, `cases.jsonl`, and `payloads/` file
manifests. Module-level tasks also provide S1–S5 source memberships and 20 balanced
slice memberships. These are two views of the same cases, not additional cases.
The 72-project generation inventory is available as
[a CSV](benchmark/project-level/generation/round-trip/task-1.4/projects.csv).

## Restore the benchmark data

Git contains the evaluator code, the 14 task catalogs, and the project testpoint
indexes. The companion dataset on
[Hugging Face](https://huggingface.co/datasets/sebsastianWJ007/RTL-BenchLS)
provides the complete RTL sources, case instructions, payload manifests, and
verification packages for all 18,851 cases. You can inspect and verify the
catalogs immediately:

```bash
python3 benchmark/dataset.py check
python3 benchmark/validate.py --check-public-docs
```

To run cases or execute the full validation suite, download and restore the
dataset from Hugging Face from the root of this Git checkout. Allow 25 GiB of
free disk space and at least 650,000 free inodes for the dataset, its
directories, and the download cache.

```bash
python3 -m pip install huggingface_hub
python3 benchmark/dataset.py restore
```

For an offline or local copy of the dataset folder (containing `shards/`), run:

```bash
python3 benchmark/dataset.py restore --from-dir /path/to/RTL-BenchLS-dataset
```

Both commands verify every shard against the SHA-256 recorded in
[`dataset-lock.json`](benchmark/dataset-lock.json). If interrupted, rerun the
same command; it skips verified files and stops if any local file differs.

## Inspect a case locally

```bash
# Validate the case inventory and retained file contents.
python3 benchmark/validate.py --standalone --require-assets

# Materialize only the declared public inputs of a Task 1.2 example.
python3 benchmark/materialize.py --task 1.2 \
  --case github_alexforencich_axil_adapter_direct_v1 \
  --view public --output /tmp/rtlbenchls-task12
```

Read `instruction.md`, then follow `output_contract.json`, `specification/`, and
`interfaces/`. The agent writes the required RTL paths into its workspace.
Use `--view full` for human inspection of the reference and verification files.
Round-trip stage templates use `--view stage1` and `--view stage2`; Stage 2 still
requires the accepted specification generated by Stage 1.

## Evaluation

Module tasks use binary functional verification. Project generation and
completion use passed testpoints divided by total testpoints; each complete
testbench is one testpoint. Round-trip tasks isolate the two stages and check
the intermediate specification for RTL leakage and its recorded length limit.

The [workflow](benchmark/workflow/README.md) defines agent entry points, context,
required outputs, stage isolation, scoring, and verification-tool requirements.
Only declared inputs are exposed to an evaluated agent; references and oracles
are reserved for scoring and human inspection.

## License

See [LICENSE](LICENSE). Upstream RTL retains its respective source license terms.
