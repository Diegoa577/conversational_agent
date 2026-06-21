#!/usr/bin/env bash
# Run the pytest suite inside Docker. Any extra arguments are forwarded to pytest.
# Examples:
#   scripts/run_tests.sh
#   scripts/run_tests.sh -v
#   scripts/run_tests.sh tests/test_rag_service.py -v

set -euo pipefail

cd "$(dirname "$0")/.."

docker compose --profile test run --rm test pytest "$@"
