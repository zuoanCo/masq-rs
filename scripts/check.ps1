$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param([string]$Command, [string[]]$Arguments)
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Invoke-Checked "cargo" @("fmt", "--all", "--", "--check")
Invoke-Checked "cargo" @("clippy", "--all-targets", "--all-features", "--", "-D", "warnings")
Invoke-Checked "cargo" @("test", "--all-targets", "--all-features")
Invoke-Checked "cargo" @("build", "--release", "--locked")
Invoke-Checked "python" @("scripts/check_links.py")
