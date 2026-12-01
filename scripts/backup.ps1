<#
.SYNOPSIS
    Dump the database to backups\ and remove dumps older than -KeepDays.
.DESCRIPTION
    Reads DB_* settings from .env. Schedule it with Windows Task Scheduler.
    Restore with:  mysql -h HOST -u USER -p DB_NAME -e "source backups/FILE.sql"
    (create the empty database first).
#>
param(
    [string]$MysqlDump = "mysqldump",
    [int]$KeepDays = 14
)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent

$settings = @{ DB_HOST = "127.0.0.1"; DB_PORT = "3306"; DB_USER = "root"; DB_PASSWORD = ""; DB_NAME = "women_safety" }
$envFile = Join-Path $root ".env"
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile) {
        if ($line -match '^\s*(DB_[A-Z_]+)\s*=\s*(.*?)\s*$') {
            $settings[$Matches[1]] = $Matches[2].Trim('"', "'")
        }
    }
}
# Environment variables win over .env, as they do in the app.
foreach ($key in @($settings.Keys)) {
    $value = [Environment]::GetEnvironmentVariable($key)
    if ($null -ne $value) { $settings[$key] = $value }
}

$folder = Join-Path $root "backups"
New-Item -ItemType Directory -Force $folder | Out-Null
$file = Join-Path $folder ("{0}-{1:yyyyMMdd-HHmmss}.sql" -f $settings.DB_NAME, (Get-Date))

# MYSQL_PWD keeps the password off the command line.
$env:MYSQL_PWD = $settings.DB_PASSWORD
try {
    & $MysqlDump "--host=$($settings.DB_HOST)" "--port=$($settings.DB_PORT)" "--user=$($settings.DB_USER)" `
        --single-transaction --no-tablespaces --default-character-set=utf8mb4 "--result-file=$file" $settings.DB_NAME
    if ($LASTEXITCODE -ne 0) {
        Remove-Item $file -ErrorAction SilentlyContinue
        throw "mysqldump failed with exit code $LASTEXITCODE."
    }
} finally {
    Remove-Item Env:MYSQL_PWD -ErrorAction SilentlyContinue
}

Get-ChildItem $folder -Filter "*.sql" |
    Where-Object LastWriteTime -lt (Get-Date).AddDays(-$KeepDays) |
    Remove-Item
Write-Output "Backup written to $file"
