# Start the local arsenic server in --allow-tunnel mode and open a temporary Cloudflare Quick Tunnel.
# Keeps serve.py bound strictly to 127.0.0.1 while cloudflared provides a public https://*.trycloudflare.com URL.
param([int]$Port = 8000)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$py = Join-Path $here '.venv\Scripts\python.exe'
$csv = 'data\arsenic_concentrations_predictor_data.csv'

if (-not (Test-Path $py)) { Write-Host "No .venv found. Run the setup in README.md first."; exit 1 }
if (-not (Test-Path (Join-Path $here $csv))) { Write-Host "Data file $csv not found in the project folder."; exit 1 }

$cfCmd = Get-Command cloudflared -ErrorAction SilentlyContinue
$cf = if ($cfCmd) { $cfCmd.Source } elseif (Test-Path 'C:\CloudFlare\cloudflared.exe') { 'C:\CloudFlare\cloudflared.exe' } else { $null }
if (-not $cf) {
    Write-Host "cloudflared.exe not found in PATH or C:\CloudFlare\cloudflared.exe." -ForegroundColor Red
    exit 1
}

function Get-Listeners([int]$p) {
    Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique |
        ForEach-Object { Get-CimInstance Win32_Process -Filter "ProcessId=$_" }
}

function Test-OurServer($proc, [int]$p) {
    if ($proc.CommandLine -notlike '*serve.py*') { return $false }
    try {
        $s = Invoke-RestMethod "http://127.0.0.1:$p/settings" -TimeoutSec 3
        return ($null -ne $s.limits -and $null -ne $s.allowed)
    } catch { return $false }
}

function Stop-OurServer($proc, [int]$p) {
    Write-Host "Stopping the old server on port $p (PID $($proc.ProcessId))..."
    Stop-Process -Id $proc.ProcessId -Force
    foreach ($i in 1..20) {
        if (-not (Get-Listeners $p | Where-Object { $_.ProcessId -eq $proc.ProcessId })) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "The old server on port $p did not stop."
}

$chosen = $null
foreach ($p in @($Port) + (($Port + 10)..($Port + 19))) {
    $others = @()
    foreach ($proc in @(Get-Listeners $p)) {
        if (Test-OurServer $proc $p) { Stop-OurServer $proc $p } else { $others += $proc }
    }
    if ($others.Count -eq 0) { $chosen = $p; break }
    $names = ($others | ForEach-Object { "$($_.Name) (PID $($_.ProcessId))" }) -join ', '
    Write-Host "WARNING: port $p is used by another program: $names. Trying another port." -ForegroundColor Yellow
}
if (-not $chosen) { Write-Host "No free port between $Port and $($Port + 19)."; exit 1 }

Set-Location $here
$serveArgs = @('-u', (Join-Path $here 'src\serve.py'), '--csv', $csv, '--port', $chosen, '--allow-tunnel', '--no-browser')
Write-Host "Starting local server on http://127.0.0.1:$chosen (tunnel mode)..."
$srv = Start-Process -FilePath $py -ArgumentList $serveArgs -WorkingDirectory $here -NoNewWindow -PassThru

try {
    $ready = $false
    foreach ($i in 1..30) {
        if ($srv.HasExited) { throw "serve.py exited early with code $($srv.ExitCode)." }
        try {
            $null = Invoke-RestMethod "http://127.0.0.1:$chosen/status" -TimeoutSec 1
            $ready = $true
            break
        } catch { Start-Sleep -Milliseconds 300 }
    }
    if (-not $ready) { throw "Timed out waiting for serve.py on port $chosen." }

    Write-Host ""
    Write-Host "Opening Cloudflare Quick Tunnel (copy the https://*.trycloudflare.com link below; press Ctrl+C to stop)..." -ForegroundColor Cyan
    & $cf tunnel --url "http://127.0.0.1:$chosen"
} finally {
    if ($srv -and -not $srv.HasExited) {
        Write-Host "Stopping local server (PID $($srv.Id))..."
        Stop-Process -Id $srv.Id -Force -ErrorAction SilentlyContinue
    }
}
