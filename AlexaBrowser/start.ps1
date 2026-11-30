# Alexa Browser - one-command start for Windows.
# Usage (PowerShell, in this folder):   .\start.ps1
# If scripts are blocked:              powershell -ExecutionPolicy Bypass -File .\start.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$Port = 5005

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# 1. Python virtual environment + packages
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating Python environment..." -ForegroundColor Cyan
    if (Get-Command py -ErrorAction SilentlyContinue) { & py -3 -m venv .venv }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { & python -m venv .venv }
    else { throw "Python 3 not found. Install it with:  winget install Python.Python.3.12" }
}
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $Py -m pip install -q --disable-pip-version-check -r requirements.txt

# 2. Settings (.env is created on first run with a random endpoint secret)
& $Py config.py | Out-Null
if (-not (& $Py config.py ANTHROPIC_API_KEY)) {
    $secure = Read-Host "Paste your Anthropic API key (Enter to skip; simple commands still work)" -AsSecureString
    $key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
    if ($key) { & $Py config.py set ANTHROPIC_API_KEY $key }
}
$Secret = & $Py config.py ENDPOINT_SECRET

# 3. Cloudflare quick tunnel (free, no account) so Alexa can reach this PC
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "Installing cloudflared..." -ForegroundColor Cyan
    winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements | Out-Null
    Refresh-Path
}
$TunnelLog = Join-Path $env:TEMP "alexa-browser-tunnel.log"
Remove-Item $TunnelLog -ErrorAction SilentlyContinue
$Tunnel = Start-Process cloudflared -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:$Port" `
    -RedirectStandardError $TunnelLog -WindowStyle Hidden -PassThru

$TunnelUrl = $null
for ($i = 0; $i -lt 60 -and -not $TunnelUrl; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-Path $TunnelLog) {
        $m = Select-String -Path $TunnelLog -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1
        if ($m) { $TunnelUrl = $m.Matches[0].Value }
    }
}

Write-Host ""
if ($TunnelUrl) {
    $Endpoint = "$TunnelUrl/alexa/$Secret"
    Set-Clipboard -Value $Endpoint
    Write-Host "Alexa skill endpoint (copied to clipboard):" -ForegroundColor Green
    Write-Host "  $Endpoint" -ForegroundColor Yellow
    Write-Host "Paste it in developer.amazon.com > your skill > Build > Endpoint > HTTPS > Default Region,"
    Write-Host "choose 'My development endpoint is a sub-domain of a domain that has a wildcard certificate', then Save."
    Write-Host "(This address changes every time you run start.ps1. See README for a permanent one.)"
} else {
    Write-Host "Tunnel did not start. Log: $TunnelLog" -ForegroundColor Red
}
Write-Host ""

# 4. Run the server (Ctrl+C to stop). It opens Chrome by itself if needed.
try {
    & $Py server.py
} finally {
    if ($Tunnel -and -not $Tunnel.HasExited) { Stop-Process -Id $Tunnel.Id -Force }
}
