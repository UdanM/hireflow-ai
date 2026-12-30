
#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")"

echo "========================================"
echo " HireFlow AI - Dashboard Test Suite"
echo "========================================"

echo
echo "[1/3] Service integration tests"
python test_services.py

echo
echo "[2/3] Database permission tests"
python test_permissions.py

echo
echo "[3/3] Dashboard interface tests"
python test_dashboard.py

echo
echo "========================================"
echo " ALL DASHBOARD TESTS PASSED"
echo "========================================"
