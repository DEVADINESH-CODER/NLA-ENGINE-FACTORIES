#Requires -Version 5.1
<#
.SYNOPSIS
  Wrapper for scripts/bootstrap_db.py (loads repo .env via Python).

.EXAMPLE
  cd <repo-root>
  .\scripts\bootstrap_db.ps1 status

.EXAMPLE
  $env:SEED_ADMIN_EMAIL = "you@example.com"
  $env:SEED_ADMIN_PASSWORD = "your-secure-password"
  .\scripts\bootstrap_db.ps1 reset-and-seed -Yes
#>
param(
    [Parameter(Position = 0, Mandatory = $true)]
    [ValidateSet("status", "apply-schema", "seed", "reset-and-seed")]
    [string]$Command,

    [switch]$Yes
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $py = "python"
}

$pyArgs = @((Join-Path $RepoRoot "scripts\bootstrap_db.py"), $Command)
if ($Command -eq "reset-and-seed") {
    if (-not $Yes) {
        Write-Error "For reset-and-seed you must pass -Yes (destructive)."
    }
    $pyArgs += "--yes"
}

& $py @pyArgs
