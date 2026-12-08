"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.1.review.f52205ad23bbfb08f562b197': '0d0cce4bd6ceb6220c3017e31894676696f5fff97e7ef4d4f8360ee3a8dd0ca0', 't3.1.review.444f6854305f227559a5e4cf': '036c8d6589e4bcddfdab73cb285ca7a1d4c27f328567dd0c38ea5c2a4c82654b', 't3.1.review.57be9f13415d43068e2802ac': '2e15a7aa41d30fdad99a61ffd35f5f171e61ffd78b165fa03f846a474b5abd60', 't3.1.review.3e0033427f1ecc51a1c1096f': 'ff8cd3133cf8a52953ce1d9b3ffd444e97e9ea1e0d0222c55ef4e502832c4df2', 't3.1.review.055f871acb9883605a1c3647': '34b10874a2df9b98aea3199a20c5c1be9b8974e8a44d6c033244fafb9c384bd9', 't3.1.review.cb5640edea9ba91a34a4f999': '4f55407c69c1b0da6a6627b2ae034c1023b462389a94f056b015abe33f72d9d9', 't3.1.review.02c745b1ca67d3a62d26ee98': '88e2d1a986bbdc40f657e7183a52160d35c2148b418af6e9e4076d436e34485a', 't3.1.review.8aa41efc131e137a3da5ebc1': '3dbcc62455d2d81e5349d568adf28890c6b221c82eea70cf2d1f99e408efdfcd', 't3.1.review.45b3c835cfe64375e69a8519': '0398d15c0693410d1403ad842dd0b10c72ee64135dc2f9c86f00894441e67f4d', 't3.1.review.b99004616a84e99f663e770d': 'c386f164c639e7727032e9b7f9c83b6cba85e1ad34706ac04dbd2ae843e07c6e', 't3.1.review.835ad345b02b558ab8ad7289': 'f30e40e44f6cbe4e2c76d78012ad19814702c067235a85b42d6b0856eccfc978', 't3.1.review.1d2113b7b9de6a971b033a08': 'a71105648edc48f86abbcd6d0c3c9aa8ebb725f88c765f0ca5869c69f0abe883', 't3.1.review.47f115d81e7d51866ce6caf9': '35d82fbb765250daedc9125dcd8f43ccb5f3156fd38926440b472c4b65350ebe', 't3.1.review.63545ecb18925c6bb31946b6': '14c623400ab565bbfa2acefe5475952bc06d9fbae72d23b84914983ccfb578f2', 't3.1.review.2ba551786e78373609360898': '4da8fc5f5ff00ae26a6077a61f115e6e91dfc56d953eb166f87bf47f8b2addf0', 't3.1.review.b82161126d45a711d47802d5': '6d52d2be308871b641c0b52cc50c061c2f9c62a6ce5ba8240346f9984a4edb25', 't3.1.review.ee4254e52b93e0a936266fbe': 'de90c9cedb35611a4bd9ff99358ac271815dedd4e216ce5b5b185d09c6aed64a', 't3.1.review.ae54c1e6130fa21ff0e8bab0': '1cfa975b668da65c4ca25ccf5eceab45d0326eddcf13a8a5c814d38aacd298e4', 't3.1.review.0eaa8c52d2690e94f88ad3a7': '7182f02a6e59078e28f8d6ffcc4977e546ce3493878b1ad0bbea469cc4104515', 't3.1.review.0f1f2f0a43927d9dee9085c3': 'af3c3f6e33ff1bab2f1b18cfa995721754fb921040e551609afa67ef5cd88c68', 't3.1.review.8e93b0b6a3fada4f1faa98fe': '8eebab7ca201add05c734dab721424c9e50f5ce4143b84335d10befcc4945387', 't3.1.review.e0c7bb33c66d8ea4df72cf90': '7c5b3e06b21576f12e1939ddc670d41677e58caa8f23a2cab81b87fc60720e47', 't3.1.review.9a1da6daa0900ec58ba732cd': '9dd6de4d911badd6791275c648bb0ffc7ec5c2bd7d9c273ab20f2d8b234b9b9a', 't3.1.review.d7a8c7687742f551439cd517': 'bfb4c7bdc0aeaf607e95e21a1bd5351da3ca642c3807f60126d4624f2820a4cc', 't3.1.review.789dd8b0401f8c3ea039a338': 'f875f198b635393228aa9e3624a268e7f374045ebefc00927788fcfd69e774bf', 't3.1.review.f5a5ef25334f0fc80e5b2c3d': '6fded3ff0a7384b6ec1842bb663ff4979c968ff3df9ab48f5c37022d59e0d87f', 't3.1.review.b8aa16563c61771b4edc2c75': '477f23280e6c1e39d2c8a7a149d7a7fce15dcf3132ec8edbb9af633a2b06143e', 't3.1.review.9004c14a655d8f21d5e56839': '5e8da67fcc267406dce31abce83dc7aa9c0089f3d26606256598396d8646528f', 't3.1.review.4c33753ad5aef8892fdd94c6': '8938af1d52e4bd8fcc85ea7995da31a9d4beb94d463bbdb67b964a2e706fac55', 't3.1.review.4b051b537ef6ba2e525ae3b7': '3248289684481167a44f1417dfe43ea72dda8a4463f688f18c7d4895ceef5c44', 't3.1.review.605c7756fcf822933ed9ff4d': '0828015ad97a0445487fc8946896ef804620e7705c97ec85cef2bbc895db84a7', 't3.1.review.ae0a8301ebf6da5e50dd9cf0': '13efca6f444f6ae3cb251abfa688e222eab73e68b19b439c4b32171afb5f0a4c', 't3.1.review.4cd37dfe64a44e6ede74cc71': 'd6c7fbb3047b983279b7d186d5963c5d52d5806ff4bad0a4b0e6ffc6cd44762e', 't3.1.review.e93d2b2de41ae945309addca': '85b911f1c05c584efd36c9421c6605f129ce641d8c8ecf61b40066e8d8c0e1e2'}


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
