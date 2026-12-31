# Keeps your Groq key on this PC, outside the project folder, so it can never go to GitHub. Nothing you type is shown.
param([switch]$Remove)
$ErrorActionPreference = "Stop"
if ($Remove) {
    [Environment]::SetEnvironmentVariable("GROQ_API_KEY", $null, "User"); $env:GROQ_API_KEY = $null
    Write-Host "The key is gone from this PC. To make it useless everywhere, also delete it at console.groq.com."
    return
}
$secure = Read-Host "Paste your Groq API key" -AsSecureString
$key = (New-Object System.Net.NetworkCredential("", $secure)).Password.Trim()
if ($key -notmatch "^gsk_\w{20,}$") { throw "That doesn't look like a Groq key. It starts with gsk_. Nothing was saved." }
[Environment]::SetEnvironmentVariable("GROQ_API_KEY", $key, "User")
$env:GROQ_API_KEY = $key
Write-Host "Saved on this PC. Now start the app from this same window:  .\start.ps1"
