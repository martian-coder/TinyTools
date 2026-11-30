# SayTab - one-command start for Windows.
# Usage (PowerShell, in this folder):   .\start.ps1
# If scripts are blocked:              powershell -ExecutionPolicy Bypass -File .\start.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$Port = 5005

function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

function Find-Python {
    # "python" under WindowsApps is the Microsoft Store stub, not a real Python.
    if (Get-Command py -ErrorAction SilentlyContinue) { return "py" }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*\WindowsApps\*") { return $cmd.Source }
    return $null
}

# 1. Python virtual environment + packages
$env:PYTHONUTF8 = "1"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $Base = Find-Python
    if (-not $Base) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw "Python 3 not found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run start.ps1 again."
        }
        Write-Host "Python 3 not found. Installing it with winget..." -ForegroundColor Cyan
        winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
        Refresh-Path
        $Base = Find-Python
        if (-not $Base) { throw "Python install finished but Python is not on PATH. Open a new PowerShell window and run start.ps1 again." }
    }
    Write-Host "Creating Python environment..." -ForegroundColor Cyan
    if ($Base -eq "py") { & py -3 -m venv .venv } else { & $Base -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw "Could not create the Python environment (.venv)." }
}
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "Installing/updating packages..." -ForegroundColor Cyan
& $Py -m pip install -q --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed (see the messages above)." }

# 2. Settings (.env is created on first run with a random endpoint secret)
& $Py config.py | Out-Null
if (-not (& $Py config.py ANTHROPIC_API_KEY) -and -not (& $Py config.py GEMINI_API_KEY)) {
    $secure = Read-Host "Paste your Anthropic or Gemini API key (Enter to skip; simple commands still work)" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    # Piped through stdin so the key never shows up in a process command line.
    if ($key) {
        $key = $key.Trim()
        $Name = if ($key.StartsWith("sk-ant-")) { "ANTHROPIC_API_KEY" } else { "GEMINI_API_KEY" }
        $key | & $Py config.py set $Name
        Write-Host "Saved to .env as $Name" -ForegroundColor Green
    }
    Remove-Variable key
}
$Secret = & $Py config.py ENDPOINT_SECRET

# 3. Cloudflare quick tunnel (free, no account) so Alexa can reach this PC
# Uses cloudflared from PATH, else a copy in CLOUDFLARED_DIR (from .env; default
# %LOCALAPPDATA%\SayTab); installs it with winget when available, otherwise downloads
# the official release from GitHub. Set CLOUDFLARED_DIR to another drive if C: is full.
$CfDir = & $Py config.py CLOUDFLARED_DIR
if (-not $CfDir) { $CfDir = Join-Path $env:LOCALAPPDATA "SayTab" }
$LocalCloudflared = Join-Path $CfDir "cloudflared.exe"
function Find-Cloudflared {
    $c = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    if (Test-Path $LocalCloudflared) { return $LocalCloudflared }
    return $null
}
$Cloudflared = Find-Cloudflared
if (-not $Cloudflared -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "Installing cloudflared with winget..." -ForegroundColor Cyan
    winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements | Out-Null
    Refresh-Path
    $Cloudflared = Find-Cloudflared
}
if (-not $Cloudflared) {
    Write-Host "Downloading cloudflared from github.com/cloudflare/cloudflared..." -ForegroundColor Cyan
    $Arch = if ($env:PROCESSOR_ARCHITECTURE -eq "x86") { "386" } else { "amd64" }
    try {
        New-Item -ItemType Directory -Force -Path (Split-Path $LocalCloudflared) | Out-Null
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = "SilentlyContinue"  # the progress bar makes Invoke-WebRequest very slow
        Invoke-WebRequest -UseBasicParsing -OutFile $LocalCloudflared `
            -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-$Arch.exe"
        $Cloudflared = $LocalCloudflared
    } catch {
        Write-Host "Download failed: $($_.Exception.Message)" -ForegroundColor Red
        Remove-Item $LocalCloudflared -ErrorAction SilentlyContinue
    }
}
$TunnelLog = Join-Path $env:TEMP "saytab-tunnel.log"
Remove-Item $TunnelLog -ErrorAction SilentlyContinue
$Tunnel = $null
if ($Cloudflared) {
    $Tunnel = Start-Process $Cloudflared -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:$Port" `
        -RedirectStandardError $TunnelLog -WindowStyle Hidden -PassThru
} else {
    Write-Host "cloudflared is not available. Local testing still works; Alexa can't reach this PC." -ForegroundColor Red
}

$TunnelUrl = $null
for ($i = 0; $Tunnel -and $i -lt 60 -and -not $TunnelUrl; $i++) {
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
    $AutoUpdated = $false
    if (& $Py config.py LWA_REFRESH_TOKEN) {
        Write-Host "Updating the Alexa skill's endpoint..." -ForegroundColor Cyan
        & $Py alexa_api.py update-endpoint $Endpoint
        $AutoUpdated = ($LASTEXITCODE -eq 0)
    }
    if (-not $AutoUpdated) {
        Write-Host "Paste it in developer.amazon.com > your skill > Build > Endpoint > HTTPS > Default Region,"
        Write-Host "choose 'My development endpoint is a sub-domain of a domain that has a wildcard certificate', then Save."
        Write-Host "(This address changes on every start. To have it updated automatically, run once:"
        Write-Host "   .venv\Scripts\python.exe alexa_api.py login     - see README 'Automatic endpoint')"
    }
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
