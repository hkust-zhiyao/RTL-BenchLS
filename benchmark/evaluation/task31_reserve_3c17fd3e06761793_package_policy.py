"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t3.1.review.5c42325ecca3532d13175f5a': '24bba0dbf7cac6bc4fbfa698f485cd88854c3a827b229f666d1a6ad33377baaa', 't3.1.review.2f421b8ad7bbf07ecd98babd': 'b09e4a5f6ae208ee2ad64272a22e251c914f12b99ded1bda209f02910d130ac9', 't3.1.review.93a91aade54f53651c97a85d': '1d0c97f822173bb47ed3a6e10874194da58d18503fd9d2d0c6133664a4492625', 't3.1.review.3f7ea5cbd55db69e3fc50156': '9e93a7acdeb195ec73b9fa6750c003eb10567338d8abcec4d3468b3f6c482e65', 't3.1.review.9c81a280372dc6edd29fcb17': '4e2ef45edaf775d3fba51e1b514e9144dcbd560b81cc8d2cfb5c075d63b8faf4', 't3.1.review.cdbb29e17423b03701f51539': '91dd45f547a83c634480bef5b3674c3767a01ab3582655d33a44ab9b850d9c78', 't3.1.review.05f55e225a448b794307a7c2': 'f7b8e5cdd47ff6fad749719910549798b90af62615b283f65422d19f7cda6498', 't3.1.review.02466fd247c4d9a244e83cd6': '0c2586f521cd51af270ad61dd6c0db7689bac232550ddeb1ff39758d773921b8', 't3.1.review.a0a90dc77f6f33094c5c7558': '1a7c0173d0fe314d93b266943642a4e39e5d2e9754e0c99baad252571c1c3b52', 't3.1.review.ff8290130c7d7aa4b60f169f': '06e0bf6b25bfd03b5b40c1420af5abef91a0d145c8573b7ef4cb6cb941e221fe', 't3.1.review.531d3d8c86a2bc045bf8f187': '2c05f950aa40a13508c8312196490d647ca777f75e016091fe8822f84653be53', 't3.1.review.ba0f4fbc959a153515f7ef6f': '54cadb88c5c8ec28de9eed43c7803931796d7b18d263f177a716b6485f0aac8f', 't3.1.review.3bdce160290613d60fe9d03c': '8b1eaea233a066bf5ea6e7712d0b8e07d9fa82f171ebcca8cd49402f2a77b92e', 't3.1.review.890fd858e89d081911556be2': '96385c307d49fa0dec58f7d10f602b4b6fe54d5cf20e52339ae9dac6389b6842', 't3.1.review.debffaca8209ed997cd23d28': 'e0e48304e9319bbe006d5256b49863d197f8098cd9e00a150de86ac0d4a3c847', 't3.1.review.8b0f9ba9be47749e62c734e4': '86664ec20a001be155e17e31c222404e3f3c29f39888d3f592a2942e900704e9', 't3.1.review.ae93a077854492d3a1f5ef22': 'f42aa810c5d86dee5a5999baf1b76cc29bb5015db38206814698dd5880fc1743', 't3.1.review.14a120ca31b6e7ec7a4cdfa2': '24907ffe8929836f2c2f68d191aac299d675fa01561f1d69573b968e07bf71dc', 't3.1.review.e1380ed5c8dd2c9b0592aa5e': 'd6a495c4a48a0e0aecf0d6a6dc39514a7c9dd6579d3fd5d20b55c067e588b774', 't3.1.review.8ba11d2fb7d5e01d473addc9': 'c26639abbd943ddf819903d5df60fe3819fc76a0024cceaa31ea0e38e1d57241', 't3.1.review.d4e30c6345fa07bd3b78a2ab': '2ed7ca6bbaf6640f7381e11764d73699102dd960ec2c4223c77e3aecb4f29d83', 't3.1.review.b23cf2031046b315b7c7bfac': 'af5a779bb4229fd761ec60320779ed594cf60b9a731e0704f93fb5b5e89c3e8f', 't3.1.review.da8189e5f2190133ae303a5c': '2a601efc6bd845d26c80d1e33c52fa14b2e3b8dbfa53f2cbf48b2d424e590b82', 't3.1.review.0fdcf5c85c6c096ea990d16c': '8e6a58d6ae1486a9eab6dd70634f956ef35c24f64a1704c5bf2f4a1868e3597a', 't3.1.review.129a6dae34d18f5e012340bc': '23c49280a2bf3a69a016a4de1f56ea18c9401dac04989f5a95477bf949101b13', 't3.1.review.0e81783ce1658ce18ce63ba4': '04432d5e0be64be8e35df185edf806b67543419b647e8596b5426ef5fca77314', 't3.1.review.a5268fb482f2a406d019cd83': 'f2318bef34fa1cf52f0277a844559bfae2754c55ec63a1dd76c3f39f1f247dc3', 't3.1.review.bc108dc840ac8066161fdc7d': '511748f8f26ec788b6f8bb2055e47176884696368ebf17339825ed806635a0b2', 't3.1.review.c5ec7ff6330d5af6cbcbf407': 'd4055f17a65e3e21a357f0050788b5de9579b9b2835772f5789ed8a45cb6f7aa', 't3.1.review.eadb4d6943e89fa4f960db93': '67c33ddeb7ddb34380f12a20b66d8e66968606c77f2ca313cc16ab9d63454a6a', 't3.1.review.fd255b15ae2106eb528ece0a': 'd394336f441a5d4889a1b02f1c3f856fa7bb668a1fc35045a89d804344657581', 't3.1.review.a5c2137012d420d087ee7eea': '1bf3eaa172a659a895dfd358d7b43f9402b212e5955a78298d8d592278eaafe4', 't3.1.review.682fa1a3a2b0d9bd4ce53fba': 'e060a346adcb9f1962bf0ddc4f58f2b1f343d4e31c50bfa8d37082d506b5f090', 't3.1.review.2851fd0b3922d70f4ebba2d1': '2704668e7324dc76f75baf30276d2a37eb4bea650a34e9dd525a3ea0cc7dbc91', 't3.1.review.e822184188f61616697506aa': 'cb8fcfc8a3bbea81afcd1abb55340ef0ca8c24f9dcfeec0487e07e0f087818c1', 't3.1.review.a1f25efd90dd22d25355aa04': '9117d11752961a7cc88ef56b62f9b9a4be4b796c6fccf9afad99a05212e3c8ae', 't3.1.review.cf218c9b6bd8d112a9c0a30a': 'b6427582ec08baaa509ee72dffa4987a411011b0d867a8742da937bd3a4eca16', 't3.1.review.e8f0192e4f1619def964499d': '808188ee06589171113b2be3d02d60763a83b3fdc23cf7e60bb55d2613baa294', 't3.1.review.314405ea50ac394a8d4c665a': '3e4c6fbe94d58c5008c9bf11eb4d7c5138bcee5399572267e2ed9c990044e704', 't3.1.review.f992d996d1d8d4068a105578': '1b40ffc8e4b86b0ef2d922c098f82a4a3723bfdea9a22361678582440e748172', 't3.1.review.6acdc0ae961ef439aa2cd32f': 'b4bd26ef9dd1c02074795e9e95c57026644aa078f00c687ea79eba83a617ab31', 't3.1.review.de9639d7401d9af8077fe95a': '59c22606b88bfff9043020104635a640bbc36b0855195c5db8ec622ec9ac32ca', 't3.1.review.7811dca1025e761e7f458cc8': '668fff715fd417ec0f6d7f40e1041cd7fae19cc11c716acc41956b382f24a888', 't3.1.review.4943b750aac3c7ac412ca5af': 'bc937de4263e8b3a725d6ad63cfd8801864a9b869944c3712e3faa04f02aafb0', 't3.1.review.f02c57c400f97f83ddd5db7d': '3e4f240465ebe9524c4f30b9ec80d8d460aa92476ef2e1f48cf4a776f75b648a', 't3.1.review.c34214a90dfa1326069ed2e6': '7f128136ff9581c89942ca6b65604856e4dcd6c99000164c77ce540ed8beb9c2', 't3.1.review.15eee333f727fa32ed896467': 'baa95ab09bd8202350b51cefb35a3876302f7b0436243d235a869c304e5ca335', 't3.1.review.77f9400143bb4ad95a5e1065': '6b548405bf22ee71baca4946aef0cf1faa0e92c522a05052c6e89d1f39a42593', 't3.1.review.0a9d830d378c787a3f6a8c7c': 'c5dd7920a4a8248ac39c4b6bbebb905a5f13d0222ac7975d8f43addeec95d6dd', 't3.1.review.634958885c6994377c38177c': 'dfa86a3ffb24197d88e7282521ce46fb57b56f05363a3d37da3bbc35be4a3a9b', 't3.1.review.193bc9b77e228463994f94fb': 'ec496e3f7e69a0d281cad3bae459a3a3b78cfbdc90a919ff001d5aadff3c3e4f', 't3.1.review.39bdfd90620b6b60ca4a4c83': 'b02ab5dcb098cc2e6ad08bcd1332be93d08e9dcbb893859a301b7f72ea975104', 't3.1.review.98037a9e6f1eb565f4699114': '10173d6210b5cb8ab0e13ed661fe7db7dc3b0150e65d4efa8a90fa71d4462ed0', 't3.1.review.4f1c3cf5c2273d5ccfbd3fe4': '843253db97145739a43c23c032b70c670ca14c038cdc8eb6a89f2a71eb2eb935', 't3.1.review.b3b4294f386ce162eb01db1e': 'b4df6f433f0d2cca09a32b0f78d020c3b499daa4e0d8aeb334b101f8c3ff621d', 't3.1.review.3ddedeff8b2a518874208f6e': '5e081bd9ba96a0ae98533ebb7d6be7e32b77a1bfe10d719fae2c515e3108971b', 't3.1.review.094aae8b06c048bfc1acf785': 'ae85ff56dda975adfae4315b39136bf7dffa6cb7f9e42c7552609edd5f3abb49', 't3.1.review.88773853f8257fe08dacc6f2': '08d5e8fb7aeb2b90897dc00ca25e711701e03b58b65e1562a5421858b9c06f3f', 't3.1.review.ad9212e818ce405a69dcd6f8': 'edddfc4c7a8195eef01a583d823c125739490863d3abcd356ced838bf51ea856', 't3.1.review.debbc4061bc3686386a03482': 'bcef3fec5b2b760cb7e1098572a0f32cfb44b6686919f2cac723b28312354aae', 't3.1.review.fe99785993252614cc75dbb3': '6ecf8909f8290210bc8c7e8dd818652d52a872c97be6c21cef5963a6c613fcbc', 't3.1.review.af8a8694324d72fcab063471': 'f302aa0f296bfc188545509c9f62d48369318f47128b8df436e7cd623593dcb4', 't3.1.review.41adb1f3a4cd984dde1e9473': 'acd198aaa30c9db06a115b67cb10b22d2eb4129b502bac88b49e06bd8e63b0e5'}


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
