# Run the pytest suite inside Docker. Any extra arguments are forwarded to pytest.
# Examples:
#   .\scripts\run_tests.ps1
#   .\scripts\run_tests.ps1 -v
#   .\scripts\run_tests.ps1 tests/test_rag_service.py -v

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectDir = Split-Path -Parent $scriptDir

Set-Location $projectDir

docker compose --profile test run --rm test pytest @args
