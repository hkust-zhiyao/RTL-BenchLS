"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.bc86e317691c4f4862b': '8820266eabdd9de0c2c1be999cd3d665c86a62298f9a25f1588ed11680128497', 't1.3.s1p.0007c969853e306e440': '6332e70f0d50dda083c689e22a1788f275dc55c2983481fb91d9ac83fb61c43d', 't1.3.s1p.0d50a22a9c0951e2fa7': 'cf50623bc43e7c0f5e1c0e75ed320db291c44039bac3d3e32fb501d2b35c27df', 't1.3.s1p.29e5719add63bd4bff5': '36516119319dc63d81eebe0289180ba4ab18793389c999bd6fd004908ee80286', 't1.3.s1p.bad9e87c3a3769c9e09': 'd47697b96b8f2a7ab411b719fbe7b35aeed63af4d8090a9c0f3dcd2eadabe665', 't1.3.s1p.d532847420c1ffaf66a': '0a363adce78ef47577a2fa6b009c762c9f33e8985d529277299f80179c59eb1e', 't1.3.s1p.35322e568d7ab150d0a': '151d85e599a052daaad43774cb39f2d7f067dd17eec54928c21fe5bfbc48baf3', 't1.3.s1p.4afc4d7be62d15758ee': 'd22eb480b7bbe22f3260693ecb59b4b28c946f9a8ed79e0050226966b41b8ea2', 't1.3.s1p.bfd21858641730e7436': '618643492d37b2c1e2d4d80d0dbfa6daa7a3e2d4072e7131ed01dd61bdd61529', 't1.3.s1p.261c1fd7148520bec00': '347d1f58104b559ae4158a0c52a83c6e0a8e4cf86ca128e6c9c3bfe0e1f3ba10', 't1.3.s1p.b5ccece51a8faf59a72': 'e63fe1f9f27290c81b59637cd10d557aebc11a5197a92e2551d5e991d9453939', 't1.3.s1p.7391e7665f5e107b0c4': '6644e98f44f49e426886dae6e45b79799f69654812e10152564bcb65888dcc32', 't1.3.s1p.cfa3609bce3c60ae2c5': '5128ec83540e5dfb7e39b2ac5dce4cde6db1b10b9a98fb81f2673a8aed27f8b5', 't1.3.s1p.5c27397c63f16701d80': '398ca0213da8f667a6a0af0641b40a7ee4af3791a92e12dca045dc56cb6972f2', 't1.3.s1p.626610af43ed775585c': '2f97954b6e2f9ee0254f3379ef0591445cfa612bcaa227a3a4c30c766263d0f0', 't1.3.s1p.559ab0d6c4a810cbabb': 'b19283cd7f3f84757bfd50cd5d476545f13c942b6f6f7847ff12e3290b50efee', 't1.3.s1p.c8e2f9f61ba3549f4f1': '0180300c6153ce502693cca17f207f698735cbca28213570f91ba163742fdb65', 't1.3.s1p.fd44756f342f6f7bc52': 'a4c8b28b5fb29f5398222a7821160a581f738919ce3ff723705b486cd3fb75a3', 't1.3.s1p.ceedc18a831544352cd': '5c5b424dab9c42d3d12d3555c107dcceb705483ba3c3bc41d9f8f339c5e1bdc9', 't1.3.s1p.ff3bdc339399762f911': '8ca438f9d7e111a61da992930aeeecd8e570f1938346a01d19571690ff51c9b1', 't1.3.s1p.fca32aa32a8f89fa574': '12deb7f91aa53ca1e897df56e7c1fcca2be51c915689619d0a9a080aede77a20', 't1.3.s1p.20b539c04ab7f368193': 'e5993519aecebd08603f3d8eec6ed76ceb54fd33a907f7ad3cbfb69e00693b68'}


def validate_bound_package(path, package):
    files = list(path.parent.rglob('*'))
    if (artifacts.digest(path) != APPROVED.get(package['case_id']) or package['proof_mode'] != 'complete_event_transition_sec'
            or any(item.is_symlink() for item in files)
            or {str(item.relative_to(path.parent)) for item in files if item.is_file()}
            != set(package['files']) | {'package.json'}):
        raise ValueError('The reviewed declaration evaluator or its file membership changed')


def preprocess_via_packaged(source, package, output, pyslang_path, submitted):
    import module_formal as public

    path = public.registered_package(artifacts.ROOT, package['case_id'])
    public.load_package(path, APPROVED[package['case_id']])
    command = [sys.executable, '-B', str(path.parent / 'module_formal.py'),
               '--package', str(path), '--preprocess', str(Path(source).resolve(strict=True)),
               '--output', str(Path(output).resolve())]
    if pyslang_path is not None:
        command += ['--pyslang-path', str(pyslang_path)]
    if submitted:
        command.append('--submitted')
    checked = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if checked.returncode:
        error = public.InvalidSubmission if checked.returncode == 1 and submitted else ValueError
        raise error(checked.stderr[-2000:])
    return Path(output) / 'preprocessed.sv'


def stage_bound_package(root, relative, backend, control, output, submission=None, identity=None):
    configuration = common_stage(root, relative, backend, control, output, submission, identity)
    configuration['tool'] = ('Yosys/Slang complete four-state combinational SAT' if backend == 'open_source'
                             else 'JasperGold event FPV')
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
