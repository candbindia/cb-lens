# Saves a copy of the online database on this PC. Run it once a week: Supabase's free plan keeps no backups.
param([string]$To = "D:\CB\cb-lens-backups")
$ErrorActionPreference = "Stop"
$bin = Get-Item "C:\Program Files\PostgreSQL\*\bin" -ErrorAction SilentlyContinue | Sort-Object { [int]($_.Parent.Name -replace "\D", "") } | Select-Object -Last 1
if ($bin) { $env:PATH = "$($bin.FullName);$env:PATH" }
$url = [Environment]::GetEnvironmentVariable("CBLENS_ONLINE_URL", "User")
if (-not $url) { $url = $env:CBLENS_ONLINE_URL }
if (-not $url) { throw "Run .\go-online.ps1 first." }
New-Item -ItemType Directory -Force $To | Out-Null
$file = Join-Path $To ("cb-lens-{0:yyyy-MM-dd-HHmm}.dump" -f (Get-Date))
& pg_dump -d $url -n cbci -Fc --no-owner --no-privileges -f $file
if ($LASTEXITCODE) { Remove-Item $file -ErrorAction SilentlyContinue; throw "The backup failed. Nothing was saved." }
Write-Host ("Saved {0} ({1:N0} MB). It holds company contacts, so keep it private." -f $file, ((Get-Item $file).Length / 1MB))
