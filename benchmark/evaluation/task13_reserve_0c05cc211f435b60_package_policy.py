"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.a21d44aaaa572c7716d': 'e5a6eefd4ee7511ac169ac636827b11b0ac2ced22a5c5615b9ca367c343d83b7', 't1.3.s1p.e495b43282eed50d8ef': 'dfdece4bd5f88aa8b23897e7d901e14078d780eb38d9e973303bca569ccc0c15', 't1.3.s1p.ee88e2ff57dd0b9e5f4': 'c147b1c12ca003a1554efeea1cf90c9e6224c6788f4f0ed45e5b4f8ca8196c37', 't1.3.s1p.c77ffe06d98c58e82f8': 'c5ff63c8592768197408cc6f6c512da13073caf719035b763ba7981d79364f0e', 't1.3.s1p.d480a0c7927548e5c76': 'fe8ab8be769b8d7b3b839aaf8a232c8a7eeb1e696346bd1ca0fa0c28219f9f81', 't1.3.s1p.d813f085efba8765aa1': 'ea6bd12be39c3bc8d91fc57c66a78f0cb354ca4fa70e7cecdacce92cfd0b27d3', 't1.3.s1p.689e518962418de0a4a': '55e7fa5b5728d7ffd08922f5a47b7504eb5f760859ced228aa7597b40bc9916d', 't1.3.s1p.1e76e97bdce929bf047': 'a20038be30dd027bffcb3313ebb94e5f69bcdf62be0c9fa957a3f097412d532a', 't1.3.s1p.c039456a937bbf14417': 'db0e9a5b90f18b164c52afb95ed1edfa46383afe9a97264b9d72598def85fee6', 't1.3.s1p.f7df3e899a1b71c20ff': 'db9f1011566964c8dd4f56a380ee18148e794ac21e0525788d61845b21469710', 't1.3.s1p.96251c0be7d2f5330a4': '302adcc06c110a7be64bcd42e86d00b50800f0bbb215536ca0e19615245765ca', 't1.3.s1p.07709311418603e1279': 'a5880b2eb063a59f2a59008db25ce426a4d6963cf8d4ba0538272012004de51f', 't1.3.s1p.cdb9fdf0ec2a1844a14': 'f6264aeaed2ea6e835848289f112e805b509d7761b60c8272794cc28b9826bc8', 't1.3.s1p.9464f391a25c4dde7ff': '686fc2d7c37b23fb7f669fa71506882b8b1d266aa5cb5c46b9d26c918e4dedf0', 't1.3.s1p.546bbdbe66ba2274c53': '3cb5a44bedf17f3a89f057250dca519ba1a868ec334f8e494828a541ff67860d', 't1.3.s1p.984b7687398a48a774a': 'f5c2e8af77fe22f75297c8ff3d9645384428dd71671162cb773b30699bfd5292', 't1.3.s1p.2e0e593fe32e0da6add': 'd6d5b3819d00ea8c400781ecb3bec6d19a49b17a79afc80cc7126eaa10114f5b', 't1.3.s1p.667db7afb32db9aea0a': '163bd482024ef3873b164ed558de98bc472d081fc8ee73aca251e74e9b63aa30', 't1.3.s1p.dd71e905bc60aeeb816': 'f9885837e657916b7f96e97576c83261d5affc7b4ca5a31d6e21b9596fff02ff', 't1.3.s1p.6db3bf6965d23f184fe': '8c3b326e8a02da756b0d54293e0868df2f84b83c84a55cc3d324af9d923a26a4', 't1.3.s1p.a9edc59c49977369d36': '6711098f38fd01b8e3b33efaffadfcbb3977b4276fd4eaea897516bea85f7fbc', 't1.3.s1p.f973996d414fd30992f': 'db5f48456b70734e1911a0bebf07ebe9ff9959cca97450360d61a2d57bedf95f', 't1.3.s1p.aa8df818e6766162e7c': '6f6e0922eb58dd9739a893597eeb44565a55a17f69d52358e40317fec49306e6', 't1.3.s1p.bd513e15c39e14f1336': 'e5483612947061292b0e49155b8a3973a549c5c54b0986109b497d6c0a699116', 't1.3.s1p.0f7ad039ec33036cd44': 'cde3b914ab6bb4d62b8daf2d03666cee9cc2ad7b1d239951c54cbf39a335bfaa', 't1.3.s1p.c0ea1e3cd96bcc135f4': '20e0b4b43e8fa43900339cd0ff5ae4daa7b7f197fb6d71c0faa2db6a95756588', 't1.3.s1p.017ddf62da1ce5032a2': 'd425608e971394a0c130bd12d9f430f8ba37ccceff2f8f21ab4a74dd04d44b6c', 't1.3.s1p.214d628d14e12428897': '87c336e3d983217ae724f79973e2f6d67132a04505a42852ee359261f38f6618', 't1.3.s1p.1b5ad6bf5bea8c79ce2': '5aaff55abc6eb70561527aab18e5c911f3b616393dcc9ec40ce399e64e41f34e', 't1.3.s1p.a4d93395451c9cebdd8': 'a7c319f3b5a984eb277ca2cace9aef0c8e6089862f8bda6c07373e29fa6e32fe', 't1.3.s1p.1ce0e83a20778e15c3f': 'f0b1f3bbdf277371832e3444bcb51cd3a919a8b654e81d02aa9bb57ac74bc43c', 't1.3.s1p.5e96a863e344d93824b': 'fd7f709904c4c8437024dfbf944501f0007d6adadd1c813d5ab25946a9d64a55', 't1.3.s1p.e3b6a8513ff5a3a73cb': '070fd46a203272f30a33fa7167322ff14b3f1b4b35364790fd6f5202653ea8ec', 't1.3.s1p.042de289b2b424a4167': '8a522af2e6518776fd330cb628d12ab62d8f59d387df92fda987e591df00fc84', 't1.3.s1p.3e5b1318708a1513419': 'cb263dec2a675bfaf13c7c1564dcf3421a3d80a1e00f69001a7904e293be35aa'}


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
