"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.1de72e5c074aa7bdc50': '8bdc478d41d63a89a5dd37338f97c9058cae1e23751943ae35ee6cabcfe5d8b3', 't1.3.s1p.16887c6552b74488abf': '0447e34fc60d7b181b6a20412a21ec26709c17b4c55de16f2ea131566e482fb0', 't1.3.s1p.5eacb3a7ff33b013a45': 'a0ca15809a1b0269d2f3b6d1de78e493a5ca477657ce0d4a3d2070321dc5b475', 't1.3.s1p.50e1891c1704aa470c4': '9e35222d31db1f81942ed6b5b052d1be099de513dd8aa2444d22c0616f7bd1af', 't1.3.s1p.370875a9206145da623': '7252568508485d70196468ea0b45a7f0ca41eb4327f85cdb0fa587b40cf942b4', 't1.3.s1p.9c8bbfe73d2564d9492': '5fa9c08155982ab8180c2e55fbcfaadc576a70d24d02265ad651edee2e8d02be', 't1.3.s1p.833bde5ea989c436cbe': '4c40b1a291a2709627e00e4ec6be4d56b38e0c575677ae1fcf9f9ea2b6fef407', 't1.3.s1p.5d3d6c643dbf1b30bd5': '7ab412f62ffd3e6c798f36bd7de3f360d20ac96dea0a28d81d0b9706333ae842', 't1.3.s1p.c12820643c035aabd64': '3a235c2d085decf90d153b558c0ce110c664fae72393d844a8f8b7599afd93e6', 't1.3.s1p.e56e5fa248570e16da5': '4694debd37588fb64108a24daec80405c5593ea382d9c4b7859acf172b0c59de', 't1.3.s1p.108b4abb875cf6b90ba': 'acff3d202aba8ae508feddbe9d905bb3b705adb0c2673eb1f6dddd5f57a17968', 't1.3.s1p.574dc57b0c4c9b39e40': '547c2880b19c0bb6e84205347639c369cb575d503fa89f4cdcb4d68579da576f', 't1.3.s1p.24da9578bbe32319a0b': '31a3c4805e449c7cd7ec1b00b94cc5f56b72e08c189ecf234627b3ddf6616363', 't1.3.s1p.416fb6ba5febeccf6f4': '3401cfdd8c50681db25da160b74a53c2d6edf45fe17d4af90699635b90c22d72', 't1.3.s1p.f3782c1225ea91614e5': '2799a5a2fe814037eef0e90cd4fb0f56c76126791abb69eece07732df894ee72', 't1.3.s1p.1e6b313d17f16546d43': '6090c885d83a86fb17ff87bdb496d29497719a8ffacce7d1f9ce33ff1a026b3d', 't1.3.s1p.f39bc5648835a7f10d3': 'dcd371b55abed238a0fd295db14efc17cb52e8bf3631956c916b6cf988df5d6b', 't1.3.s1p.236c3faea7429427063': '163069f9d8941d4aaf6365d27abc2b5ecc66a3a7b2628da13af0310aa5fd1150', 't1.3.s1p.3e0831800e6bb579253': 'a4baafdd85cae6f8621f5c8f15acce9bd35e84b6390d6cef3c08937ab13af7b5', 't1.3.s1p.86dfb3c6de01cd2f53f': '12d437eb1f1c6e8700f3bd7977fa1841f2a8744bd828a080d3dfdb4a501a666a', 't1.3.s1p.88b8a9be2e40e50dc14': 'ad0f4190f7cadf2c076c01fc52607bdbe7da216b1813582582aeb37def2d3a3d', 't1.3.s1p.d9589a591410131b71a': 'e980779fc8394b799d23c2c809564af844d9bfb9ba8b32c170af912a1344e419', 't1.3.s1p.e57be0457ba4b63f53e': '4057c4e242e8b37cdebb819e337f0cab2ac5fe3c49585e5be8c4a16a178933ca', 't1.3.s1p.477d70c630049c30d52': 'b93b3c508af8f2d539b829f933b3a80235b2b63059496e32c40276c4308425cb', 't1.3.s1p.92b4a3e8e27e9161760': 'e99c6f68534e51b88cef851320efbed16fd6a96825bf35ac2a6ae2e6b90fd0a0', 't1.3.s1p.5d589feb564632557bb': 'a24e8655ea40bb3c2939ecb8e02c294064505cf15772514965814eaec72b6eba', 't1.3.s1p.ccefe2fe2f9c6cbd00e': '472a7e6891c866df6fe38e774711e8e0e93e337169c8b08ed2b298372518af2c', 't1.3.s1p.72b9963909bd04ce46a': 'b6f3a52bd71fc13d9160f586143229c678ad71824d72211269ab43b8ad206312', 't1.3.s1p.875505fd62be706d867': '5ae3bfc8684e6a8fa8dc3e3bdc021c0d7e4eff00d2dffe1a056642efc6ff267a', 't1.3.s1p.486768065492263a091': 'c42a91006657eacf2335d60a8c0e1d428cc5923b19003d36d25bb568a656e413', 't1.3.s1p.fd650881c1e4b17d72d': 'bd543f1503b8556eedfdc17a4fca0b8d608ed74449e6343520d808b18dfff77a', 't1.3.s1p.80c3ef198adb7470fe9': '24af743208e0a71cf9314df70f9c1a04d83052b017e6e9e0df856af8564ab155', 't1.3.s1p.df9e1fe3813c5f725f5': '2049eee216058ee1704f9e950d2aec3a4398e315f15ee9a56ee644d35efc4a6c', 't1.3.s1p.1a166f930f47cb8e5c0': '6768f5253b23000467690f511e3aafcbd7bf6b584c7536bebedd5e2d89d99480', 't1.3.s1p.6a26fa536255782051a': 'e655f0eecb508752cba5d8eb1603f16e2125eaa2d4c75b5f6acd91936230e9aa', 't1.3.s1p.745b3f64ba1d979a722': '80094acbb91a89fdc34329e4453315cd0e795bd28a013578a9b8cd56aeedb460', 't1.3.s1p.6cfc53f635fcaaae9d3': 'eee9211510082216ed0675da4e45bcb63bd0b78f2470644a5d5218321b370d26', 't1.3.s1p.7719bbb48c665f4a1cd': 'cb69488a4f2751f91d2c5e8f121c60d969b14e3622f6b35a164e424a08a893db', 't1.3.s1p.709319ef6e45152b127': '9dbc299c182e1e69e63807dc9fe2d54c146f37c5786e7a5d82a72fc8b2a9ee4b', 't1.3.s1p.5c81ca9e9b6d865d0ab': 'e08265caf6bc81c9b1b70dc5e5f5e619f34f493512286fc0ed155b5214ed1278', 't1.3.s1p.661bb4b4b1650659183': '33c78a91bc2c93d1c5eca0d0639c57464f26477ef5d53467c16f11bf06819d80', 't1.3.s1p.d171eca0ad1a44d2a23': 'a3166c3a6307b9362abdd660c0b84db6492965483bc778d7259368726c077195', 't1.3.s1p.96ffa902471b2be4b95': '730eca2b9985dc4d4f6cda7294534857785ae129482b147a64c21442e3e932b4', 't1.3.s1p.a7678e83749af85a667': 'a863b277bc42c2f221387265ec08b57250eca242c9f4f22d24c98b7cfd620530', 't1.3.s1p.ee8d71b51e2d05246ca': 'dd9ddfc59433d0bda957b461a00d57a3c55c3250d00a577764fa8fe257e460dc', 't1.3.s1p.cabc0b8963a1fe98392': '771ac0cfd4d594ffbf7eef5360568cdaf5f6cb2fa0fe51a34b844fa0092db98f', 't1.3.s1p.646caf3f5b756208d59': '49329cf4b54e6f7df9848ca05e6b6893cc4d2446e5707bd49e9e508ac2ea8f6d', 't1.3.s1p.ae3f8c684468a2a0781': '7d218a8092afec61cc6ccef23aaf3f48901d03ef78def3ace4b033ca9d066c34', 't1.3.s1p.ab63eaf2c8ebeffb555': 'ab1b22eab7245441f3e0fb0313560bed1d061f59ea7ddb7cec42e0cb06ef60a1', 't1.3.s1p.9b3c803d61556317a36': 'a13948be38ca049c16a53d6bca26b22db68e824d6f6649b0896990f4316deabd', 't1.3.s1p.58693649767275127b8': '3905d2be1df5ebda3efab928b59b98e8930d27e862fa2adbc8bb6dbe811e9f81', 't1.3.s1p.80986327a78db47a63a': 'd498dc1e16a5df693c7e4b5630b738bcb2bd95c1536eeb38cd303a8692d84f2c', 't1.3.s1p.ae3c5acbd9d628c5be1': '015e9da4edc4ef56d87b3d264f37f001ecbb5ec08e86e56e8a528e3c7c513abe', 't1.3.s1p.51d1188e69c79677b55': 'c8c1819b5e9e5293a4bc3ac386c1a77279e096d05851e37b057c618f64f5f102', 't1.3.s1p.0627d1c9283e9f13500': 'f6eea4d47f0f2b3c6c7fc165f90724160440e167cc210d7c4c81d4012d7760fd', 't1.3.s1p.e9dae32cbaa9ad32cb8': 'ee5e12967d92b758f7ffb4def862d4fa060d71fe3f98f9024d2efa1dd1f3739a', 't1.3.s1p.7612ae6f0b2e8a9af5f': 'c14ca26214d5ea494855ffb620e95ff19f595ff3e9c6a97252fba8bf2dd80bd4', 't1.3.s1p.8f1821e1015c6dba367': '4e4fc0a1da288ebe5b12178ab4f08976a401dffaf1cca61478b4cad060846b68', 't1.3.s1p.21b9ad7d21e99ca9e30': 'c5209f17ae3f63a8f4049f5d4f13113023bfb94f5551fc2f28ec4e0d789bef88'}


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
