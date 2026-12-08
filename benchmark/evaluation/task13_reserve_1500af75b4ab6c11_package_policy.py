"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.c038e24dde7ea4c5b72': '29669d70dfc487d30b735293e923335cf44325b67c4b28be7bd9d2dcdcf2e272', 't1.3.s1p.ab51df35ba4912390df': '361d45fe661e33bdfe5c72a39abbc64acc5431bc7807f0936cc30a18863f46ff', 't1.3.s1p.f5da8e8ca11a247d251': '8bec3bb4b2d9cd36917cb9ad515f3ff94da637e73581551586f859ed5ee84108', 't1.3.s1p.3148de4718358314412': '7f87cbcb5bfd2a74293a93316b60d54774440c142175734479c2dd22cf36fabe', 't1.3.s1p.d363d5ab48f6fd7e61c': '5fe5a39586a49f1ef3adf47bfc6c2ffb8727ea03b3aa3e5bc32bf51ea0de0d1a', 't1.3.s1p.86feb37470185bb52ff': '88d5e55a10ee7d7d0314c96aa47361d38dc13e15b6867b0279c42aa55eab54d2', 't1.3.s1p.85e27b8a20657b89135': 'dee2e4bef6e8e4e96e34b28322461ada8a17d1ef33c14a8a71a03d29e8c9b221', 't1.3.s1p.63135c966169bb4c11f': '82cfc836f7e549e05a0df7cca33e01014e3eea3388c0eb3dcb1331775043d9e2', 't1.3.s1p.27dd6f4f385f28db6af': 'ef74224b8e11639f7039d781039a7f3dd638538140d1d10a7bed6c1749f44484', 't1.3.s1p.4b9464177c3f50f2d1f': '25bee8004b403ea55864eb70183335a1352e2b179590ecbbc9e441474f346004', 't1.3.s1p.c332161af0dd4bfb0d1': 'fb6e967f9e5adca3b87b7418f6ade82cc7821bc2e9a236fcf9e056de0de21270', 't1.3.s1p.e71f3e4c02b909d2594': '96991ea4485734711b5a089e8a4c9f327b7921479bf573cf91bc6cdefeac0ef9', 't1.3.s1p.7029999c5995aaeec00': 'c64049428bd104628c31901e7acacfd491d1cb96e2c2856dbc6b8097ba3778b9', 't1.3.s1p.e1a8c19d140892db1b2': '5586cdc3fcb85026d17161401672e2e6711393cbd33d3e67d388a7be9e5f839a', 't1.3.s1p.1e218e144a510c37b92': 'd9dc5f930ea440237e6a7bec8a329467d39d60866c2524b8e24258410287f6a4', 't1.3.s1p.393939a46a9ee997018': 'febf9f8498731bb085210b3f65c516b29af76642a23017c3ce455f8fd7d92f90', 't1.3.s1p.3afac6979b67a5b091a': '242cd518e60c9e08c2749d513a079779f5d07f4a0f7c32f33dba0467dfaa1aae', 't1.3.s1p.d15bbc590d2938429fb': '1cee50431c01b852b87e1231da2f4e2e1ed048c01964b7f22017939218dbc002', 't1.3.s1p.76af95a616f24f5c5e7': '197a578a7c395f53e37edb3fbbef7a7edbb1d1888d5bd1837e70c146ac1a6129', 't1.3.s1p.c474b42d9650e5e5abc': 'f17f1b9de326906ed7d07d1c8a24995d2e380aad3394d47ea83409fcb8f89f8a', 't1.3.s1p.e4e939d77dc54ce6418': '7bcd22379f145bc3c5f020c703713aa18271b1e62342f3863f03d424cf6a8690', 't1.3.s1p.0477ada26dffd597d28': '4c0063aaf52f78c12ab4fc0700f77365736cbdc8067b3ee26e23617cbd104844', 't1.3.s1p.e08c4436bec0d079d7b': '79b8c6a2e83d734667ce294ac08ae2c7a198956e96e08b3825051ac7f9391351', 't1.3.s1p.2b66766c3c22950cd6e': 'b55d29752e0015f9b7a0df917c4b2adf392df54a2b5d9a3fd5e8a38495accf8a'}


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
