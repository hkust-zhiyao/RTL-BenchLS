"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.115f368c67d90566683': 'ab86edcd4cdf736029e08f8fa9295f4bbc6b5c4d7f01cdc05f535916f2c8208f', 't1.3.s1p.ec53c753261d6dd48fa': 'd97a3bd9a7a57bb7fdb4294e0d8c75ab98c00515d96b0d0f87e47c2e793e6292', 't1.3.s1p.ebf108de9ce69ed5746': 'b23135dea70533fb72c8fe93f23b003fdf52803ed2ec24c3b4f2566974e67635', 't1.3.s1p.6316e650ea7272781ed': '47eb4cf0e01f546d9cac258a656fc3271898519f52c33dad412d64f8d1fd6549', 't1.3.s1p.99c20caf0b1fa28ca98': '242fa67c198ac915b20422f037202531fe23d98f7514fd41f800b0500da7842d', 't1.3.s1p.ad05563a50ff25b3a81': '6a65658508e7c1207389ada7191eafd511ce6bfcafe3bdcae1277b7b8d98fb9b', 't1.3.s1p.f42ec2ba7d63c96a6e6': '4032a134ed33b051ffabadcce00944fdda0c93ef53db84f960235c17b1e2c1b9', 't1.3.s1p.3046a33a4fa5aa68fc8': '0e5c1c5a04ffe5d43767852c63e211e6b19904c8e8e625c95c1e372ae574346f', 't1.3.s1p.7f1b3a3cea8ea1ff4fb': '39d6b3fdec3ce7f3ae88a162fbf8b258fed3b5995a72f13d43adc90be34d9c52', 't1.3.s1p.73b38fbee5ff0afea3c': '09af117abf6542330e22a7d45b6b383648fb91d530613ca482275ed977d7bd89', 't1.3.s1p.bb48ef189e416cb68da': 'b659a13c30ea0a1c4bc4018d19e81bc484c993be38003192fb09503d0db4e931', 't1.3.s1p.2c31c393325fb6131e6': '3773b293bfa4a879754c678543db37b04701dea0f11fe92e34cb686f78292c35', 't1.3.s1p.38a4e3dfa387404bec7': '5c7f45e1fbbe0e95b38f5d216f3e5359cb2b1140325a23adae8557ec9332eab3', 't1.3.s1p.81bfdd9ef71520a26ad': '8500fa7298a739375fc852e7f80fb5119c37640d5bfa150bf374be4c6ac250af', 't1.3.s1p.3e51715af17f8b7ef39': '9b89b9306a85c432d57b1e2c8eb94dac2cc51707d5c139840c44a940b368269a', 't1.3.s1p.3203921aa0f71c6cb28': 'da4e9eb4cbab66e1612e24f005635eb3fffc2b08f530f0f1c43408024b7edca0', 't1.3.s1p.84dc4ae0135a34bf22d': '9852ad30dc852e954ca93408eeede2281ce5087a9b6730e93306a15351f3ab4a', 't1.3.s1p.6787e8ef5f6fd3ca90a': 'e7cc2d13d643b682d6a6225078751c6ab55abf378421986d5c35606a51780182', 't1.3.s1p.ba2e36435912c54f8e2': 'd00be6a9cd79307dbcf35d5a2933239859e3898d070e34be8cae91bcf83ef093', 't1.3.s1p.b6ba352bc398a82a0f9': '6d174245796f73ea273dfcd63b02523806c7f0766f81a3687dc5979400de5b3d', 't1.3.s1p.9c46e189eb02c1d4510': '72f54a80ca033535459fbf97b6c37c7f7a21ea6b7d16ba620f4567da0348653b', 't1.3.s1p.ec2bfbeb01aa53adad6': 'f1bf379da6d4da891d49e094267e269d7b8770d32bc94314d4d88ce62acc63f0', 't1.3.s1p.6404c71c9465a3dc553': 'ab090c1daefa9a6dceb97dd95f7cd4394b333dba11a9fdbdca83c706087d5d6d', 't1.3.s1p.580cb05d03557d34cbc': '02f805d04b154bda4e9e297f5e659c1918e7d1ae189f9c5da3a0f28a9c5bd19e', 't1.3.s1p.e67eae65356f7561d06': '453c42e2cd3158ac58b407b755f03ed63d5209eec27e2192c809ae9b7a2de7e1', 't1.3.s1p.91eb6e26b6ec77bf5bb': '512b23677c6c1982ab4319250b979bfe949daa38660fcc6c8b98be766e67db71', 't1.3.s1p.03a49cbc7951ca59bc1': 'a43c27404d572dfd132be2430d1450f5ba88ffaa838d7ce972a10b56404ebef5', 't1.3.s1p.8f7dea2de60676498b9': 'f010a59e348834ef9c75fedfa35a4cb88195b0f4c11d95a9052c36952503ed0a', 't1.3.s1p.8278cf23105f6fa3df6': '2660f9f008c732ccfbe6e7985ea8bb03f2dea8ffd71676f7d227a9dd95305ec3', 't1.3.s1p.80bbe18df4b25b13b3d': 'a26dc811c989cdc6821c37908408ecc92d6b06794211bea9b9e6a40f829117c6', 't1.3.s1p.2961f9a6d14bf7096a3': 'c08115b7e4b77726b3705d5cb7c8faf0dfde806022c98d89ed00d369a14ab551', 't1.3.s1p.bc7135bb0a582206c4c': 'c09cf29893a258bd0ef5b5508877c25ac21daaf42796b74e37de3884fdf525a5', 't1.3.s1p.8e87c13872a7dff8487': '7711724caef5a087b27496c5fa027425936426d20fd5559e347ebd3149431aa0', 't1.3.s1p.633f3b56cc50389cb37': '37893b4883dfea27683fb071854eaa38ea77659145e5df5540d5f55fbe2c8fce', 't1.3.s1p.87e19dfb9c3ad703e7e': '2c31fdd9aac0d652771e0372a63385c891e1cc5d4a047f590747942a48aff17d', 't1.3.s1p.9ddc2bc8298857d6209': '9ab9940d1d1c8e43d7ef740fa7b4dc3e5e73f7deac2aedbadd16ebe86f283649', 't1.3.s1p.e321b72a572eeb6d714': 'a92ced3f0d6e96895a29e1fd0bc8edcf578315e877ac917d3fd8771860edf774', 't1.3.s1p.dc53bf2be28883eeca9': '155c327f3cb06fdc2b180f063a8a2b8306a53bdbdcef1e6bfa1ebedeb7134514', 't1.3.s1p.33847677314dee83d90': 'f83499beb2f500c303e2345317524970c4306f77225f552262a3ce6d0076c6ef', 't1.3.s1p.56714ada09d5fc5c2a8': '19ad0d66586a2ac701490d3c7100890b019ffccbd120e6cd802e533c1e3b867c', 't1.3.s1p.1268ca2cd17557e0a21': '6f1cf01a29a4509a8caee0ec95c5e69709b174a08f6709e646b605265786920d', 't1.3.s1p.7f3ad67687cc74f2d12': 'e2c3da9c85fd55032fc8af150cbacf0201e93e49df11794b8873f9355786e938', 't1.3.s1p.75753e7d1c71ad6c9de': '75e2682feead954b338ad5ddfd7ff61676c15d1fec6c056d596dced206dfd0b3', 't1.3.s1p.f377a26989941868663': '677a639f5079ee7801113c3aeb771c63beea3bb5b0456b7118ee83574421aa94', 't1.3.s1p.db765f010d8ef8d1d3a': 'd17782a1ecf21d6d45edb03ceb89c22773feffd5b9cf8ca77eec5c484e94de9b', 't1.3.s1p.271992f651b786dee91': 'e52aa0ec2c506427f3055a080185368fdcdbaff9c8a5a2cd5289631c380f099e', 't1.3.s1p.2b789755376420dae81': '65ae08beea18a3a387040cf57d95fee53538cb4f492d342d676e979a620043c5', 't1.3.s1p.823a1d90fc361f21230': 'da73f4097b131dd5e3238d917fcd8680c190ad2c904328804b45ffaed7eb923a', 't1.3.s1p.f935e45d74797d473a3': '466f98c25db0018097f1e445b60511af126fa6f22515783c3cb43ebb4126d7ab', 't1.3.s1p.d93a6ee09b735ec7f60': '2b5e03b948576a0544e177aa9f214776496aca1a8158cec40fa814e41b38a86f', 't1.3.s1p.7b9ea8346d0b1b7009e': 'f3f4b2b58abb7c9dfb8ff6f175ff9132a243692c91f96a9d9ca5f08366d06682', 't1.3.s1p.6993a10b36ef50dc9dc': 'f9eef228ca03e90f1501a7050f288d9cf506e0c62a960113a564b747697745f5', 't1.3.s1p.7f7043f1ea8992a9b75': 'f5c1a218740b28835d72653b3f732d9bee94d9d28688410c3486f0d90f2ec5cd', 't1.3.s1p.301cfd7ae83c3870640': '6153356a1e1293d6dce408101afca282b87f863ba9443ae75ca5d86687370b28', 't1.3.s1p.d475571713d1a7ae087': '78b3488bd3e851b9a8e67fb1bd422ea754e8404e946fe0f2482fa28f30542280', 't1.3.s1p.3090eaede6273910030': 'a6bf700423ff40a515ec19cf3b10ec4d264d5a8cd333dff7883a98e007f0aa43', 't1.3.s1p.0068ee48e3476455d32': '7e7d2d5cf955a5c2ce356dc9b51cdf8a4ac7b93d946a6282bba4d75be9bbc3d4', 't1.3.s1p.4d8feab074fa08af52f': '799615619c765353aefa54772979330e7c0eb10ead292f9dffeacdd26c215002', 't1.3.s1p.05c1ba604b7d6b1242e': '17ed11e61151a4b55cdce64dd9a54cd916e4fde45925a3c5a78cc748269a87a4', 't1.3.s1p.ea043e298c08f599868': '9b3f5329f65d5a77d31632bc7976abe05ebeb7437754f7705bb01ebedde3c224', 't1.3.s1p.04e6bc13f215c37541c': '87156e5ac6119eca6161f7cf214e9f98ca7d4a8f9e84cb31a133bfd256442e8a', 't1.3.s1p.18e277fac9583e30906': '2e2ac6a2cea6512aadd0af3d9fd64cf1d92dd1135cd64a5072a6090b8c33a193', 't1.3.s1p.f2eb3e9ef75964fe951': 'e8c36df1942066d6fd015b85c8a4af422aa81bfdf8035129add3d83518878587', 't1.3.s1p.97ed078d1d86093c124': '8b72cf2b47852f4db7760b182a70fe9af12f2304550415ad6a1038bbef3858a5', 't1.3.s1p.fcabc8c5a1e3afad60a': 'ee770291b56cfb7c566f1c48e78bb33b2312bf5736299f1ef7e627ebe64d1e40', 't1.3.s1p.8f0686c22665564daba': '305d9f1a867437867770a8a408aebbb8bf712ecbdaf3489a5efe0d0ad5b6f106', 't1.3.s1p.2aa5448e1ee4388fadf': '129c79e5b53915fcdea21792a3e95354b4936b8df479b69fbda7b752aa7b1080', 't1.3.s1p.ac7019a7a45fe013b53': '2e8f4a0f4526c842218f8e795bc130308b128cf29caea1ae6dd2a47753443da2', 't1.3.s1p.ee43fa0d3f28c8c28d8': '7b34e5956ca44cb1fd544ddab66d556c294f567b180c0ffbb202d9af1ee8ae44', 't1.3.s1p.495cd514d92686b7dcc': '2c823a424cc92b436af856aed59903f39c8e193e1c13d9a76190884dc8766882'}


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
