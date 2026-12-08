"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.469305de9ea3d6d4c5b': 'a1aa7c0d8faa936ed62868b72b8e776e0b58ff702bbfc1f6af32c491c0463aa5', 't1.3.s1p.c46ccdc37bfc09c88ff': '4470f1c109ed29d1b57d2204b55f0a3ed3db0f469da0b3037ecc19d5bbd9d2a5', 't1.3.s1p.6f82f019abe4764b78d': 'ca8bd4ef76670c2b9a50e2a94ecc252bf1f73e8a36febc8d65e79f974e2ab29f', 't1.3.s1p.d2646632b186bfeb19b': 'c35d0b921ec1eb11207068d5047d48515e5fe2bedb817adc71654461dd7b4414', 't1.3.s1p.50fa608bd8d184312eb': '56613df588a65f8b6c86f6e36a5cae14732540b3b2b40b47c52a7840a21cdbf2', 't1.3.s1p.df25d5aee3a4c6304e8': '0d4bab53ff540841c5bcffe6e4e2cb8f099d03142571f9981463fdc27278228b', 't1.3.s1p.6e03b17860ca9e86075': 'f577372c83d80f46a2633aa4eed8e2efe73dc705ba72ae47cacbf6c2fdc56046', 't1.3.s1p.b83da4af0fee6f232aa': '0c98f6eaf0a4aeb98b9831548ffc76dfde0dfc7f86106f319e52f3ba7126a3fd', 't1.3.s1p.46dca14bcc9b73a0a7c': '2b5b14302b410ccc3f2900e797571ae4140b89288827908350cc52af837b1318', 't1.3.s1p.02033afdada06ed065f': '4154bf67a4978f224d3fb61f489edd6d81e42aaadac16b523fefc834bcede4c6', 't1.3.s1p.c77dba18864c78f9064': '2116646cc0c8bf6a1cb7e55dbdc1eed21aad242a761ac44ba8883db779acfcdd', 't1.3.s1p.aa5cc1ff50cf2124c0e': 'e728913ce6e377583fb51ac5e526fefa570f3cbd235284cff588f80178449906', 't1.3.s1p.7dc0d1f2cbdefc9e55a': 'a745913c15bca7f9794352fbe420d525c60f102fc1d36ac4d01c3369e3e4427a', 't1.3.s1p.f69623ea439e672e764': '4245e092e471d329f8bfa4377dd37259df64b551feabfedd530795ff005eed2c', 't1.3.s1p.ea9e68057e833dfbfc6': 'dd206dd3f934f26517a345a4c86bb8f5f920ee9c0e2b1dba83d93e02d96a7ada', 't1.3.s1p.7d05d947cb7e32c196c': 'becbd88039e11fc6076aafb5760647715849ada9097e9613ce5f0ba2ff51a5dd', 't1.3.s1p.f3305d09877d18ff1a2': '241dfc11ef1cd39b6fe94111d8943de20f0d1254942a02728fe836cd84d12669', 't1.3.s1p.5b6a43e3c6e54b14d1b': '8c7c3745ec21413c1e989f8fe861d6c219d40cf34be8cb9094accdfa49c3872a', 't1.3.s1p.61e31bf5ccc0e7ce57d': '4050d575735bc6093a2c24fd07d89fb9e4a8b60ee77c177624bf2a1c02db22f3', 't1.3.s1p.4305a6f0f86025f4f28': '3c5557e2a233b9bf3b6d3d4072b9527326e2517b8c94ce1f68236a6fe4f566db', 't1.3.s1p.904817939017b6b6ce1': '8f36c94860174e01e0af84f1ba925adad84d93561fa9b8d713513f5497cf9e97', 't1.3.s1p.21facdadce5779aa1e2': '8713150d4ef2a7d31b38b9b23e79c5b45c58b231c1e66f3e42b55930c7073838', 't1.3.s1p.f57d96c7c03d50a0f28': 'ba75fc8671c08d2e08eb2fd44a1b2db1212f3890f4ac3ce8dc2cbbd79ba57d2e', 't1.3.s1p.8f3e94e492775cb43cb': 'b0a101beacced7fdb42916d3774df56cc1c1ffd9d7916feecdd72685dd0709ff', 't1.3.s1p.8ccd453e41e6ee27065': 'b30aea71965db86f39a71dd904735ffb16fcb515ec86e46cb2b7f2507a056dfc', 't1.3.s1p.0051e8568c1ec89abe6': '4a1b52e94ee0b1c4968508ae0230cf5de8b5863f885c06ad8f31b9623beec993', 't1.3.s1p.50edbe658eae2f75642': '7e610b544465eb6c6a077582dbf33d0a6b0283fc2c33de91304007a094b493d3', 't1.3.s1p.e0a40a6912587b97990': 'a32062434aa0f281709477f391404365c424d37bd8aaf83704bf91521f1179ab', 't1.3.s1p.758892806e7bebfc88d': '0b711c0a3896346513bbfc7320eeef5e8803f013b78c75c7f6a1cef4a6138c8f', 't1.3.s1p.f32b55394f236dc43b2': '95d071ab20f629a719c2c701fbf67957ac57f0fae02dea3cc0a20927f7f325ad', 't1.3.s1p.31ec37bdda87371825c': 'a49f0add2d17206efb6779e3edfb82de447688963b200af81edd3badcfbe319b', 't1.3.s1p.8b82fc6fae2a736704d': '7a4aa36b3c9055310802a97c1d96e2adb2fb86b9fb8ecf7bfe198ed0b65ef10f', 't1.3.s1p.ccdd4b90991f964b528': '6c35ca295725704ca47360a0e236e707f9013c252d560a24c104455f7b1dde87', 't1.3.s1p.a12af49ca4607a4dce6': 'c25b47bcb52102d7f30e7a0cdd1206e47c47124d4e65553f283990d4d0797df0', 't1.3.s1p.e35ba9fe7ce38fce3d9': '2ae87fc61f3dba855ab34563320c075ad72ac98f905281ca338981de7263f58c', 't1.3.s1p.f776aeeede19f741bd7': '73e5347f30ee96907b03fd66be52e317b555288f875f0399b33ea898a7983915', 't1.3.s1p.52dd3b31dcdc6455a90': '49dda621ca6a2806d497813e10cf6b1ce3687860bfdd480db1f925d425feb628', 't1.3.s1p.63c1e24d4ba60b1a1cd': 'b6362fd1715691a1c7c920ba37b5e2a07fba538bfec435229781a378c2234d0f', 't1.3.s1p.0e179ee4aa36e51334a': '790c75521aac0ecd7027c5f5b4966e68f63788c0850518b70f6a77b11a56c042', 't1.3.s1p.09a865526b73ffa12aa': 'ab4bfbac9c25719c88f79c86b764fac54f82b8b0be93e08cb472b5b251b30bce', 't1.3.s1p.9e4a6a6c465f728830d': 'da050886d699c6d11a898b76914c4b7870cedd640ffeb8f2faf61bf44b26534f', 't1.3.s1p.a33d981e084470f17fa': '538264ba553a147f6e2148946917a664472dd2f398ee0cba1c7c52faf8174bbb', 't1.3.s1p.6e483ae62e37fee1bd6': '83ab6c6696df5455ab426841d94da37ae20fceb5202eb1abbb9c1efcb9d6d4db', 't1.3.s1p.fa51ce5f6da3c0fdee5': 'dee46630ca01973d0b3d3356005742d99adb4774059abc13a6329c455833f2ff', 't1.3.s1p.134fe4eb065c3572431': '3b081d7f7314ac81bfa22199365496b85ceedf201138c0f12fd68a8a604bcb46', 't1.3.s1p.94575c17cc6c415f783': 'fbd9f5482040789b347c99298b4257d30559c4f9c6e0945dc00deab21d6d91c5', 't1.3.s1p.98b5baf785252eeced3': '35ea7a5162abd0fda267ca8333f7de8e6eb66d6eb02c4fb2953f106603ee6026', 't1.3.s1p.a2e020c96266c0b723b': '9af88c48180bcc42a695ff3e9009b6a7245d729448768f891eaa42fe4f30ce64', 't1.3.s1p.c7106a93089cee1f8dd': '0c8946b904ce632c9dd86af14d35d3ab295a97e2d00f4f2ab807917be3cd89c2', 't1.3.s1p.775d79f1d8acaa41642': '69383f1510a7614d93d32bdf7665b3527d91a5c6f7952cfab99a82c36bbc3a47', 't1.3.s1p.432d52eae88d1f19930': 'a4bb4bc3e812efb5c44c5ef0f7e5550b5a7db3abf96315c4aeff425bc4ca1e57', 't1.3.s1p.4b43674a1e169fa6094': '1b879f3ad1fac6e193d918c62bdbbeb792776a41d9659b7d63ac10615ced731a', 't1.3.s1p.543f041e8b67c3916fe': 'f9d8fa23a1b4e5647b35120bf05c6e42465b8e27543098f2b3dc2229447384ea', 't1.3.s1p.0bd93fc22d36ffefac0': '885f3988b2159b355e730068757d56f8d4674e7e2c520dd47096796914106605', 't1.3.s1p.b91235f9fec3f12c472': '635acd7ba57c9809eedea849c9f4617f69032763327e518a20c494a7e6f34730', 't1.3.s1p.8752e5fb025c3210e39': '6b4e8a23fc212101a064d04d9e48502962cead8c06617916eea8a484e07d10bc', 't1.3.s1p.6ed54fe1ab37d09b33c': '37a16957564888416bc1c6a3260e8287517b053d31d97cc2b39eca1bd39a65b4', 't1.3.s1p.97d8505ead5b7555a26': 'a53ed87e5a465573b67ff370f1e06215b400b42a34de8b4d986182a29c712caa', 't1.3.s1p.697da46d544fa60f3a6': 'f20022f760a56f11245113bf50b171465d549818065e3161fb2bfe8cd9e8354a', 't1.3.s1p.6b19a731d2a5435c283': 'b08a1619b20b052f6ce6b0896429a83aa7c2009018aa95d7d8f3939563fd7ff1', 't1.3.s1p.e7f8d42602724164d35': 'd73aa0979e1ffb97abeb9eebf5c1efae73a50534b218077320bd4971ae1f7d62'}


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
