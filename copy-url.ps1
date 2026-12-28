# Puts the online DATABASE_URL on the clipboard, ready to paste into Railway. It is never shown on the screen.
$url = [Environment]::GetEnvironmentVariable("CBLENS_ONLINE_URL", "User")
if (-not $url) { throw "Run .\go-online.ps1 first." }
Set-Clipboard $url
Write-Host "Copied. Paste it into Railway as DATABASE_URL, and nowhere else. It holds your database password."
