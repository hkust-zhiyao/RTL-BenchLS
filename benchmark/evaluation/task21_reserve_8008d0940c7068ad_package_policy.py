"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t2.1.review.3992e7a37e6276623d644b86': '80d3b8f1af56040938c178b3b1201f6b1a95d4fdfbd674223b5ab5934a407866', 't2.1.review.9a65ba27f5a96ffa539afcda': '10f7e76c1dc95a08359a8fc987d001f363c6c9dccdf90c7c882c0c0468e2ca85', 't2.1.review.a56dee2c6f4d163ed2d289ff': '9d69b2a736e688d143f6387765649d36d4fbe28fbaa043341a577c970e268fe8', 't2.1.review.8388e8b2e75484af5327a945': '6fdf0482581a1fb203da3a018ac1852c821231294cdebcf829a057e47fdf8d71', 't2.1.review.7dbb0f3a268491de1d504fa0': '62707413a7bab30c72d92beac46f48680f8b55f2a40b5b4d39e12a4d7585fce4', 't2.1.review.8abcf756a25b5227bb22146d': 'c7a065babb08ed21a2722a90f639320bb85a7ddd0a564a9a52a2264930c6884c', 't2.1.review.ed0d5c57d3b96f5334898917': '2edb8a239c0a58fde4d1f36d6dadf0993b5cacbc0287858a8d64861bd7602b46', 't2.1.review.adf216c74aea4388c1313c42': '9de6f49ad6649c790f270631f731e19a68d5b1336a35c9e9a0425ca0c6bb15a9', 't2.1.review.a811b208332919464c6c2094': '65771e42728c9eaffc8e9d4cb26dd75282bd271921053925de099b32209e842a', 't2.1.review.34bd877466d536bb72670889': 'bd278274cda5633fdd0e3a04f69a28ae07a54aca389f156dc2bbc3892302eb8f', 't2.1.review.2a38b9e808f2c026097b3667': '3ca771a3c9a6f7be7308da23943a6f7e98d95ee9c606ca98a555d56a151c3a0f', 't2.1.review.200fb029b1117950afb66465': '920fe007528949b7c1be38a72d882e7ce09bc860a79fcd63d5f7abd9419b7148', 't2.1.review.2abbc648c1f9ba1e94d9764c': '8abc8291508a18308326df9bc0b05cf7b3032e062e55158a9e4d980750069ad1', 't2.1.review.cc59ef58a99c7f32078a0ebc': '3ea7c34fbee3f7aada729ed2fdad211547ec9339957b4f6d211dfde1b589f85e', 't2.1.review.039470d93c3697a20d909a3b': '9fff73ca9f2b14f2928918efb09d1e7334577699e0aeb7e16a1a4c7b907e65e6', 't2.1.review.a841739ab1676fff27bef557': 'fe4a28f1410a9049eb128a0b2f92ef76c0a8a266297af9fb89c3386b105b3427', 't2.1.review.b2c8239ddfd988a92542d66b': '4947327402d508bb3a8b17ef961e05c9cbf610842e8b4e5289ce10858cb0392b'}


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
