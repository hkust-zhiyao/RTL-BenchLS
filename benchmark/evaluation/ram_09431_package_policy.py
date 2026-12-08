"""Bind the registered 4,112-bit RAM package to the normal scoring entrypoints."""

from pathlib import Path

import artifacts
import issue_preservation as runtime
from source_expression_package_policy import evaluate_via_packaged
from source_expression_package_policy import stage_bound_package as stage_packaged


CASE_ID = "t1.3.s1p.f8b392c5909bca4de6d0"
PACKAGE_SHA256 = "5f9caaaefd0c415c8e39b47360c68490efe29788f99ea8d1e3c5e4f689d23b53"


def validate_bound_package(path, package):
    path = Path(path)
    if (
        artifacts.digest(path) != PACKAGE_SHA256
        or package.get("case_id") != CASE_ID
        or package.get("ram_transition_contract") != "complete_retained_single_clock_ram_v1"
        or package["event_contract"]["source_state_bits"] != 4112
        or package["event_contract"]["source_known_initial_bits"] != 16
    ):
        raise ValueError("The registration only covers the exact qualified RAM package")
    entries = tuple(path.parent.rglob("*"))
    if (
        any(item.is_symlink() for item in entries)
        or {str(item.relative_to(path.parent)) for item in entries if item.is_file()}
        != set(package["files"]) | {"package.json"}
    ):
        raise ValueError("RAM package file membership differs")
    for name, record in package["files"].items():
        item = artifacts.safe_path(path.parent, name)
        if item.stat().st_size != record["size"] or artifacts.digest(item) != record["sha256"]:
            raise ValueError("A bound RAM source, proof or evaluator file changed")


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = stage_packaged(root, relative, backend, control, output,
                                  submission=submission, identity=identity)
    configuration["tool"] = (
        "Yosys/Slang complete single-clock RAM transition"
        if backend == "open_source" else "JasperGold SEC"
    )
    if backend == "commercial":
        configuration["commands"][0] += " --commercial-executable jg"
    runtime.write_json(Path(output) / "evaluation.json", configuration)
    return configuration
