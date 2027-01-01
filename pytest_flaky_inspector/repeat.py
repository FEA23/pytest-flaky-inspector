"""Repeat a selected test in isolated pytest processes."""

import argparse
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("count", type=int)
    parser.add_argument("target", help="pytest node ID or path")
    parser.add_argument("--profile", default="repeat")
    parser.add_argument("--open", action="store_true")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    extra = argv[split + 1 :]
    if (
        not 1 <= args.count <= 30
        or not args.target.strip()
        or args.target.startswith("-")
    ):
        parser.error("Choose 1 to 30 runs and a test path or node ID")
    failed = False
    for i in range(args.count):
        print(f"Run {i + 1}/{args.count}", flush=True)
        mode = (
            "--open-flaky" if args.open and i == args.count - 1 else "--inspect-flaky"
        )
        code = subprocess.call(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                mode,
                "--flaky-profile",
                args.profile,
                args.target,
                *extra,
            ]
        )
        if code not in (0, 1):
            return code
        failed |= code == 1
    return int(failed)
