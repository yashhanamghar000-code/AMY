# Creates AMY-Deployment\docker\.env for app.aamy.online from
# environments\aamy\.env.example and fills SECRET_KEY, ENCRYPTION_KEY and
# POSTGRES_PASSWORD with random values generated on this PC.
# The secrets are written only to that gitignored file; they are not printed.
# Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File AMY-Deployment\scripts\windows\make_live_env.ps1
param([switch]$Force)
$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$template = Join-Path $root "AMY-Deployment\environments\aamy\.env.example"
$target = Join-Path $root "AMY-Deployment\docker\.env"

if ((Test-Path $target) -and -not $Force) {
    Write-Host "AMY-Deployment\docker\.env already exists; keeping it (its secrets protect your data)." -ForegroundColor Yellow
    Write-Host "Use -Force only if the database is new: a new POSTGRES_PASSWORD will not open an existing database."
    exit 0
}

function New-RandomBytes([int]$count) {
    $bytes = New-Object byte[] $count
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return $bytes
}
function New-UrlSafe([int]$count) {
    return [Convert]::ToBase64String((New-RandomBytes $count)).Replace("+", "-").Replace("/", "_")
}

$values = @{
    "SECRET_KEY"        = (New-UrlSafe 48)
    "ENCRYPTION_KEY"    = (New-UrlSafe 32)       # Fernet key: url-safe base64 of 32 bytes
    "POSTGRES_PASSWORD" = (New-UrlSafe 24).TrimEnd("=")
}

$lines = Get-Content $template | ForEach-Object {
    $line = $_
    foreach ($key in $values.Keys) {
        if ($line -eq "$key=") { $line = "$key=$($values[$key])" }
    }
    $line
}
[System.IO.File]::WriteAllLines($target, $lines)
Write-Host "Created AMY-Deployment\docker\.env for https://app.aamy.online (secrets filled, not shown)." -ForegroundColor Green
