"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.6.semantic_v1.464c6cad72788f914cd31a84': 'a1dad56fe87a33fb52a97122c327b761e1364095bfc97ae9a0a0466f8afd533f', 't3.6.semantic_v1.3e2393dc69879d1d12c5cddb': 'eda51d73b2b77f2d3ff9f8adb302ae6bbe3beb3c92b0b40f2947923f89daf772', 't3.6.semantic_v1.45f59c0053abb89651d5b845': 'c402cf65ca11ce1a2450bbf35fe722a93496c5feab192ac1e4bd319c724036fe', 't3.6.semantic_v1.483c3f731a9858207fdcf9e0': '9150cffaed5019a4377ee7631f6bd5a576391fddfb427a7356447e550d5cac2d', 't3.6.semantic_v1.485bb01e48844dfdeca946cb': 'ddd27e7041f9e48066b317291e50977088a974301f499343156ab3bce01069a0', 't3.6.semantic_v1.48dddca20c69fdba402b087f': '81f2660644dfe7329475bd17f04a47bcc5eef4f8af9c109a6c761ee9ef0bd739', 't3.6.semantic_v1.491847ee566d78a547e4f43c': 'cd3bfe1590a59ad28ccc48d884192a22e9c4a4204d2d17a818f56a2ba1f73c5b', 't3.6.semantic_v1.4a3394f09965a62e4ecadd7a': '3c4770d09bc9d5eb65e4710e7d7084d005f5c562d73ef6b4b69c2929a02cc64f', 't3.6.semantic_v1.53a27d1b1ec6dfcfb4cac5b4': 'd6d2573948e429452c2a980ba93925927bf096edb4ef0f44f2429ab79e6325aa', 't3.6.semantic_v1.569f9f6c077856166989bd82': '23abf353dc2f4199b637f7446b2ad32e92619bf4579796087220aa160831c71d', 't3.6.semantic_v1.5b92610d473a73679388e83d': '1c8dc8783e95523cb487d9c7d49c7b36992b0fb75d160240798bd726729538bb', 't3.6.semantic_v1.5ba2af83a99268b6273ca2ea': '3191d51865474ee424f4c35d1028f07919d0b3f912a26d120831f5abf6f8d221', 't3.6.semantic_v1.698ec98db6767286189cf36a': '5de4d5457a286cd5fd7bbeca70ade63a28738bb4f79f685a51164264db1c0546', 't3.6.semantic_v1.6af584ac4a7f300cecd42516': '49f95d9672eee57d55ce2ce3e736969e4198577c9bf3fb8c787723284753277f', 't3.6.semantic_v1.6c7713c1c86205edede3724b': 'fd5c3dbccd826777a05c13f16ab0ab74db3b3507b6986d2820cf0b789967f1ff', 't3.6.semantic_v1.74b44d0eead6d8368e61451e': 'fc0208c2488ea18b323aeaf963b4d67f5ce0b28910d907e5d6e5ecaf1f23b0be', 't3.6.semantic_v1.761d4eb7f9cad56664caf9e4': 'ff31d73daaf3d95d8c300b1fd2d28382969abb34209bf4973e992205036fd608', 't3.6.semantic_v1.770460eb437b46fa72ab341d': '1067112f83c17d3bd1dfb26ead1f319608543e211f4fef91582cdf24d7ea428a', 't3.6.semantic_v1.772d81272e8fccde27674922': '503a9fe03a44d93e1624122f76e23a9e08cf26b0f29bf73aef5d86411bee8582', 't3.6.semantic_v1.7832d1c22b7323dde6e04d1d': 'ba8cac68186d24abe45abefec217bc32d4f81ae211c2b52df2605191d461a9c1', 't3.6.semantic_v1.79d62562f5860a1245c9a201': '5e427f8dbe7ebb6711eedf3a5d8c8da220da0837275358da37e3f4e45e7692fb', 't3.6.semantic_v1.7b1110e830ee30bbc7457bac': '617bd9c1383cc262dce367c045bb55d95a7a2e52f8217254d66dc21488dc5e6a', 't3.6.semantic_v1.7da8d3a8879bbb1b6d031165': '81fb57171ed43f982fea9e42b030ad33dca648f89f435a85d2a34217d53ecad3', 't3.6.semantic_v1.7f6f04a6bf3eae728b05972a': '6583bc83132d3d9c1c66902a9add923fa2e0c86e4d0709a97f09863c9b12f725', 't3.6.semantic_v1.80c27303bfd26e041d02c90d': 'e26896ec65522d76ac5864a067f15b7fa057694259b13c65852df1c0520e47a3', 't3.6.semantic_v1.8129b04bb00c993e497999cc': '1405d9333114df12509697b2acd3966f06a16763fbd320dfc9a4910d1f0cbb30', 't3.6.semantic_v1.839fcffe4b8bcd8d2d2cfcde': 'f9628ee3d34650617cedbf01e805d281a9c496afc51b64d4b6c52f4175ecc1bc', 't3.6.semantic_v1.84f8001f04b758847877f4af': '3b14fa7957188e9f3e1ed168f746e49f05080e7bef022d52555272675d933c47', 't3.6.semantic_v1.85d936d75c566ae9d5802e45': '0d279958075e33d916a9759b8ef9a9b3fec714f7a634a253e661b6856c8450d9'}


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
