"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.faacf4a565f2d82fe5f': 'd0cb748ca11520c808279a30ce9109d20e2997eca61093eaaed5cbf504ad9751', 't1.3.s1p.ee5de98d1f1342956e6': 'b3620b009e3fa9f71083af5ad09020ca9ec42f0e6e9b1c8ac898e0e86e974c67', 't1.3.s1p.cbc785c768c92e18efe': '276eb4bc418c25eb901f29db2fb490ec0d856d73f8e75e729560ac0990094ed8', 't1.3.s1p.bcad1a57a613fe5067c': '9f8bb9ac85dad097ea28591e426f78c2c27ba1a6ffbe50296affcdd66336a16b', 't1.3.s1p.fd68080111ac9f32d4d': '06fc63fcdb51510a506e0d7ad6f25e49547548a4edd671b38935014fc4aaa925', 't1.3.s1p.f1210f885e176045e72': '9d0175b8dc023bab034e0ae48d7753ef612c340230d0a1bc711d7884b9806894', 't1.3.s1p.7b2fbb40743cab27f4d': '62b7049e59f58f7ea1701dee6bf5c4f70a54823921753fc7397c8ef0f0a248aa', 't1.3.s1p.0a5cfe388435793dbdd': '316250b0c576a22e6d1aaf1b0711b833c35e244e9e51d0ab9ebfed763ad79da5', 't1.3.s1p.86f7a884d07f6642747': 'b8cb0dad7e4149dbaf1340d5f7806b3950e7961bd9910aa9c86b33cfe06f0edc', 't1.3.s1p.0e3400e0ec4c1cd9354': '93ee610035e4743c9fca13c515a9da50c427d891a0e01a1a3a188d6b8f23024b', 't1.3.s1p.e6fd8df692ef0851d42': '2fa328e09b1aa4e4b8ff9eae7d1d69628f6fae30fb69158a2a0455ce7a86eee2', 't1.3.s1p.274c2173644259e41a7': '4f3fdcab8e57eda74b10a2c8e183e98906825b276106373f09523b5052e95afa', 't1.3.s1p.775402e6d99c8a31e8f': 'be92c214fc3a0910f47b26e354a9ba066d5480fadf7196f5ffaf9dfd74c06b7b', 't1.3.s1p.83f51ba7fddf6fa2934': '8dba103a3cdd1aa2fabd41297baa832878818d8a30566e22b6d38d64bca36b11', 't1.3.s1p.4f05cdc0aca7a073cc0': 'cd8fd6b72b271c28b0e3f4516de3a4be073843d2dc5bead247d30c96fdafd818', 't1.3.s1p.06b70355c76528f4c60': 'bec1a7ec8662b794a6640bc07753ae124223af9a47c735935522caca6120cbb7', 't1.3.s1p.118bb0894fa5eeec069': 'dd233a1c78ce36c63b389bb105a9e94e9161c3066f5d05f215c68c9e73b63266', 't1.3.s1p.0d04cd047a6cb0f0bcf': 'bef2ee4c77be3559d04d28b0fd198831219561bbfa2c7232c41b65702a6159fc', 't1.3.s1p.61242b5dd2e58e85bfd': '4ed81010a2d7c3386b21ea62582359b55e12695e25bdf7664afd871e78c95493', 't1.3.s1p.c8dd049fb49adcb02ed': 'a1f096da3326c14a5762497ff064c7c93db56d081334130ba8073c89d3256415', 't1.3.s1p.46732469e62fcb9c5fd': '119068d724ea03ec4bc0197dae0e4d839248cd2a113ad3802f712fc3c737ae45', 't1.3.s1p.0c36015c66ddbd6c186': 'e45a6f9bac39602374ebf4a14298fb88958d1afd1ddceeb0eda800ae472ad528', 't1.3.s1p.8f8c3d34fc2a2fbbd51': '4a4f35c5fdf1c90ae23c58b960548ae1d95a53052789d88af3ad3b576dd21061', 't1.3.s1p.9b226b002f49b45f8f7': '282fef47527ab7ee8da789d24eec9aec316a4914ea37803f06f42b4f05a7cdb0', 't1.3.s1p.3be4d3c21c27df52de1': 'aa96a2afb4d6c4512554bd86080f0a49e122490d95ce1da4fa11a792d3ef6fd2', 't1.3.s1p.26bf431d74ff813efbf': '6d68bcea2cf036dc18b22eb1dc187e566ff4b80b3190b0f1995b35ae21688f37', 't1.3.s1p.bb448cf1fd049524411': '3839b4c1dd0685ba7a4209820271a1232dea3ad897a9a4ffe65d4b8f64aa9bc2', 't1.3.s1p.cb8b23fa2418ac04aa5': '6dfe78a10d3842830c2b2efa5e90f703a5a2e015f097380904eba451c6931475', 't1.3.s1p.56eb302bea19ee39e05': 'd26ab70135f2263b821714203a5840cbfbcc8d12f0a9632fe3ad40766a1cacdf', 't1.3.s1p.8bd3aec9ba12655cd84': '8ebb3eb86a835b79dff1913dba1df4392cd3c709fbaed881c8a747ccd66df7d9', 't1.3.s1p.09d4a08b1b1394cf90f': '2eb3921e7d73f7a4e7a2c0c7d62131231e3087ca5f650bfca36b811d39c7db3d', 't1.3.s1p.b6c1f389b7f2830352e': 'a8c42ed2f812699f6acde2cfa715e51878e8bb30308ccf26a0d8f1ad66e6851e', 't1.3.s1p.bfc0e106ba1f0083134': '4c8f12ceb77652ac9b1451e06a460f87782ce4d6e0e111e5e2d608bfdd3c8e18', 't1.3.s1p.f2f3a1f7083047fd325': '6dfd64f82be4d980c65831f866b16b8a48464182d45bb1577e1273b179bdb300', 't1.3.s1p.8c7f2dbb64a0de3be60': 'bec13a93c021f16cd48faaa24110c270a3da2808bbfe93822e0f22fd97b45edf', 't1.3.s1p.52a75a2947814972f42': 'bb08913bbc84cef9438b5433d96bed3f488d9fd3fee9b02967365e9d90ef13af', 't1.3.s1p.d6497f4e4038ba974f2': '12cffba5319fc8704ca0e8dd616fbee9a1f83266862f4e12969c4e83a3d1306e', 't1.3.s1p.a958301ac765a4163d3': '1590f180e6d0326a5c90b57d741e769bd56c299d3cede4c0ca0a918e9b719673', 't1.3.s1p.b3fbcd9d2176ca7ee96': '95a6027ab68442b354529c6ca7504d1186b3f28c721b213f934bfa0ac10d0e57', 't1.3.s1p.71705b293d2c6eb166b': '3b2da3dddd421fb545e01a9230e3688cfc910dddf7041fd86b0f0ad269218ec3', 't1.3.s1p.43da6347c3a86cea903': '0200d4e8801a765b8c1c318cef63dd884c3d52ec69a1c62cfb369c1740637ad0', 't1.3.s1p.bbd1d2cde6708cb10a6': '9bc5583767e3db34dd9cf07a3380d163b635854beb53661fb13bb0c47b7d3c02', 't1.3.s1p.824c32de738947d33f3': 'c316c224a9af01c4ab5605c1736913dd4cae9cbd65a8987b68b2e1ed6517d369', 't1.3.s1p.4e2ca67673d15b3cbb1': 'a7636a636c3bb2c80881b40c47b9bc50f41b8ce297655e1a09df65661e5b78fa', 't1.3.s1p.93a9975041fff39d97e': 'f2248fe9995ff3570717b85f4b9839253d0c3af6ed904b7098159584cb840833', 't1.3.s1p.f061cb14133c38b81d9': 'e9514acec08e108f2e9916cbc0161fb9b369c2e95f96e36f40aad31302ffebbd', 't1.3.s1p.c23e7a34b4ac08cd1b1': '6aca12177aeb7551bf214a5fcf7f211b1eaac2117909ad746caeda00aeb64aa4', 't1.3.s1p.90da262f2a9fb3483ae': 'ef1e504468513ae7206202ad1234429969523f2bd91d4ba2ac715368ac3613be', 't1.3.s1p.2c8cc296f71395f07c5': 'dd306d569eed2b78053e7eee779e40c4f48e9de13f084e7b1f8ac8dec70ad88a', 't1.3.s1p.b56e5ece40c69f56f96': '828179700d97ae954786adb0ff7f8ebee6531e3084d20ee9dd20aec388a90d0d', 't1.3.s1p.2a4ed2d7d106c12d197': '1b5cdd6ed45e6473affa20a157fb7c7e711fde1103290d64f43b88bd67e55912', 't1.3.s1p.8e1c8f24649fa1d88d2': '37736a675c9be8429995b79d9e0de6f9ccb0e9119aae07bb5fc3336e6c6a525f', 't1.3.s1p.69832b868c999ea87a8': '059cbe3bfa1bec501f0b133f195c7ed8ea5bda06b15e850b945f7650904a8a53', 't1.3.s1p.33dcb0ec8b05bd7ef2e': 'ee58bb59e64f3b13cfd55228a14b1cb96c062f5e143427374f73844348197e0d', 't1.3.s1p.35b45f7ee6fba39b292': 'aabe7a26d085971fd555d889e0a2583d2cff8c4ab92077a036acb9310a6357f7', 't1.3.s1p.6ad6a4e13fe83ee9aaa': 'd3f75730782981ed24c36a0e9c5a0dcaf81d1088096f998778ddecd3944e3bab', 't1.3.s1p.39806e78cf933d537be': 'd51672fe589f7167713ef2b94f6419754f28c2ca5a5af341d07953db4dc0f5b0', 't1.3.s1p.58ca2c7dea2de7890e3': '784008a820677e813419e82495bec4ca29088c282bf2eb5ef580c7b5191a3791', 't1.3.s1p.eb3b49bb50ada174ff9': 'f5fa3dfcada11453dc34ca51d5dedbb58a95fa117e2d3cedd3e1600bb3a7506f', 't1.3.s1p.f31ccd492bca4629a1f': '64449f31cd3197c2de52213206aa31b9b95f3cc448591c38668af3b25e10ceaa'}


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
