$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Launchers = @(Get-ChildItem -LiteralPath $RepoRoot -Filter '*.cmd' -File)
if ($Launchers.Count -ne 1) { throw "expected exactly one launcher, found $($Launchers.Count)" }

$Launcher = Get-Content -Raw -LiteralPath $Launchers[0].FullName
foreach ($Required in @('%~dp0', 'build-memory-viewer.ps1', '-ProjectRoot', '-Open', 'pause')) {
    if (-not $Launcher.Contains($Required)) { throw "launcher missing: $Required" }
}
if ($Launcher -match '[A-Z]:\\Users\\') { throw 'launcher contains an absolute user path' }

Write-Output 'LAUNCHER_TEST_OK'
