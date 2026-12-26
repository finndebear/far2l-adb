#!/usr/bin/env bash
set -euo pipefail

# Keep the existing CI entry point usable from outside the checkout.
here=$(cd -- "$(dirname -- "$0")" && pwd)
exec python3 -B "$here/run.py" --group regression --build-dir "${1:?expected a TESTING=YES build directory}"
