"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.c621ad78d13bda47b10': '973eb87626589f782f894f5fd095e7d7727036d155068e59c30cfac77ad95b35', 't1.3.s1p.a690af5637d3dff58ec': '96d6dea51d6ecb8b3eb07c9bc8e3719e5cede3d5835fc9eaff621d168dd6301e', 't1.3.s1p.e66aceac5cccd6d90e8': '825644acdd5e67869ced4fe53ec603c6ca2e23aef473f88975e2e6a46b454fc3', 't1.3.s1p.5b0f94eb9ce7935bc70': 'a7a9774636d2ae4697e65d3af333a5e22b5bdda050d48b05095a590f98e5c37b', 't1.3.s1p.1f6c650356251a9ea57': '3fe7fe1ab6bfd9ace39a055f56646582b3f6e9cf09e8e6f0db2debd69263cbe6', 't1.3.s1p.8e03cf78d0d2583c450': 'e9170c921f0e6fbaf831ed1bed46909d4cfc5b1970372f46eb8ffe821c25b155', 't1.3.s1p.49d5f1a2f06e3b9d7df': '1327692fe2f15f21c8fb998adf052e1ac307c685af16c295cb56ad5817755a4b', 't1.3.s1p.510a5bf1b06a56749e5': '5d308e4718200c60814d0cdc87f6a506e529bf98fd8542404ab41135066c9e71', 't1.3.s1p.608286e5a0113989edf': '78a7ff8d035f6240cd39c70f75985bd975513df159bc82380e20dba4639921cb', 't1.3.s1p.ad333b2acc2ba0a8d18': 'ed125a8a604cdbb940c52b20cf75202435f8645a87b4e5813bc94c4a8c87e348', 't1.3.s1p.5f083c39e7d58b83a2c': 'bd624e82a94747cd0bf9d8c98e4171a6d2a19f39011729d439d2b5b6e0d5ec9b', 't1.3.s1p.7c0721b98ebf40229e3': '5591064a88232d5e3aa79e81ebfd5fe8b322c959e77849435766bd33e15e4073', 't1.3.s1p.8a903712e12dbb8bad0': '12b9a8ca3ea5bf6494d84d593a55e20d0019ae2ca9477792bcd326ebdaa8d768', 't1.3.s1p.b6a30d57c84dee02f59': 'b6688bb8bd287dfbb398bcc5961c08c06a50e7134219491a9d6d694d3a641bc4', 't1.3.s1p.7b596c75ecceebb0fe0': '4bfb5b09cfee9818ac43bcdfea4ee38bb731332badffe1908a7981e795ee35cf', 't1.3.s1p.d2677d5a0ec328e1e09': 'c76d801bed176e46226ffac8a36c21fe011ff5b3672bac19d8ee082b22490993', 't1.3.s1p.467111bd398d0007480': '1fef433fecb4ea6aadbe06f0a61154f3d1f61909160732fe22ed6c5a00049574', 't1.3.s1p.3675c4fa3bd7f6ff7d6': 'd7defd5d705c5bcf8f3e4f5b912de3e1ace7ac7613de616882113078b1d4cd3d', 't1.3.s1p.d0b31f007a831ee8136': '82d8800b2eb7ad4a626430f49fcebb59ff196b0e3d63511f02bf9ed5d3453025', 't1.3.s1p.29ab2035d4242823644': '608a32abe027d20c5ad6da88a527e9bee22bd8f1e1b0753ccb78e24a2efc6940', 't1.3.s1p.6eacff6344f4b03090f': '7e444a05097803b832e9b9d51025f561b23e8ce92dfd2ce4fa4971f3f9bc0f32', 't1.3.s1p.92290b924f5413b362f': 'dfc78b547918a454fe0accb77599d66bc4054e9f1b2626d485cd5ce6e7b21d2f', 't1.3.s1p.b966588fd1e9b5db9a0': 'f16b4c53dec6a696d5b9983d54fff099fb9c33c7cf362a820a7f6788298fecd9', 't1.3.s1p.52095a406af01f0a1de': '05c3fbdc90ef597a58798fb3e79132da3e60febe786f1d3e383a3ddf02ca8714', 't1.3.s1p.78ae342452253470101': '805a0dad57ab495dc89c165181f6aed13196b70246a8d75cd4fd18b7d048bc10', 't1.3.s1p.2a006be566b09db2383': '9678c799b81babfbb3386519a0fc1a0636456dc91428689377cc8ae5d2bdfaae', 't1.3.s1p.a856108860a9b04e883': '6295f863e573b81b4d513044cb1cc75753c3870ccc9c4754570b2c6c191c7170'}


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
