"""Run the whole spike: generate the data, load it, then check the load.

Stops at the first step that fails and returns its exit code. Each step
inherits this process's environment, which holds the database settings.
The load step drops and rebuilds the tables in that database.
"""

import argparse
import subprocess
import sys
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the spike end to end.")
    parser.add_argument("--out", default="/tmp/spike-run", help="data folder")
    args = parser.parse_args(argv)

    folder = Path(__file__).resolve().parent
    steps = [
        ("generate_sources.py", "--out"),
        ("load_exact.py", "--in"),
        ("check_load.py", "--data"),
    ]
    for script, option in steps:
        command = [sys.executable, str(folder / script), option, args.out]
        code = subprocess.run(command).returncode
        if code != 0:
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
