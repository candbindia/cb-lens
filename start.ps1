param([switch]$Reset)
$url = [Environment]::GetEnvironmentVariable("DATABASE_URL", "User")
if ($Reset -or -not $url) {
    $p = Read-Host "Database password" -AsSecureString
    $plain = (New-Object System.Net.NetworkCredential("", $p)).Password
    $url = "postgresql://postgres:" + [uri]::EscapeDataString($plain) + "@127.0.0.1:5432/postgres"
    [Environment]::SetEnvironmentVariable("DATABASE_URL", $url, "User")
}
$env:DATABASE_URL = $url
$env:AUTH_MODE = "local"
Push-Location "$PSScriptRoot\backend"
try { & .\.venv\Scripts\python -m uvicorn app.main:app --port 8000 }
finally { Pop-Location }
