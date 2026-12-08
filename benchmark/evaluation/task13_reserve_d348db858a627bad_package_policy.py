"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.988c4b441ef8f1e7182': 'b431b280ede70be96170f688681831e664bcf3d73bc1a266e32b20790d9c62e4', 't1.3.s1p.80cc1ff0b5212bd313c': 'cb178c76dde456c55f8aa6dbe1afdcfe0d6a8e11ae2ed3b6a89a06ca0edf3d81', 't1.3.s1p.ea31a026e826052e4dc': '1e4d9827bb72ce829a7111a5008e5cd3f925b8789c519067ad4a4f3c5d91826c', 't1.3.s1p.db390beb7148722ce53': 'feb2cf223b9d80a4067d561f8b0da64009de66563342049a2db66fc0bec723c0', 't1.3.s1p.f7ad411b4d05195f426': '3481efbc9dd88bfaecd3cee575810feb295e7f9cae4d135f209d8a57af668aae', 't1.3.s1p.84ac8b68dfa1156da84': '198d69dc1165d32da64f93d3a2d54049098f4471d2004126250962b1473d2d31', 't1.3.s1p.fae975c9260720c2600': '23e2eb5ae1334e43f74ef02c927ba193211bc4cfb63bdddfcb7be2703ecf5441', 't1.3.s1p.870a390f6f42acbd6b5': '6938cf2f5df0d58b49c94cc683c88c2957bb774c589295d04ff27976f83ea07f', 't1.3.s1p.9bc409d0d74fe2da9fa': '84a805cb938eb37efe4d469c75c4bf35af2ad2978cb2b1fc4dfe2e088ea6ab3e', 't1.3.s1p.b2ad1c24dcfbb00b163': '31e8f98c2144d87bc7b836191e1ad83629969feffcda0d944cb122cfde7dfd10', 't1.3.s1p.3e3ebe3e09a8f6e33d0': 'ff2ffa98c769e23dc124632208569eefcaa63b985d46146c7fee8e84f90bb15b', 't1.3.s1p.cfad622e09cbc2bcfc7': 'b5b7af575e67e1612516cffe9404a5492dd1ff689ddb1c1a7172aa52a6e5b64f', 't1.3.s1p.043ef0625bca50cedda': 'abfad965a31497ebf3107d37f0c00201f4a8727e954dce2efd24bc217ca2bd3a', 't1.3.s1p.b7971cf749f3f0df9a8': 'f18c0620686338e24913b5ca51747776b9b9d7484dad435dfd0ef12ac8b5cba8', 't1.3.s1p.3b001a2f0901c2b12c5': '52f1faf027da42097e973a56439c66058e9798450c2259994d76f8cd13b08b1d', 't1.3.s1p.110c6af777e564dee0b': '32d7bcd3fb7b1ddb2365233d207795e436c16d1c05d6df1dd8ccd08238bb3c96', 't1.3.s1p.3381c02e4025632822b': '8a6f22d49d161c375ef8d496515035cb2d8bcf1d578459b9ad88d1950fbd55ff', 't1.3.s1p.36a9e9cb4dc48932492': 'f3aaab4f7b3e998e2cea840f17c9e57d1787176ce83660437229b5e4ad522c83', 't1.3.s1p.f91fdbb4be81824d5f4': '69de55c427a539064e681a76464d791984dff5582f215c5c881b73724df83a7a', 't1.3.s1p.7a0a7a71ee6bcc1e2ea': 'b89e5b9528398f6d8ad01979c4814fb7fe0d7f3f5a20a196664271e360f93f7b', 't1.3.s1p.6d1683d28df3f2d0fa8': '7d47153922ab0de5ed5b012febe161a2868f4dc6c322810e317932b8b62a8660', 't1.3.s1p.2a21a30a9ff5c2c8431': '31dba1c0c5fbaf7812f4276fd528a9db6452559dd4335eeaf11c0bd52b991043', 't1.3.s1p.8556069780c69a274ef': 'd1ad0e78eb4d4b573d0c817a5e6dfae6d9d16561424a93ba491628fc88f2e6ea', 't1.3.s1p.306da40e63a9d9dacba': '75d61c68eaabec4636da48e6c2e1c1a64c030151730862895ddef5141b56d0c9', 't1.3.s1p.a66362ebd1437c0ba00': '9f50fc22348f3693ae4a00cbe73dd67a65a89f3270c1f57bf5ee17e6a5afe7f0', 't1.3.s1p.72abbd6122ad8614087': 'a5d40fa4010da831d0fc8c85ba0c3f806e7409988598c10cb3cada951d674e91', 't1.3.s1p.ef46d01ae93e29e18fc': '1b1c0e5d7af07a58792e7400a5d2fa709dd091d7a880a61b05e07c65e25c0b9e', 't1.3.s1p.c270c03724ef2668bfd': '47adc0b1b194f46735f7bf4c5a52470732f90df1e3c0e825b59c2370cb1d37a9', 't1.3.s1p.8911f7ae8998f6aba6a': '9711b1bb3921242f170d318c46b97297da353f659763fa43f695bbca932046f2', 't1.3.s1p.1e20bc4144bfe31cf86': 'bec41d887ad73ca2e78e7196c95f56c065909fb5fe34f9225deb3034a23bd6cd', 't1.3.s1p.bcbd35a44f3e8d7fae9': '7ac9b0f7ea90793fc5da4914be37188af033d1ede4334eacabfa35c40fd2b8d4', 't1.3.s1p.5cd3c17324aca3647d2': 'd02e0afe13450534ef5e0c5433b19b75f9ea325bda5d9716771241e52aaf034c', 't1.3.s1p.3637eff7e1afff3c28a': 'bf148c827f73a1581556d2dfeae696ba2e1b8146178c75dd3139ba49ea34be31', 't1.3.s1p.3fd34686089ff9f0191': '789d9719cdb37a53dbaa59f10975aaca9a17600ebf71712f6b9640f908a0403c', 't1.3.s1p.058a0d8a04bec331248': '5e01795ac66f413eea5adeeca6db6ae10ce51d0c2ffab767cf0d25d088079257', 't1.3.s1p.63d0b023c62a0c34562': '823a55f4ff64ae7051a31bcf225d0680f79d34c8e2068f845491713f12e43cdd', 't1.3.s1p.fd2804050a9fade7de6': 'ff8498c4f5df87fac5871e1fd886c5320d36f2c9b0145ccb1669c244ac1bae49'}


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
