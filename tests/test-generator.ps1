$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$FixtureRoot = Join-Path $PSScriptRoot 'fixtures\complete'
$OutputDir = Join-Path $PSScriptRoot 'output'
$OutputPath = Join-Path $OutputDir 'memory-viewer.html'

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

& powershell.exe -NoProfile -ExecutionPolicy Bypass `
    -File (Join-Path $RepoRoot 'scripts\build-memory-viewer.ps1') `
    -ProjectRoot $FixtureRoot -OutputPath $OutputPath
Assert-True ($LASTEXITCODE -eq 0) 'generator returned non-zero'
Assert-True (Test-Path -LiteralPath $OutputPath) 'output was not created'

$Html = Get-Content -Raw -Encoding UTF8 -LiteralPath $OutputPath
$ProjectMemoryText = -join @([char]0x9879, [char]0x76EE, [char]0x8BB0, [char]0x5FC6)
Assert-True ($Html.Contains('id="memory-data"')) 'embedded data element missing'
Assert-True ($Html.Contains($ProjectMemoryText)) 'Chinese content missing'
Assert-True (-not $Html.Contains('history/README.md')) 'history instructions were included'

$DataMatch = [regex]::Match(
    $Html,
    '<script id="memory-data" type="application/json">(?<json>.*?)</script>',
    [Text.RegularExpressions.RegexOptions]::Singleline
)
Assert-True $DataMatch.Success 'embedded JSON could not be extracted'
$Payload = $DataMatch.Groups['json'].Value | ConvertFrom-Json
Assert-True ($Payload.schemaVersion -eq 1) 'unexpected schema version'
Assert-True ($Payload.files.Count -eq 5) 'unexpected memory file count'
$History = @($Payload.files | Where-Object category -eq 'history')
Assert-True ($History[0].name -eq '2026-08.md') 'history files are not sorted descending'
Assert-True ($History[1].name -eq '2026-07.md') 'older history month is missing'

$MissingRoot = Join-Path $OutputDir 'missing-project'
New-Item -ItemType Directory -Force -Path $MissingRoot | Out-Null
[IO.File]::WriteAllText($OutputPath, 'previous-good-output', [Text.UTF8Encoding]::new($false))
$PreviousErrorPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
& powershell.exe -NoProfile -ExecutionPolicy Bypass `
    -File (Join-Path $RepoRoot 'scripts\build-memory-viewer.ps1') `
    -ProjectRoot $MissingRoot -OutputPath $OutputPath 2>$null
$MissingExitCode = $LASTEXITCODE
$ErrorActionPreference = $PreviousErrorPreference
Assert-True ($MissingExitCode -ne 0) 'missing memory directory should fail'
Assert-True ((Get-Content -Raw -LiteralPath $OutputPath) -match 'previous-good-output') `
    'failed generation overwrote previous output'

Write-Output 'GENERATOR_TEST_OK'
