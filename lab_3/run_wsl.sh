#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
python3 -u run_benchmarks.py 2>&1 | tee run.log
