#!/usr/bin/env python3
"""Duplicate stdin to a log file and stdout without `tee`.

CI runner and builder images based on Ubuntu 26.04 provide uutils `tee`, whose
0.10.0 implementation panics when the input and output pipes have different
capacities ("2nd pipe should have enough spare"). Keep the pipeline logs using
Python instead so the build job cannot abort while teeing BuildStream output.
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--prefix", default="")
    args = parser.parse_args()
    prefix = args.prefix.encode()
    with open(args.log, "wb", buffering=0) as log:
        for chunk in iter(sys.stdin.buffer.readline, b""):
            log.write(chunk)
            if prefix:
                chunk = prefix + chunk
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
