"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.ca68ab694caf42d1e3c': '3cd8613c154da662016e881bd35677ab9e662cacbe8a143735217350a6574229', 't1.3.s1p.f362946a0262736b03e': 'a82be7b6eac252702aaafc282693d3f541da1fc48adbb2cfdac79504b3bc8e16', 't1.3.s1p.85c1400598050bedb91': 'c66803a88873354df2e321665cfc6f8848d9447bd4c76b39ff5fdeed5c0d5c73', 't1.3.s1p.b5a71e20e756b817ab2': 'cd4b8e5c92afa7de74e1329face7fcc50b74bff1300ad5bfcfbce69cf3ef24b2', 't1.3.s1p.a499642bd5df07ede59': '82868f9ff5ec4c4d9e73c14afdc4cb829bd5a3f4618a114c6f2ca59d00d03e38', 't1.3.s1p.7192bb7796401e83400': 'c6be75a48295193911836f986c0c0a9e5792813ef9a62f45c08a153001538df4', 't1.3.s1p.c74001eee7a5d694bf6': '18952f8558aa37c51b205f1f5a7fc2e4524b080aa4bd55d9e7531981acaac6de', 't1.3.s1p.384c518daca05859055': '69dd7916bdbbfb6136ce1509595d4645d488aa085779b9aab7be0cd27512fd26', 't1.3.s1p.0a3d83e30c7e87846f1': '36099fa05ccf44ed943324e7b1917de900b27c832e6d7cdc4da4ba64cb3174e2', 't1.3.s1p.6df9228e2719adeed72': 'cbd8fb1cc3c51acbc5d82d9c80350da4fea782903ef7238b7b6d1ca772b3ccac', 't1.3.s1p.5a416f751dfaaaed1bd': '0b9945273fefc5fff2c792c39dffb3c4a4c42804dd86161f4be038c4d2bd9131', 't1.3.s1p.01c001155f23f7d8a93': 'af7db9c176da4c8cf5a10fd8c60a9f0525ba660db48964164d51ba78ff390801', 't1.3.s1p.2757c8ba70ec4bb4dc1': '63dcf631daa6d0b9b114bca65b6c595464031a2e661edc521f7ca25e472cb0ba', 't1.3.s1p.577a6f8b64c65fc8f21': 'd96e41b001b3e9d53ef2d86febe1c36927b7b2d6e2cde10c90a8b69da4360fbf', 't1.3.s1p.ba45fa6d15d7084aa66': 'a25246c8e1473d3fa76482b84e59734b3d9b646346ed1465f0c1e77309860985', 't1.3.s1p.0cf2320cf7b22e879e9': 'fd1430dc2f0199bc9d0b42b16fb9612b18c6941df2775f42fc9acedadd441c27', 't1.3.s1p.5a0650112397d684540': '415d69416b983e82e6d811a3ce7e289201a535d77b224268f474717c8bbda4a5', 't1.3.s1p.d9a02e6ccdacbc70eba': '01832be81c6618d3251abdfec58e6ac9d81b333d4f0ef1b022e3944547e103fe', 't1.3.s1p.92e4fa5cb261e53a1ee': '69773d71422921537900119ea243bf53cb2ba2d28dccb67c8e240b8595bab8ae', 't1.3.s1p.72d8effed3f12c46e77': '73fcd780bf83da3070adb855881c33291aba7ed79a4ef140432bad0b895605d7', 't1.3.s1p.7b8005563aa3c03c650': '94a2de552f4a8c03a0678d8962f0a78fc87618a1f636fa10ce0e553d95ab76be', 't1.3.s1p.7bfdccdbd1c7baf65d0': '973bb4aa66e5ee8c2617cc4ee38d97f76fcece14c9fbf5348633f7d30979f4c4', 't1.3.s1p.053b0bd4f06dcd7fdf1': 'a4a8c940f84e39c6cd1cfe9339d78e555fe63ec6b53e5c82c97c72a15fe56729', 't1.3.s1p.e0c5807220809ba7e77': 'd518d3ae0cb4a8a18706f3db0c1ac7e32e326252b8e9d1a1a2a636e832fe77d0', 't1.3.s1p.b836a2a8eb319553e0a': '141ef66ccf9294553527e53bb4a5086cebf8f8dcc507fd4634ed6b8ee6e444b8', 't1.3.s1p.a28e6fff7249eb7792a': '8b98ded311e5e015a70fd0fc5c54c167cbaa57bac3539cab3f8f32d1ba6c25d8', 't1.3.s1p.647b1e8f43c51ebdc34': 'e661a6b44f62c7273036c84f11a0541bc409376eaaeedf2f61ed5a9c3766ed38'}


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
