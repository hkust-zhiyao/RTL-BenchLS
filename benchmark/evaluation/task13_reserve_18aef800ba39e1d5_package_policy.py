"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.677713cf46bc89021a9': '741cad0f908cb5d295745b624d728271fd8659e1cf907b12f53576cca464aa3e', 't1.3.s1p.ae3209302ff3e4bd8e4': '6bb306bbf2cf7f65c0c600b9a94e1a2431cce37f4099c56369db6f52374903af', 't1.3.s1p.11426ca6e8629e12f1a': '4fbf64cba02c2477202b62bb40aad02aecfba0555857db606265acf50cbf71f7', 't1.3.s1p.894f9309a2a11bbea85': '7ebf42265a2e0e7d9b9940a04aa20ec5b8726904e453ebf05fdefd2472068edb', 't1.3.s1p.8c40b7c47d00540174e': '7ac4dc045095201cd826a5ab966c66784064f7ebdacc96ef981282f45b45b366', 't1.3.s1p.c4d2ec2c78db1d9b9be': '26ff0330e0c2eb4424183c7d69b2e016bf150fddeb10083069ee37e533105594', 't1.3.s1p.8bd73c93068df76a36e': '800f911ff93c6a95eedf17d38e1861c06d7473f4ab5f2dd807772cee56caebb6', 't1.3.s1p.a3858e72f59ffa0999e': '70bdc203b73525b7ab531afd4946a0b3c541b4dbe8a64c023e94e6110d420a72', 't1.3.s1p.d624467456f392f2b21': 'a4395a8504db0a0e8d4c4058447e831aab5a330c3ddebdc805c686c62fd06a2b', 't1.3.s1p.3dc7ec6958a27e649c4': 'bb7550c466ddf538ae570220ccbd05ae186063e2f8bb741986f69500584f16e2', 't1.3.s1p.9277470b9e702eaf5a4': '77fece41399b5a8069f8911c77d42ecbafc1c15492180ca5610655cfdb54d2c4', 't1.3.s1p.cd7028963a2b4891c3b': 'c0c3c9c53777ee1100c28b97988ba75edc8513324a80d0fe1e9ad2b9b458c779', 't1.3.s1p.c0d2453ca2333c9ea96': '4fb9837169e3240922a939f1cd91077da4ee54f68b425ec8bcbaabd40a730926', 't1.3.s1p.992f441c0caa7cd21e6': 'adfc38a7e9acb034a48b64df51267c2e0fef64036f75f2cdd57dd4c3b50035ab', 't1.3.s1p.09472ad203b44bde4fb': '86cbaab0fab1d3e17f91a1a172d6e1344406cdc8cdea3dfc70acb5b367da7fa2', 't1.3.s1p.6213ea8451408630af7': '96876945fb9a49bc97fa8cd0d6d1582ca786c276a21dbe05c8ad59e964113478', 't1.3.s1p.2241be04e0e30b307ea': 'f583f59406ce61dc969c4e1678f84220a09df523e79bce0446246c5743398a3c', 't1.3.s1p.0c25412aee9f23e9afe': '4e634c69909acdd3dc0aa4e08e8134f10ea8e1fd503467189800fdc74333b052', 't1.3.s1p.91ad96075650e358736': '21e1fdcf7401112885b5777ebe367a63354401faf4011f6d04b0a0e00af04f33', 't1.3.s1p.61a51be3bdca99f191c': '35c32012fd6dfd6e17b7600cbdfc26a1505f6337211b72b75ab455fa3ca37e88', 't1.3.s1p.6b14fd30bee17809394': '62cd87210eea23df6118011e6b4093cc61d72bfdef49787f98ee50bd4212fe56', 't1.3.s1p.abb871a542bc31bd49e': 'fab1555a7fa18832a51d995d28ee356439cd701b5083ad19baf7358e3db17338', 't1.3.s1p.e8bb4700bfa2aa4b1ad': '13beec112c6b218da664396e469cad7b80b1aafc08663e7e0717e71bc22b810c', 't1.3.s1p.3289826357784ac8e79': '22290c406c4b4c42be2ecff356ba9d8e73a0799f2053d9c58ab14da9a2d05d69', 't1.3.s1p.07afb96cc848b3b49ef': 'dc0a8c160782675e906ce1fed9b5e411854eeda42cf3a2668754d8a054607efc', 't1.3.s1p.2cf9876307822958f29': 'bc194d5ec1c0246fac766a835a61611f33207c9ab2bf7a728ebe21f4d82fe5dd', 't1.3.s1p.fb5287d61aa120f0b52': 'd3ea846925fa1e9c0f1854b4fd5ef44ef400656c9377bbcd27cfaf540bf45f19', 't1.3.s1p.dcc17ec82518068f114': 'cff8cf6bb7f6465ee83c4852add55d0c0760f8d9394ec63f407b4c041fc909ff', 't1.3.s1p.1c76ca7df19e180c582': '80c73b99b033aae335cef8b1202813fbcde32bd8a26e5fe1b78c5f918aa7e665', 't1.3.s1p.0ba522a42c695b61100': '7418399fd000dc120ce3b0df77700fce1fa6b1d3d214c32ee0ee5ee7be784b14', 't1.3.s1p.2176387505dc51741ce': '7c047d5e22eef2b040d47587cd4cb538cd3f4cfbfeb19a42b1a629cd6173ae5e', 't1.3.s1p.890ee0c37fd5169c3ed': 'd0f1134517c7a3af4ee8d4b00b0a40767b89e38eba9d1587d28831cc3d25cfca', 't1.3.s1p.7dd4af84e147a526838': '2256b2d71e8e8f3c8f8a91b070bd27364f016873e950eb03ed7b46e1a0093c4a', 't1.3.s1p.f6dfd4194fcb316b4f3': 'c03d3ef955e52679b8e8c9b6d2200b8dbfb0b3d1da989dca79ac592653268763', 't1.3.s1p.c80748b7680064df605': '2c94619fb434e5b842b5a25ea9d4d414f965bf61ffbbfae04e1f543b298efc7c', 't1.3.s1p.2874a0b62f56323cbac': '1a7e6f4e3607563232241fd474270442dd1fdee3887a90344a2db535c8c426cd', 't1.3.s1p.771c2b2e8250d515060': '7e30c0bf6afbac1a2d292279122d042315f51911ef7183afcb6e8a31425fc4f7', 't1.3.s1p.4853fc7c7612abe93a1': 'f52a8d208a5c22ff21803825260e506a65b4f3a54b047d6b19d4ca5be2c99b18', 't1.3.s1p.90bd6197e459395cd8f': 'b4e380ab53058560f44a9f7ce7dcd2bf0d74f30ac9f49e51d3b6375bc4f8c17a', 't1.3.s1p.61d98a37490edc61ffb': 'd89ffe09b916b8868d79fbf6727897e8fa1bc3d10f4dc4281d464a288458f18b', 't1.3.s1p.f258700a0a1dcca8c06': '51289ac4258e03f626cfe2312f80a126034bc236f72bcc045abe732c219560b8', 't1.3.s1p.79454539ff528a737e0': '76299e3ac2f55a3566968e425103a9f45244e827c4acce6d03d1df809dae7ead', 't1.3.s1p.a54a284fe61ac6833fa': '79a89645386f190fb48a2d941760b4fc8894d9f7c226c0e8116916c079b0bf17', 't1.3.s1p.e0e6bf282553cb036c6': 'c1778feaf52e3884be996870ce608cccea79c1deb3d1ee9908a084e860ba0a39', 't1.3.s1p.7854beb7691c3462fae': 'b4beefe7a0c6700cb217b3ec28e91477d4a37dd0e114c0e74708d5278f4826cb', 't1.3.s1p.203de59ac65c80e793a': 'f7b16077c798f14245b1f1576429f1256b288203821a4cd17e39069b1f88834c', 't1.3.s1p.b47227f165a92a28553': '7e2a0d9e79948526458ddd2fc96f7728e52156e242023e20e9dcb947da724b27', 't1.3.s1p.b8316af75ebfca0bc0c': 'd529ec09fc94774eb80c653c5828ada6b8d6747ee6cc9c5ed4832dc2e420acc5', 't1.3.s1p.7593083a67151cbedd8': '4dcfea287ab09efd7762e42ee11bc059160604e4caa2f23b84ae5f74b37771b0', 't1.3.s1p.f03e9a7ebabbe7de80b': '9c57c78972dbd75b9c199bb2714449d108a86776dc06c84a0afacac2b2688183', 't1.3.s1p.1e714b8839071d63d63': 'ba7ed70b1c3dfcaa5cb86b07679c8db8ec3806202415ada61fb05fd5035a002b', 't1.3.s1p.0e0251afede43194889': 'e5396d089b48ab741521ef28415bd465e3e3528edf6dbcc5210c733008165c39', 't1.3.s1p.f3dba15c06e5021eb1d': '5d3caae11365418411babd93d90ecacc4a77c7222a9eb5b03fc10703175f0d68', 't1.3.s1p.258b79c189a31989f3b': '1b52a531fce040aa136185b62a52f028732e42dd439c7467041cbc654b3555b6', 't1.3.s1p.05969e8839febd7519f': 'c80e23c21d38d2fca97a7a5bea7a3486f70f3012014b70973e877248835ed7b0', 't1.3.s1p.14f15b4673514fbc379': '4f7362742d69587d6f958cf24e51993eb7b1b52089b8688e05e1b4aedef2a643'}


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
