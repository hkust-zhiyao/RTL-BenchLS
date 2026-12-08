"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.1547b0896fc59f453f2': '846545071144a2f16c17a96e8bbdced53cf53fe4289fc8d542e0b92b1bebf93b', 't1.3.s1p.4d6b540743ffa6bcf33': 'f3f12a6a9e1d293b0c685bfce605a386715e9752108f1440158145dbdc7298db', 't1.3.s1p.1b1e43725131e046cc4': '947ecc98ca9e09c75a997e15b5ef23bfe34ca8f45fdf8d296100d736f1311c48', 't1.3.s1p.2d14c759025dee07e2f': 'fd7b6d0d4603d8672f1750da7b6bfcb0f9513bef42e3e56d570a824f422813ed', 't1.3.s1p.e177f3af4bad88379ff': '0a9cebbd9e829740a417291c7187c164a93b19e6fabf3138029d26f23e6c3227', 't1.3.s1p.5f8cc4156097ef7a247': '2d6cc32da95ee80c7e0fcc762c12ad59cd89e9679d64a9aeaf298252d74e9c7e', 't1.3.s1p.e6e660e5b29163ff1e9': '6340cf3d4e98a132c40bb97ac05b5fea11cc60bb3d6528fc0671d98d0bf36b49', 't1.3.s1p.4f90160f61d3cae2182': 'bfa12294a217854fa775efa82f85bbb3a46ac46c8f6c2b2ea301911a3337046c', 't1.3.s1p.c5c0c261e0c104c100c': 'c54cc97946b22f7ff44bfa0912723da71667b224e5083fbc3a4103e3610dc4ab', 't1.3.s1p.c5266ea6ea0df53e68c': 'cbd874d4ba9c880b767b5f609665986c7c2d959e41fcc3c8820df3fe18ca68fd', 't1.3.s1p.65386322794f4a8a145': '244280bc1536c792c1fce7f81f82e3c2b95b882231f3d0136cee7d98a44aef7d', 't1.3.s1p.f1931e640f34a60b55e': 'ff95b6e5906ad20ec579337fa16857290e6bd316ceb8734b76ce09244a900619', 't1.3.s1p.c83e4bc11836b9da3b1': '4e581d25e777e3b601ef364efc6f305452b8a54785e4a419e3df25d04b57ca2c', 't1.3.s1p.40477e04f4aa26cf9b2': 'a43b2d2d673b2fe1d7d91ce6630c8573b2390ea4b6ebe217fba56c2da12a7eb3', 't1.3.s1p.257899d94e9f8d7a9f2': '32a2a3d9c9a9d4227f1d9ef809ca170758371b3d66b609354328c3ef756c02d2', 't1.3.s1p.2b9e38a09fa275d3463': 'c2f0ff6ff73ca196dff56a29e18cffe8ffb499587c757fd6143b362766a62ce8', 't1.3.s1p.0ad91ecdb18de77b8e9': '5780b6f82b764816829789d66dbef6e55d72a89b25d02dd4700d38690930af76', 't1.3.s1p.77fe5da7f4a197630ae': '69e0f17f85fc99f48bd00e6bd0909516330e217e6e404a68b5b1d27d755522c2', 't1.3.s1p.4c8a5dfdbe4f18a7e5f': '0e65d9ea867bfcf262b33346c2fae39f30ae316f1f1f9199368e3ae156291fe4', 't1.3.s1p.a93b97c1219ffc53e7a': '7f2b142082ab0bfaf22b89ebb18ee3924f7ae0ee8ea3b410c6bb78ac7ff3a570', 't1.3.s1p.e5f1d327daee18a3a68': '4ef5e516bf8499e8f604a9d935aaec17740d26463e7767be24642004db5901db', 't1.3.s1p.84c8851b29f96620d90': 'e93e789e1d671ae07f3d1ecdfd97ec9e1b73a4aa31805644eddd14762e579118', 't1.3.s1p.aac686ed0a3af02f6f5': 'e052a941913d9ef5b973a37318196c6a1ef18474587b1486db7ef4d2e2bebecd', 't1.3.s1p.ce0ba0cb4bec9011b01': 'f80a219a8885cd4ba81fa80b28c3e9517dacf50f777718625327f8adf0940ffb', 't1.3.s1p.0f3ac445e20af1d1b58': 'b36a64477676434841c9c226acde2516adf3026284fb93874d0a64a4f9ac2709', 't1.3.s1p.c3b7e361fa00cfee27a': '95c5e42c515e2096a836cab2ea63b87dbdce6035faea651e3fbf5054eb0c749d', 't1.3.s1p.ad0cc4b35c630dbc572': 'c9cf22097bc13447a4f7880b35e09d5dd644e6c9997ce96c799572c57619a3ae', 't1.3.s1p.6818535c519dc12c75e': 'd073821d918a2ba89a69f25d16be0976f72192907ea1b919159d2d0138aff677', 't1.3.s1p.279cfd084c4a0dee5fa': 'f82432cd9a6d76462d8eb83049141058cc0ea03e873c658db957387542db0e28', 't1.3.s1p.8f9182577340356520d': '4f6f481203b48f9f6f50b56389cbbea8ebbb4054274d2c7ca891380755a1249b', 't1.3.s1p.eec5d64553ab352e0ae': '23a8239980f88955aa0968a1aa03414393d3c3a0b3c07437a862d03546b6ce9f', 't1.3.s1p.43d2df326f6eeb4d48b': '32d2bf9c25cbb0e8d8a5477bd1d2247423fd5f1f0214d996bd0c4ad19a1e630c', 't1.3.s1p.8c24a68b5efca042cac': 'f9bdd9accac233e23054972d5ed3b744a5951158226eacc1d8b454582af6e56b', 't1.3.s1p.5c346962e24734a6eac': '39b2af90957beba410c81275655e46b7f2355d27fd34db3de0708d42df8888f9', 't1.3.s1p.6d701bc186713bf7f85': '3fc41cc2ebb8ef78bd7ebe7bdd3010f5b206947135178900f44c499155a65cfb', 't1.3.s1p.e7bb7b45d028a661bc4': '87fd70da90d1041a5f675d73177832cfab007676e3da951be333998adb091ce6', 't1.3.s1p.fc99c2bda0580305272': '03cbe46673b73bae1a6c035b21612f327c14228bc423edba1f99440d0171a26f', 't1.3.s1p.bba0809e5dbfbc14c32': 'b491123f026f6c9e7b29f6d14ca9942fad969fcbbe6b2420ec8546f7ca64115d', 't1.3.s1p.d2c01804a4ef9cf19dc': 'd7fd34f123998441aeac9f32a25f324acfe7ae2408d7f077c6aa054749670700', 't1.3.s1p.c85a53827a27b638a3a': 'd0b23d3ff8351c19c626e0676ab9fc269b9fde52c7d8bfebb6d04c9a63c7fe32'}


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
