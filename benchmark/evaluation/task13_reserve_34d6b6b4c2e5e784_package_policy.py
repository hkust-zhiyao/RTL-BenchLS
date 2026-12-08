"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.57b80da3bbf9b603a5e': '8323dcc012313e8b06436ac5ce2898a66e8ac188f474a0a4de6208100df68ab4', 't1.3.s1p.09faa8834e0923a4127': '599a98e04dacdaa8da69582b4aad4c9c6b1dbd1991ab32bac39d579abc071bb1', 't1.3.s1p.6d04b415213681940f9': 'ef01f5550d07d280e73e28d21a80c5048750ac2edc40196c2fea7912b20679e7', 't1.3.s1p.b72703007f1f92c437a': 'b461650c0e33aeeb99aee912c88785e272a9edc1abe5458ec5ffd91df7d9c827', 't1.3.s1p.68a838708088e3a7745': 'acb56b20cc1f4cc0b20829e06158fa1b556cae9944614c6a4929e1c1fc70fa8e', 't1.3.s1p.a4bd38eb3a5b31ea2ef': '825b2d3db02bdb96fc59744864cecd98bd4ab4a165755f692b16e76ce650694a', 't1.3.s1p.0f09a6cb0a565fe316d': '9bb99f552f8da82e5e5c1d594f5df085219d31e9b8a8b0476c665d34fa88ab62', 't1.3.s1p.6a10e4f476da1a5ec68': '8c3bbb040b9f9017972fce5643b49ccac9c9482760578cdee9ca8d161f47707c', 't1.3.s1p.fa569f6dd1da90ab502': 'ca9a28b23c297068f1064c991678bd977f6d42243f7baaebafe6a3ac7ed6c822', 't1.3.s1p.c678bbe181e8fd61280': '35e95c2b988b802a8d8616856b1b37c0a1bdc6cbadff5373d6cc566baa5a6704', 't1.3.s1p.71bc471a6443bee4f70': '8fbba1ddb13468eff4cbdf2470342bb26802f1f5aff488fe87794e00971e2d47', 't1.3.s1p.6f761fbd3df6df134ad': 'd2fe63698da713d4035a469611595947867a62542a116d8f0b8cd2bafbf75875', 't1.3.s1p.0d986de6039bd78945f': 'b5408d5ba43fad6a764e865874c9f2c89e0bc2c416f579af63f3a5b251013f6b', 't1.3.s1p.09a98109706274d05f5': '9518c4cf8f6809af851f0bd65673694e06ed0e2b3557365c124f76eb941fee23', 't1.3.s1p.e3f1d7bb8c8d1c7a4f4': '1224f6bc367b4da299805dde00f98e722f5f53716382fa589699b5d48c352867', 't1.3.s1p.2637206b58d78b7d8b2': 'b16736744c2d8e5d10baf1f2d5701ec0f29c8beca9e59fcab87a7a78873a382e', 't1.3.s1p.d46d4aae8fd8aef25c7': '667257cfe788b73c504a3cb1de7897bbd8a8585be4ea05ea55bafa4f8d4055a2', 't1.3.s1p.8420dd6c72eb8e775fa': 'e41b5fa97cae757a7bd60a87ea468513a701e9065b0bb0b70810fbe93756e699', 't1.3.s1p.d16b96cdcc850d85d8b': '55137be1fe8ba81d20c37237dd3f1a15fb9782f0493d9611e4220a00319295a1', 't1.3.s1p.d9ede65de1bb2930174': '69a68462d0e26eddbfaee7f70baf27030078c86b9bcb516bafa23c4ffee51257', 't1.3.s1p.74f973572c73c24712a': '3f9b69cd141b77771712d26e5d6e6f8e4b07156d2ee548c759b1971159356086', 't1.3.s1p.994f377034cecd9b24e': '050deb272d4858ed1349ad9d47c8af1fcae147a09f7ea2b9551a349a383ea495', 't1.3.s1p.c7136e7c7ea7bdc3cb1': 'be8854a1c945a05b2726d1f07bb998f4f3d4cd56c0885c8f02db51e221e61ff8', 't1.3.s1p.1d75ac81f8e74f28ca8': 'b862679efd414aaca448f1cfad1260a6fcf6ce39c8a98939b906c6c14ba6cbf7', 't1.3.s1p.f99ddd7fda5c11e3064': '5e74235e9512972ccdf5275bc1640b13a9a8e593d2bebd0bae41b37983cd820e', 't1.3.s1p.8356441a95ff2d2f3c2': '2477d89577486ffd28fb89728211856c39128f794c4f6c98f6b61838541843b5', 't1.3.s1p.30992f07fcc743d3279': '43bc007c3fbaa8e439dfce1b094549a66be7104749b131a14de91c994e2b8874', 't1.3.s1p.e26b1883668ba69b8a7': '32dd48297c586e99969750d46fa6647ed081d2e99f4110921d58dcc8382843c7', 't1.3.s1p.bb5dbe1a77a4754e34b': '72d4c0fcd6f5f9c883fd1d64d8f6a62eb982deb25115bd107b063e4482ebf3db', 't1.3.s1p.6eed3199848418f749b': '403a2cd6e05bdd0bde1aeed53738d9779c1d354a0278dd3cd01561fb3a23dfb2', 't1.3.s1p.7127547f9a51843fcf1': 'ef463a730bf897f40fb79ede747662e6cf592e9910191cb67709ab91ff3a503c', 't1.3.s1p.8c544f232e7d674fa88': '792ca3066ab7d25219dda8fdcd2fce094b98a4371304091979274e3d3f0fe444', 't1.3.s1p.3e982d095d996e5d6b4': 'debbf0d29d20948683eb38c69a2f9298ef4f939fc64280eb5a6f262a43614cac', 't1.3.s1p.8b60fe22dcf04fa174e': '363cb62a7fa94307fdc0073e98223b957c918e349a780502143e1bbb8b5b56d0', 't1.3.s1p.0518e82b2c916f09746': '392e669e9fbfaf49891ea69db3940469b78bbcb4cd0dbbcdfcad865ac57c83db', 't1.3.s1p.bbaf7fbcae6826620ad': 'b47dd4a4592f62d66f395e5660393153df7c1de2ab765517592bec5389aff084', 't1.3.s1p.aec35aeb21cbdc165a9': 'dbeea9de91a47bc5dd02e5496efd04acad2ad5eb65633c1aa190a3a28287f3eb', 't1.3.s1p.dc0153dfeeec7986b2a': '9f5225b54114f01fd16e90ce157203807da5c1a3c112212d2450340bd8784932', 't1.3.s1p.19c184846677acee858': '9b4d9815c28fac63004f1c21a4c03588c64176de4984660508bd57080361f556'}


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
