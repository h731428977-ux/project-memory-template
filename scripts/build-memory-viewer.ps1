param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot,
    [string]$OutputPath,
    [switch]$Open
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'

function Read-Utf8File([string]$Path) {
    return [IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8)
}

function New-MemoryFileRecord(
    [string]$Category,
    [string]$Path,
    [string]$ProjectRoot
) {
    $exists = Test-Path -LiteralPath $Path -PathType Leaf
    $rootPrefix = $ProjectRoot.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    $relativePath = if ($Path.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        $Path.Substring($rootPrefix.Length).Replace('\', '/')
    }
    else {
        [IO.Path]::GetFileName($Path)
    }

    return [ordered]@{
        category = $Category
        path = $relativePath
        name = [IO.Path]::GetFileName($Path)
        content = if ($exists) { Read-Utf8File $Path } else { '' }
        missing = -not $exists
    }
}

function Get-MemoryPayload([string]$ProjectRoot) {
    $memoryRoot = Join-Path $ProjectRoot 'memory'
    if (-not (Test-Path -LiteralPath $memoryRoot -PathType Container)) {
        throw "MEMORY_DIR_NOT_FOUND: $memoryRoot"
    }

    $files = [Collections.ArrayList]::new()
    foreach ($standard in @(
        @{ Category = 'current'; Name = 'current.md' },
        @{ Category = 'decisions'; Name = 'decisions.md' },
        @{ Category = 'facts'; Name = 'facts.md' }
    )) {
        $record = New-MemoryFileRecord `
            -Category $standard.Category `
            -Path (Join-Path $memoryRoot $standard.Name) `
            -ProjectRoot $ProjectRoot
        [void]$files.Add($record)
    }

    $historyRoot = Join-Path $memoryRoot 'history'
    if (Test-Path -LiteralPath $historyRoot -PathType Container) {
        $historyFiles = Get-ChildItem -LiteralPath $historyRoot -File |
            Where-Object { $_.Name -match '^\d{4}-\d{2}(-\d{2})?\.md$' } |
            Sort-Object Name -Descending
        foreach ($historyFile in $historyFiles) {
            $record = New-MemoryFileRecord `
                -Category 'history' `
                -Path $historyFile.FullName `
                -ProjectRoot $ProjectRoot
            [void]$files.Add($record)
        }
    }

    return [ordered]@{
        schemaVersion = 1
        projectName = Split-Path -Leaf $ProjectRoot.TrimEnd('\', '/')
        generatedAt = [DateTimeOffset]::Now.ToString('o')
        files = @($files.ToArray())
    }
}

function ConvertTo-SafeEmbeddedJson([object]$Payload) {
    $json = $Payload | ConvertTo-Json -Depth 8 -Compress
    return $json.Replace('&', '\u0026').Replace('<', '\u003c').Replace('>', '\u003e').Replace(
        [string][char]0x2028,
        '\u2028'
    ).Replace(
        [string][char]0x2029,
        '\u2029'
    )
}

function Write-AtomicUtf8([string]$Path, [string]$Content) {
    $directory = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $directory -PathType Container)) {
        New-Item -ItemType Directory -Force -Path $directory | Out-Null
    }

    $baseName = [IO.Path]::GetFileNameWithoutExtension($Path)
    $extension = [IO.Path]::GetExtension($Path)
    $temporaryPath = Join-Path $directory ($baseName + '.tmp' + $extension)
    $backupPath = $Path + '.bak'

    try {
        [IO.File]::WriteAllText($temporaryPath, $Content, [Text.UTF8Encoding]::new($false))
        if (Test-Path -LiteralPath $Path -PathType Leaf) {
            Remove-Item -LiteralPath $backupPath -Force -ErrorAction SilentlyContinue
            [IO.File]::Replace($temporaryPath, $Path, $backupPath, $true)
            Remove-Item -LiteralPath $backupPath -Force -ErrorAction SilentlyContinue
        }
        else {
            [IO.File]::Move($temporaryPath, $Path)
        }
    }
    finally {
        if (Test-Path -LiteralPath $temporaryPath -PathType Leaf) {
            Remove-Item -LiteralPath $temporaryPath -Force
        }
    }
}

try {
    $ProjectRoot = [IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/')
    if ([string]::IsNullOrWhiteSpace($OutputPath)) {
        $OutputPath = Join-Path $ProjectRoot 'memory-viewer.html'
    }
    else {
        $OutputPath = [IO.Path]::GetFullPath($OutputPath)
    }

    $installationRoot = Split-Path -Parent $PSScriptRoot
    $templatePath = Join-Path $installationRoot 'viewer\template.html'
    if (-not (Test-Path -LiteralPath $templatePath -PathType Leaf)) {
        throw "VIEWER_TEMPLATE_NOT_FOUND: $templatePath"
    }

    $template = Read-Utf8File $templatePath
    $token = '__MEMORY_DATA_JSON__'
    if ([regex]::Matches($template, [regex]::Escape($token)).Count -ne 1) {
        throw "MEMORY_DATA_TOKEN_INVALID: $token"
    }

    $payload = Get-MemoryPayload $ProjectRoot
    $json = ConvertTo-SafeEmbeddedJson $payload
    $html = $template.Replace($token, $json)
    Write-AtomicUtf8 -Path $OutputPath -Content $html

    if ($Open) {
        Start-Process -FilePath $OutputPath
    }

    Write-Output "Memory viewer generated: $OutputPath"
    exit 0
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}
