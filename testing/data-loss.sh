#!/usr/bin/env bash
set -euo pipefail

cmake --build "$1" --target hexitor_save_test
ctest --test-dir "$1/plugins/hexitor" -R '^hexitor_save_' --output-on-failure --timeout 30
python3 -B testing/test_ci.py
python3 -B testing/perf-regressions/run.py
passed=0
for test in plugins/{adb,mtp,memo,preview}/tests/*.py; do
    python3 -B "$test"
    passed=$((passed + 1))
done
echo "$passed plugin test scripts passed, 0 scripts skipped"
