# Start (or restart) the arsenic report server. Run through start_server.bat (double-click).
#
#   1. If this app's serve.py is already on the port, stop it (restart).
#   2. If another program uses the port (e.g. EZQueue's php on 8000), warn and use a free port instead.
#   3. Start serve.py with the project's .venv and open the browser.
#
# "This app" means: the process listening on the port has serve.py in its command line AND answers
# GET /settings with this app's keys. Anything else is never stopped.
param([int]$Port = 8000, [switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$py = Join-Path $here '.venv\Scripts\python.exe'
$csv = 'data\arsenic_concentrations_predictor_data.csv'

if (-not (Test-Path $py)) { Write-Host "No .venv found. Run the setup in README.md first."; exit 1 }
if (-not (Test-Path (Join-Path $here $csv))) { Write-Host "Data file $csv not found in the project folder."; exit 1 }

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
    foreach ($i in 1..20) {  # wait up to 10 s for the port to be released
        if (-not (Get-Listeners $p | Where-Object { $_.ProcessId -eq $proc.ProcessId })) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "The old server on port $p did not stop."
}

# Try the requested port, then 10 spare ones (8010-8019 for 8000).
$chosen = $null
foreach ($p in @($Port) + (($Port + 10)..($Port + 19))) {
    $others = @()
    foreach ($proc in @(Get-Listeners $p)) {
        if (Test-OurServer $proc $p) { Stop-OurServer $proc $p } else { $others += $proc }
    }
    if ($others.Count -eq 0) { $chosen = $p; break }
    $names = ($others | ForEach-Object { "$($_.Name) (PID $($_.ProcessId))" }) -join ', '
    Write-Host "WARNING: port $p is used by another program: $names. Not touching it; trying another port." -ForegroundColor Yellow
}
if (-not $chosen) { Write-Host "No free port between $Port and $($Port + 19)."; exit 1 }

Write-Host "Starting the report server on http://localhost:$chosen  (close this window or press Ctrl+C to stop)"
$serveArgs = @('-u', (Join-Path $here 'src\serve.py'), '--csv', $csv, '--port', $chosen)
if ($NoBrowser) { $serveArgs += '--no-browser' }
Set-Location $here
& $py @serveArgs
exit $LASTEXITCODE
