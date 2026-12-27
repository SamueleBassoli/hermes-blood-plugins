# Install or update the Windows build of Blood Browser into <HERMES_HOME>\tools\blood-browser\,
# verified against the release SHA256SUMS. Used by the web_extract plugin (no WSL needed for that).
# Usage: powershell -ExecutionPolicy Bypass -File install-blood-windows.ps1 [-HermesHome <path>] [-Version v0.1.10]
param(
    [string]$HermesHome = $(if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA 'hermes' }),
    [string]$Version = ''
)
$ErrorActionPreference = 'Stop'
$repo = 'context-dot-dev/blood-browser'
if (-not $Version) { $Version = (Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest").tag_name }
$asset = 'blood-browser-windows-x64.exe'
$base = "https://github.com/$repo/releases/download/$Version"
$destDir = Join-Path $HermesHome 'tools\blood-browser'
$tmp = Join-Path $env:TEMP "blood-$Version.exe"

# -UseBasicParsing: Windows PowerShell 5 otherwise fails with a NullReferenceException.
Invoke-WebRequest -UseBasicParsing "$base/$asset" -OutFile $tmp
Invoke-WebRequest -UseBasicParsing "$base/SHA256SUMS" -OutFile "$tmp.sums"
$sums = Get-Content "$tmp.sums"; Remove-Item "$tmp.sums" -Force
$expected = ($sums | Where-Object { $_ -match " $([regex]::Escape($asset))\s*$" }) -replace '\s.*$', ''
$actual = (Get-FileHash $tmp -Algorithm SHA256).Hash.ToLower()
if (-not $expected -or $actual -ne $expected.Trim().ToLower()) {
    Remove-Item $tmp -Force
    throw "checksum mismatch for $asset ($Version)"
}
New-Item -ItemType Directory -Force $destDir | Out-Null
Move-Item -Force $tmp (Join-Path $destDir 'blood-browser.exe')
& (Join-Path $destDir 'blood-browser.exe') --version
Write-Output "installed: $destDir\blood-browser.exe"
