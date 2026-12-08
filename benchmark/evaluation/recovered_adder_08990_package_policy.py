"""Bind the registered 17-output recovered adder package to the normal scoring entrypoints."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as stage_packaged


CASE_ID = "t1.3.s1p.ed3542e0d165e1e9e3aa"
PACKAGE_SHA256 = "05a6e0d0da0e872f7df42fc2de60388426aadb6d239afe035ef0ff619bb1365c"


def validate_bound_package(path, package):
    path = Path(path)
    if (
        artifacts.digest(path) != PACKAGE_SHA256
        or package.get("case_id") != CASE_ID
        or package["proof_mode"] != "reference_defined_refinement"
        or package["output_bits"] != 17
        or package["dimensions"] != {'A': '[15:0]', 'B': '[15:0]', 'Cin': '', 'Sum': '[15:0]', 'Cout': ''}
        or [model["module"] for model in package["source_context"]["models"]] != ['FullAdder', 'array', 'FullAdder4bit', 'FullAdder16bit', 'FullAdder32bit']
    ):
        raise ValueError("The registration only covers the exact qualified adder package")
    entries = tuple(path.parent.rglob("*"))
    if (
        any(item.is_symlink() for item in entries)
        or {str(item.relative_to(path.parent)) for item in entries if item.is_file()}
        != set(package["files"]) | {"package.json"}
    ):
        raise ValueError("Adder package file membership differs")
    for name, record in package["files"].items():
        item = artifacts.safe_path(path.parent, name)
        if item.stat().st_size != record["size"] or artifacts.digest(item) != record["sha256"]:
            raise ValueError("A bound adder source, proof or evaluator file changed")


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public

    path = public.registered_package(artifacts.ROOT, CASE_ID)
    validate_bound_package(path, package)
    driver = Path(__file__).with_name("source_context_preprocess_api.py")
    if artifacts.digest(driver) != "803062a0d214f104052aace14e10801b196009b1ee8a242c6df769fed22c8754":
        raise ValueError("The reviewed immutable-context preprocessing driver changed")
    command = [sys.executable, "-B", str(driver), "--package", str(path), "--source",
               str(source), "--output", str(output)]
    if pyslang_path is not None:
        command.extend(["--pyslang-path", str(pyslang_path)])
    if submitted:
        command.append("--submitted")
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, timeout=60)
    if completed.returncode != 0:
        error = public.InvalidSubmission if submitted else ValueError
        raise error(completed.stderr[-2000:])
    result = Path(output) / "preprocessed.sv"
    binding = runtime.read_json(Path(output) / "source_binding.json")
    if (
        not result.is_file() or binding["input_sha256"] != artifacts.digest(source)
        or binding["immutable_context"]["context_preprocessed_independently"] is not True
        or binding["immutable_context"]["models"]
            != {row["module"]: row["sha256"] for row in package["source_context"]["models"]}
    ):
        raise ValueError("The original dependency binding changed during preprocessing")
    return result


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = stage_packaged(root, relative, backend, control, output,
                                  submission=submission, identity=identity)
    configuration["tool"] = (
        "Yosys/Slang reference-defined bit refinement"
        if backend == "open_source" else "Conformal LEC"
    )
    if backend == "commercial":
        configuration["commands"][0] += " --commercial-executable lec"
    runtime.write_json(Path(output) / "evaluation.json", configuration)
    return configuration
