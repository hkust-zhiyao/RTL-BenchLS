"""Run the calibrated event preparation and confirm each local verdict with JasperGold."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from verified_project_event import check_commercial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--commercial', action='store_true', required=True)
    parser.add_argument('--timeout', type=int, default=60)
    args, tool_options = parser.parse_known_args()
    command = [sys.executable, 'run_aes_mixcolumns_project.py', '--output', str(args.output),
               '--prepare', '--timeout', str(args.timeout), *tool_options]
    if args.profile:
        command.extend(['--profile', str(args.profile)])
    prepared = subprocess.run(command)
    if prepared.returncode:
        return prepared.returncode
    path = args.output / 'result.json'
    result = json.loads(path.read_bytes())
    if 'profiles' not in result:
        return 2 if check_commercial(args.output, result, args.timeout)['status'] == 'hold' else 0
    outcomes = {}
    for label in result['profiles']:
        folder = args.output / label
        local = json.loads((folder / 'result.json').read_bytes())
        outcomes[label] = check_commercial(folder, local, args.timeout)['status']
    statuses = set(outcomes.values())
    status = ('non_equivalent' if 'non_equivalent' in statuses else
              'equivalent' if statuses == {'equivalent'} else 'hold')
    result.update(status=status, equivalent={'equivalent': True, 'non_equivalent': False}.get(status),
                  counterexample=status == 'non_equivalent', commercial_profile_verdicts=outcomes)
    path.write_text(json.dumps(result, indent=2) + '\n')
    return 2 if status == 'hold' else 0


if __name__ == '__main__':
    sys.exit(main())
