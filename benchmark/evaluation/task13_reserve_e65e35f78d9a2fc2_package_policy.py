"""Bind the recovered declaration-order case to its exact portable evaluator."""

from pathlib import Path
import subprocess
import sys

import artifacts
import issue_preservation as runtime
from source_context_package_policy import evaluate_via_packaged
from source_context_package_policy import stage_bound_package as common_stage


APPROVED = {'t1.3.s1p.cf288976c5971b0c91d': '8f4e56da09681144828c20749493947606d7620978e7cca38999bc5181f14ca1', 't1.3.s1p.c08bbff985b5fd77deb': '766a05f03d3879ddbf965bc519ac6843b669ba13e747bcdde9008950d946bdfc', 't1.3.s1p.e83406608571e4a0374': '4cc27948e21005653b6dd4bae15ae98d7513b918971b87108dc7f7e81fefb986', 't1.3.s1p.474ad3686a5f2a84852': '4e62a3acdfed8bd8d3d278342a106ba2cfb785842ad7d01db6834c8d2879570b', 't1.3.s1p.7dd67e3521f5aeef74b': '7c496ce7a1e2ab6955c316a419761651f09daf17c16016b8e5d35437cc560562', 't1.3.s1p.72aac475533d1f2bd08': 'e50c6a1de395b39871eb1995820a6aba72efc06a896aadbc465d00844b55977e', 't1.3.s1p.c82bb85b8256f2fa60b': '1c3b3e18aa829cdf5bb2393302fb332d9271df5d6fd9597d3d1c2ff3bb932ca4', 't1.3.s1p.121a1120e5e1e45d39e': 'f41846adf6c847c6457023c3262d24e539fcde7f6d7f6fba0614c5c7fb501626', 't1.3.s1p.552ca74f58365bc78d0': 'd7af06ca0efa0fa0a2c332b5c0d44016392c9d44784736370ab7ab67905e7888', 't1.3.s1p.51528ca3298232b2752': 'a0f503074eba6a1d47c2ed004253ecc7f33c3076a9a28ff0491a7cf6fd459be9', 't1.3.s1p.44ccad485193f99d5e1': '4554c376a844c40ebfb3458100c92acb99bc95d2b4dcdea65a4948e6c154be25', 't1.3.s1p.4d31f65e1a698ee4474': '8ae7bf24ea019adb167d920a732d87542cbc7504301563055610d3fafc8c0851', 't1.3.s1p.09c8dd693af432e78f6': '017df4939f49fca5df93e87ebeaadebe8594989bf63fe4d5af52dcb0128a5079', 't1.3.s1p.16be49115b4be080e8a': 'a0f459a7f2282d9cdc33cc7525be67a12e07ba8dd918db4e645a7cd510fdfa14', 't1.3.s1p.f6c8dc8ea9bd447bfd7': 'b3eefcf0534d83adc509dd29612ba24cb39130b917cc7b2462fd1537aa298524', 't1.3.s1p.5221acf379f643cb574': '39228ad41f54cebbe347fc4882da1a56f19ee1754489eeb8c5ac8623b1ab3040', 't1.3.s1p.cb1eb1039f1a916b852': '01f22261b0f6d70c5bb14ef446de6ea4fd73536d1e9530fb391201d82a1c9881', 't1.3.s1p.7d9fa726022d2374103': '8e62a8ccdb2ca7c00e131f1b6cd9c2388bd152b86ade90df9b3b5fe96adf3a97', 't1.3.s1p.963e21cf82b74596cb9': '34a6c83125bbb6a73592b8731644e72557eb2e4f77d9d8bbe3754b56b42c2398', 't1.3.s1p.e1c06b72e95ad554190': '706ce44ad349db8443fd04ff64838070d71d877c52ae14fe843b92d0706afb93', 't1.3.s1p.4922cd78e1efca6672f': 'b9a85184d976ea54de169f1755d6c5996eeff622e8e011cc6a00449deaf43355', 't1.3.s1p.5c6dd4e78291e3304b9': '2fd9b088ab62033e400fd052a965c5e7b2c2d943e8fcc3e361e752c03728e0cd', 't1.3.s1p.a328187f1da7818808d': '662d1fb2ffd475e1824bf0487cc2c99aa98f01769a0eefb4c125c22a259973f5', 't1.3.s1p.15cfb5ae2607e3b65e3': 'f0bb6646abbe80951b010bcfce6ef600626aad50a7f640697720154a74bd454d', 't1.3.s1p.a11e2a1fc0bd70545aa': '919687b4f063df511002a9640e6047dc98a4907362db9d6bc709d6b1f3b54359', 't1.3.s1p.6dfb096bfe36f4049b7': '0b703fcd585a1aa11f29d3a763d683ad6bccb181f4806b9f870d6a316c12720e', 't1.3.s1p.6f49f16ad4612a478a2': '5f5524cdda865153485a04b2a8ccd48634849a8508426ff08173014226465822', 't1.3.s1p.fc6d0df5fe0c9632b49': '591ecf90b5b0356d59edf4e0e89ff515f7b6265029233119e959d717b8a4ab5a', 't1.3.s1p.ae799874eff020aaa23': 'a395dc7e8c481207ce530078b5dd6d576f130e566ed7838c64aec8249c513128', 't1.3.s1p.adced2f3a7af7e2b41f': 'c651957223e339653a47f259dcb354d07e7b7ea7305b28da8c5dfea2d51394a8', 't1.3.s1p.27d29d5068fb6d25fc6': 'ec792ccafd63d8c2944a1ea26bd6b3ef70d1e833a27ab324435f9f5d3486eb74', 't1.3.s1p.48d430166af258b9edb': '06db3e81ac845e0cf8ee201a28db725879c021916ab3f755a3e797ab43732b37', 't1.3.s1p.08745416347d5f96cc9': '7b411c2427ef8b3e72477d37af8b3e4f96c4a140df3422d4cd3282ae2cec996f', 't1.3.s1p.b726a7d262175688d9d': '94a5f8cab947e4bacaaf134860ceac365f5f0f18b209ceea676db694336e573b', 't1.3.s1p.f56376b97f7a66c2295': 'ce042b34f62fcf876e7684322b3b9f209c075ab40916a87f9ebb51432f7f5bc7', 't1.3.s1p.b3468149f6c4159faec': 'e5a6dd5eb7b2b1ff942f7ff78c79899b202007d234c663432a4bb89d8e9b2cef', 't1.3.s1p.eea97a706dcfa846afc': '6a5771aa8f7b7f4b5a84941b8212f59c95c17b985373881e98f3c1174343277e', 't1.3.s1p.33b3d55b8ca511cdaa2': 'f9fbd6252a84ae8ec08d9e3b587bf56c8505ba7f79a58565d419cfe50e3ed6cc', 't1.3.s1p.8f8220fce0ee5a67995': '4010a456897d582f89d50a576ec31be1f9be45e343baec4e3b2145dd8df28459', 't1.3.s1p.7d855f2a3c31c2a9fb7': '579075647398c3541baae2aa22b5f4820663689de4e230301dbf5b833178fb31', 't1.3.s1p.0db6de45e3ccb6f329f': '6748590806cf6fd49e3e9af880ea351d3fdeb038c91fd92b1c0d80be6a0b8f63', 't1.3.s1p.8f485146791f56ac70e': 'd64bf9573065950ed2a17a0fa5063ad1ffb48341386964d50cdbb133aafd3bc5'}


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
