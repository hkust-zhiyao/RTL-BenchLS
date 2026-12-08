"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.1.review.9f2640f53d936517028de6e1': '77a9121efe179de8be8f60f4ab53db3f9a7fc8c5a4fee70fb82aae6de46c27dd', 't3.1.review.ecc98a9fa0ce5e008e114f8e': 'a18f52f52029b9801c4c3376b483a6d4f6d3e9b42370f6ec841f0d29caca1096', 't3.1.review.0c472562b595a03f55224ab6': '9e145df3ca22e4a5c5c9224d3fe8f86fe62a2a70f52ee7caceb14b9953a1bebb', 't3.1.review.1351eec7e004b261f60602ae': '439b45b9b682f933c81570d6eefd7b9197244790c91637dd96191d39fa1dd4b5', 't3.1.review.87b199012ad6024086760824': 'de4f06345a80f6fbb00c11a176a6ba172da09406416d1a9fab786c3a541eee85', 't3.1.review.14baf2740d81f4ba505bd8f4': '94ffa947c64342664f2437a8e1496c36664a62a58f97d6cc79d0b3070c18c3f8', 't3.1.review.c10b6a5b09863f929701f7ef': '97cc1ec3e8a41cb7aa56e4ddfde28c79c0ab48a3f329ba5a5bf850dc69f2614c', 't3.1.review.e21d1fcb8898f74967d5583f': 'b4cc57b70d8a05905c2a25bda7cf37b85f5c4f288e12f6685b8be54ffab2403a', 't3.1.review.bcfdc0533e3c4ab8c3c5cee9': '37608eb3bba247565c1ab91c07cf782611dc1a6eb57f0eac51ab11e20e1ff845', 't3.1.review.6f2b69768dc8a71470eea1bb': 'afeae73e6674120e79ad48a29c6f606c477e1a684d8a32bc9765d2511c8c34c1', 't3.1.review.e2044b7b61d14e7998a6cb34': 'e036da242a56b372bc3dd130ca24425f43405b94c34ac6e02f6e79bc52eb21f9', 't3.1.review.930f4542388afd957a599a22': 'b6dff7c6712ab2589fcea4f2f61675af7fe4c6ab12adfd2f52174e3848812cca', 't3.1.review.0835441b68113169f2dece5e': 'b4b2a6beb38869b5516f73ab7aa73dae2a403a2010373eab1eca0edebec2c7de', 't3.1.review.edd1f54a99315c4730726a6c': '5d31cd3cdf744ea200ae110c27f61821ee63dd132b91fc13afcd0e04751606d3', 't3.1.review.ff6a5b4a0468ff0323d2c4f3': '058c78eadca841b6da5cc234d8375fa61593547f3ab3224243291f7cd86d90b9', 't3.1.review.5b3b1825a2e02b7c5e87a918': 'a794a38b3df856f081f5b0db6a829adb5cc99fcc43c4b4f6afe50a4ddc31758c', 't3.1.review.6d6017eaf1a2e85093311f2b': '4e1767662ed183ccfe85c565bc704a11a9dc5aa7d33d14861e1e25dff213d58b'}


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
    configuration['tool'] = ('Yosys/Slang complete-event transition SEC' if backend == 'open_source'
                             else 'JasperGold exact generated event-property replay')
    if backend == 'commercial':
        configuration['commands'][0] += ' --commercial-executable jg'
    runtime.write_json(Path(output) / 'evaluation.json', configuration)
    return configuration
