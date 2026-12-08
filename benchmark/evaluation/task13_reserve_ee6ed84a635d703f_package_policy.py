"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.f0714cfc1491aa304a4': '97e0fca52f7ea5cd5aa467c0b97fa0061aff9f790e921735ff4d260e3f92c8cf', 't1.3.s1p.e9d1c68424144b34ccd': '6c00a55982d641611f5361ee10c8327ecf1ba9ada57e13faeab66641026eccd5', 't1.3.s1p.b936ce08184e5ab74c1': 'c475214e756ac09035d324a81bb354ae55584cc3eddcfd808fa270033c114731', 't1.3.s1p.a64f2084b1a8cc08bdc': '2d30dc661275d8de664acdac8061a0092106cc5c259e7d2743f3e63788965dd6', 't1.3.s1p.77749e60870b019e652': '26e99d05102e40f78784841ba42be73e340d466c4ffd6d96dcd3416f9f6e0a9c', 't1.3.s1p.5d83bfba3d9d96ac73b': '22eace82746a06b87a2b87021b5d4eb02b3f9669f08c6593d2ec27102fe321c6', 't1.3.s1p.560915c20a443c27f56': 'e602d0fac11b4e8cf769bc46c59f2f566af27bf0f52dc2d921810987791068a6', 't1.3.s1p.5e5905f22afcbffe471': '303b330348971e1dcaae2b51f630293ae777f27e37a4a6f897fc498739bb3e7d', 't1.3.s1p.dd8dd222b5778243b8c': 'f7d7ac99de2a24b57c3ee60a8b5b7fd80ba799488b0aee3c1e0d97c70b334127', 't1.3.s1p.cf51c27d7298119de43': '0ef2e588d76aa53a1d5917b3effa255ee8230e3ca936fa8e4a3109ee60c81423', 't1.3.s1p.f8c75ad44885434bfe4': '353b80df3d536e1d09752b6be54c31d7477f318648d09ecabd243dea22cee1c0', 't1.3.s1p.3d768930dc79e69bff9': 'dce166e6df8e12ba10b143d6303404f31632b4f6735c5ddb81324ca11b875422', 't1.3.s1p.9bd3c7a526f9111473f': '1018a686c9b3e96b0d53fa225bdd1c14efc58805a7ca71c733c477a62794a096', 't1.3.s1p.d1d97af21a3f178a16f': '79858c33380d4d7871c03915cc07477b3d3f491206a53767e73406474e2293da', 't1.3.s1p.91f6ba2668de48e5478': 'c82f2b2eea7ff79be7077ff111e218f7c0fa2f8428db5c74c84248a7c316f4ab', 't1.3.s1p.d2fd73ec032818f46a7': 'fa0f19c64efd287306886e7a92e41a41204db6971df605014495c52b57fe6c4f', 't1.3.s1p.c36dd7b88c4f22d202e': '7e99c72451bb3b0a6300208779e973082f625becf3c8c663ecd76d859d4934c5', 't1.3.s1p.b78d5f00d9a8474556f': 'b9a90b64a1b30b926bb8f62f104d7d9aa6ee0bac746de81825c048e8ad43e2df', 't1.3.s1p.33a13aca4350c70560d': '63cee690a3afda89ec9fd4c2f410af555feaae8b189d49040b4cf73e74e31923', 't1.3.s1p.40804d5820bbc17ce1a': '1f0e69df2cb508aa8b76d9da8d2ff70ebfcaa8c5d79b8c7363ab3efcaa8892fd', 't1.3.s1p.f2fa034ff960d3eb698': '8f967922664e732ac02ec9ea0a8e6d2497b7eb9140a4a5c76f69310e91de2349', 't1.3.s1p.877aed5a1a0ca048e24': 'ac824b4b433fdbc7cf3e89b1c2f29b0ac8f1e11b39710a1890b105809bb7a7b5', 't1.3.s1p.54b2e284d37108fe382': 'a92f95039d4ea6f2e888b038629bd5ec2d53dbad508ad67d7548961b26d9a47b', 't1.3.s1p.70b85a42e4bc940a242': '5a0985bde1847a751f63b36560836ebd49961385ce81c4a58e0ae5e3b22e6df4', 't1.3.s1p.98394bcad9af1408e79': '288d676c552c8854e2f42bee0be734af86bff109a512850bfe6a2c9ea2472538', 't1.3.s1p.088b8426c060d7885e5': 'da61f374832c2fbef379064885cdbc80a5007669efdf6dbde54b634aa6c8fdcb', 't1.3.s1p.bfdb8f430674624d7f3': 'd1bc284f10f39e64a128e7328f688af6c7a01b2dbb6f2db752cbfdbcd6689882', 't1.3.s1p.001884fb723d98258c9': '89b4c153e78065681b8331751ab646750e7aae243ea2916a3514222d77ce690a', 't1.3.s1p.5fd4451c13ea13a4731': 'a3f3d9424098b8017cd4b309fcd2fc5afca2c2bd88a6f2df2f22d5a1b231e853', 't1.3.s1p.4c8beb7df8fc91f5456': '5855d746cb1bc97d669b782f9eb654f18d783430a2c4f1302e9025c8b12d2be4', 't1.3.s1p.7e5dec1adf84ddcf755': 'efed30c6e9c2e5aff34e24ffc73606bef60f9bbeb82d4a74cdc62ea6eb626bda', 't1.3.s1p.fea5a0de4d81d32786c': '8bf1372b4ee0a92fa886ef0c91035ac1b4d9af6cb8e4db4c296ee2d2c7b1b6b6', 't1.3.s1p.0e7afe58d4874b5cb8d': 'bd67c48555bb99031b49232fa8c9de933f8ebd541ae9ff5711ec86dd018a0281', 't1.3.s1p.f53a8ccf65a530dffc0': '2608deb8b5ee79743abfface02a89ce90667b3297c3340a2dfbe5379b2c607ba', 't1.3.s1p.bcd2297cded2bd22928': 'f1dbc4963d99fd156a291640d9ff37b42e4acb051605ba59351a5c44d3d44c7c', 't1.3.s1p.1566fc65cc272bc4039': 'ae1032b20dbc6c47f2c4d055e26690e0f530e43bf3d1f1e56c39cc17af95bffb', 't1.3.s1p.e131876cf7f63e71351': '6a0279f5fadb4bd61d82787f731b8b21062dd9d477493ca138630cdcc19174fe', 't1.3.s1p.d8410c4b26bc6b7f6ee': '374e2feee9ce5643dd601e216d97b7c1761b2d39aac2014369348edcb9671fdd', 't1.3.s1p.5431c246232224ae33d': '172d9f6e44dad3f321717e841f4133efe0c3e0186e9a609fe62967fa144214b9', 't1.3.s1p.de94ae1c39cf4488679': '9f3e9c87a0d102e11455a4830c2757c4c7b74f9c671ea2173c4e00f90f03c9a0', 't1.3.s1p.a699c56c6749d7193d7': 'cbd0882f4bff9b3dc6631a6ca2948229580ed35341b899a39397c655427294e7', 't1.3.s1p.98e1165a36af71cc66b': '343a4e65fe39df75a569b769c81874e5af97e2db92918a3e6a4d317d94606931', 't1.3.s1p.c3edbf29f4d77da58d0': '7beaf860abf62a8500cb8350b629301ffd7f0f1d6a1ec410786a9d85c087e283', 't1.3.s1p.f7cd537025e2a4480e6': '28a6ea88b86e1e889a5626a1237857d5da91ac38e4d587667a7ae3ce5b465975', 't1.3.s1p.2e9cf44433ba66ffd31': 'd90a3fcb0195a1d73b7bd120728d046797485247f267f0c07f854418900b9973', 't1.3.s1p.8ad8adcc2cd736ced9e': '01a5d024369dc78cf9cfd229e40481b5372a3c5115e91adf389864507e236c6e', 't1.3.s1p.9b2ab2a578b5c4d6e6d': '69265fa60c573c61f1d5077ce15dc4fa8c15140c5a1bb213d225c2e48ea7c8b2', 't1.3.s1p.75a69182dcd29824c5f': 'c26c9c1f9473ac08f243df9d22087fd17b21b4702795627d2010cef4b5a76f7f'}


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
