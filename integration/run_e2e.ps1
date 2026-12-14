# integration/run_e2e.ps1
# Wrapper for integration/e2e_smoke.py.
#
#   .\integration\run_e2e.ps1
#   .\integration\run_e2e.ps1 -BaseUrl http://localhost:8000 -TimeoutSeconds 30 -Verbose
#
# Sets PYTHONPATH to the repo root (so `import ai` from the assistant route resolves),
# runs the smoke test and propagates its exit code:
#   0 = all checks passed, 1 = real failure, 2 = blocked (env prerequisite missing).

[CmdletBinding()]
param(
    [string]$BaseUrl = $(if ($env:API_BASE_URL) { $env:API_BASE_URL } else { "http://127.0.0.1:8000" }),
    [double]$TimeoutSeconds = 30,
    [string]$Email = "",
    [string]$Password = ""
)

$ErrorActionPreference = "Stop"

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$script = Join-Path $here "e2e_smoke.py"

if (-not (Test-Path $script)) {
    throw "e2e_smoke.py not found at $script"
}

$python = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $python) {
    throw "python (3.11+) not found on PATH. Install Python 3.11 or activate the venv first."
}

# Repo root on PYTHONPATH: the backend assistant route imports the `ai` package from here.
if ($env:PYTHONPATH) {
    $env:PYTHONPATH = "$root;$env:PYTHONPATH"
} else {
    $env:PYTHONPATH = $root
}
$env:PYTHONIOENCODING = "utf-8"
$env:API_BASE_URL = $BaseUrl

$cliArgs = @($script, "--base-url", $BaseUrl, "--timeout", "$TimeoutSeconds")
if ($Email)    { $cliArgs += @("--email", $Email) }
if ($Password) { $cliArgs += @("--password", $Password) }
if ($VerbosePreference -eq "Continue" -or $PSBoundParameters.ContainsKey("Verbose")) { $cliArgs += "--verbose" }

Write-Host "repo root : $root"
Write-Host "target    : $BaseUrl"
Write-Host "python    : $($python.Source)"
Write-Host ""

& python @cliArgs
$code = $LASTEXITCODE
Write-Host ""
Write-Host "e2e_smoke exit code: $code  (0=pass, 1=fail, 2=blocked)"
exit $code
