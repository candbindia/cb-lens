# Copies the C&B Lens tables from this PC to your online database. Your local copy is only read, never changed.
param([switch]$Replace)
$ErrorActionPreference = "Stop"
$bin = Get-Item "C:\Program Files\PostgreSQL\*\bin" -ErrorAction SilentlyContinue | Sort-Object { [int]($_.Parent.Name -replace "\D", "") } | Select-Object -Last 1
if ($bin) { $env:PATH = "$($bin.FullName);$env:PATH" }
foreach ($t in "pg_dump", "pg_restore", "psql") { if (-not (Get-Command $t -ErrorAction SilentlyContinue)) { throw "$t was not found. Is PostgreSQL installed on this PC?" } }

$local = [Environment]::GetEnvironmentVariable("DATABASE_URL", "User")
if (-not $local) { $local = $env:DATABASE_URL }
if (-not $local) { throw "Run .\start.ps1 once first, so the local database is known." }

Write-Host "In Supabase: Connect > Session pooler. Copy the whole line. Leave [YOUR-PASSWORD] in it as it is."
$line = (Read-Host "Session pooler line").Trim().Trim('"')
if ($line -notmatch "^postgres(ql)?://[^:]+:\[?[A-Z-]*\]?@[^/]+:\d+/\w+") { throw "That doesn't look like the Session pooler line. It starts with postgresql:// and still has [YOUR-PASSWORD] in it." }
$secure = Read-Host "Supabase database password" -AsSecureString
$word = [uri]::EscapeDataString((New-Object System.Net.NetworkCredential("", $secure)).Password)
$online = ($line -replace "(^postgres(ql)?://[^:]+:)[^@]*@", "`${1}$word@") -replace "\?.*$", ""
if ($online -notmatch "@(127\.0\.0\.1|localhost)[:/]") { $online += "?sslmode=require" }

function Ask($url, $sql) { $r = & psql -d $url -qtAX -v ON_ERROR_STOP=1 -c $sql; if ($LASTEXITCODE) { throw "The database did not answer. Check the line and the password." }; "$r".Trim() }
Write-Host "Checking both databases..."
$counts = "select (select count(*) from cbci.company) || ' companies, ' || (select count(*) from cbci.codissia) || ' in the pipeline, ' || (select count(*) from cbci.ipo_listing) || ' listed IPOs, ' || (select count(*) from cbci.app_user) || ' people'"
$here = Ask $local $counts
Write-Host "On this PC: $here"
if ((Ask $online "select count(*) from pg_namespace where nspname='cbci'") -ne "0") {
    if (-not $Replace) { throw "The online database already has C&B Lens data. Nothing was changed. To replace ALL of it with the copy on this PC, run: .\go-online.ps1 -Replace" }
    Write-Host "Online now: $(Ask $online $counts)"
    if ((Read-Host "This deletes the online data, with every edit made there. Type REPLACE to go on") -cne "REPLACE") { throw "Stopped. Nothing was changed." }
}
$file = Join-Path ([IO.Path]::GetTempPath()) "cblens-copy.dump"
try {
    Write-Host "Copying. This can take a few minutes..."
    & pg_dump -d $local -n cbci -Fc --no-owner --no-privileges -f $file
    if ($LASTEXITCODE) { throw "The local copy could not be made. Nothing was changed online." }
    # all or nothing: if anything fails, the online database stays as it was
    $clean = if ($Replace) { @("--clean", "--if-exists") } else { @() }
    & pg_restore --no-owner --no-privileges --single-transaction --exit-on-error @clean -d $online $file
    if ($LASTEXITCODE) { throw "The copy did not finish. The online database was left as it was." }
} finally { Remove-Item $file -ErrorAction SilentlyContinue }
# online, passwords live with Supabase
Ask $online "update cbci.app_user set password_hash = null" | Out-Null
$there = Ask $online $counts
Write-Host "Online:     $there"
if ($there -ne $here) { throw "The counts differ. Tell Claude what the two lines say before you use it." }
[Environment]::SetEnvironmentVariable("CBLENS_ONLINE_URL", $online, "User")
Write-Host "Done. Both match. For Railway, run:  .\copy-url.ps1"
