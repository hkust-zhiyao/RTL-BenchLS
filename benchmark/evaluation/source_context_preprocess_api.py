"""Cold packaged preprocessing; no proof or native tool is invoked."""
import argparse
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--package', required=True, type=Path)
parser.add_argument('--source', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
parser.add_argument('--pyslang-path', type=Path)
parser.add_argument('--submitted', action='store_true')
args = parser.parse_args()
if args.pyslang_path:
    sys.path.insert(0, str(args.pyslang_path.resolve(strict=True)))
sys.path.insert(0, str(args.package.resolve(strict=True).parent))
import module_formal
assert Path(module_formal.__file__).resolve() == args.package.resolve(strict=True).parent / 'module_formal.py'
package = module_formal.load_package(args.package)
module_formal.preprocess_and_check(args.source, package, args.output, args.pyslang_path, args.submitted)
