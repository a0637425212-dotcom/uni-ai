# UNI.AI Community Preview - Windows helper behind setup.bat, start.bat, stop.bat and friends.
#
#   uni.ps1 setup [-NonInteractive]   check prerequisites, install, create the local database, build
#   uni.ps1 start [-NoBrowser]        start the API and the dashboard in the background (no extra windows)
#   uni.ps1 stop                      stop what start launched
#   uni.ps1 status                    what is running and how the engine is configured
#   uni.ps1 configure-ai              local engine, or your own NVIDIA / Anthropic key
#   uni.ps1 reset-password            new password for an account on this computer
#
# Everything listens on 127.0.0.1 only. Logs go to logs\. This file is ASCII on purpose (Windows PowerShell 5.1
# reads scripts without a BOM in the system code page).

param(
    [Parameter(Position = 0)]
    [ValidateSet("setup", "start", "stop", "status", "configure-ai", "reset-password")]
    [string]$Command = "status",
    [switch]$NonInteractive,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$PSDefaultParameterValues["Out-File:Encoding"] = "utf8"   # logs (and >> redirection) in UTF-8, not UTF-16
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Api = Join-Path $Root "apps\api"
$Dashboard = Join-Path $Root "apps\dashboard"
$Logs = Join-Path $Root "logs"
$RunDir = Join-Path $Root ".run"
$PidFile = Join-Path $RunDir "uni-processes.json"
$ApiPort = if ($env:UNI_API_PORT) { [int]$env:UNI_API_PORT } else { 8000 }
$DashPort = if ($env:UNI_DASHBOARD_PORT) { [int]$env:UNI_DASHBOARD_PORT } else { 3001 }
$ApiPython = Join-Path $Api ".venv\Scripts\python.exe"
$NextBin = Join-Path $Root "node_modules\next\dist\bin\next"
$ExtensionDir = Join-Path $Root "extension"
$DashboardUrl = "http://localhost:$DashPort"
$NodeMin = [version]"20.19.0"

New-Item -ItemType Directory -Force $Logs | Out-Null

function Write-Step([string]$Text) { Write-Host ""; Write-Host "==> $Text" -ForegroundColor DarkYellow }
function Write-Ok([string]$Text) { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "    $Text" }
function Write-Problem([string]$Text) { Write-Host "    !!  $Text" -ForegroundColor Red }

function Stop-WithMessage([string]$Text, [string]$Log) {
    Write-Problem $Text
    if ($Log -and (Test-Path $Log)) {
        Write-Host ""
        Write-Host "    Last lines of $Log :" -ForegroundColor DarkGray
        Get-Content $Log -Tail 15 | ForEach-Object { Write-Host "      $_" -ForegroundColor DarkGray }
    }
    Write-Host ""
    Write-Host "    Help: docs\troubleshooting.md" -ForegroundColor DarkGray
    exit 1
}

# Run a native command, send its output to a log, fail with a friendly message.
function Invoke-Logged([string]$What, [string]$Log, [string]$WorkDir, [string]$Exe, [string[]]$Arguments) {
    Write-Info "$What ..."
    Push-Location $WorkDir
    try {
        $previous = $ErrorActionPreference
        $ErrorActionPreference = "Continue"   # native tools write progress to stderr
        & $Exe @Arguments *>> $Log
        $code = $LASTEXITCODE
        $ErrorActionPreference = $previous
    } finally {
        Pop-Location
    }
    if ($code -ne 0) { Stop-WithMessage "$What failed (exit code $code)." $Log }
    Write-Ok $What
}

function Get-CommandPath([string]$Name) {
    $c = Get-Command $Name -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    return $null
}

function Test-Prerequisites {
    Write-Step "Checking prerequisites"
    $node = Get-CommandPath "node"
    if (-not $node) {
        Stop-WithMessage "Node.js was not found. Install Node.js 20.19 or newer (the LTS version) from https://nodejs.org, then run setup.bat again."
    }
    $raw = (& node --version).Trim().TrimStart("v")
    $nodeVersion = [version]($raw -replace "[^0-9.].*$", "")
    if ($nodeVersion -lt $NodeMin) {
        Stop-WithMessage "Node.js $raw is too old. UNI.AI needs $NodeMin or newer: install the LTS version from https://nodejs.org."
    }
    Write-Ok "Node.js $raw"
    if (-not (Get-CommandPath "npm")) { Stop-WithMessage "npm was not found. It comes with Node.js: reinstall Node.js from https://nodejs.org." }
    Write-Ok "npm $((& npm --version).Trim())"
    if (-not (Get-CommandPath "uv")) {
        Write-Problem "uv (the Python package manager UNI.AI uses) was not found."
        Write-Info "Install it with ONE of these, then open a new window and run setup.bat again:"
        Write-Info "  winget install --id=astral-sh.uv -e"
        Write-Info "  or see https://docs.astral.sh/uv/getting-started/installation/"
        Write-Info "uv downloads the right Python (3.12) by itself: you don't need to install Python."
        exit 1
    }
    Write-Ok "$((& uv --version).Trim())"
    try {
        $free = (Get-PSDrive -Name ($Root.Substring(0, 1)) -ErrorAction Stop).Free
        if ($free -lt 3GB) { Write-Problem ("Only {0:N1} GB free on this drive. Setup needs about 3 GB." -f ($free / 1GB)) }
    } catch { }
}

function Set-EnvLine([string]$File, [string]$Key, [string]$Value) {
    $lines = @()
    if (Test-Path $File) { $lines = @(Get-Content $File) }
    $found = $false
    $out = foreach ($l in $lines) {
        if ($l -match "^\s*$([regex]::Escape($Key))=") { $found = $true; "$Key=$Value" } else { $l }
    }
    if (-not $found) { $out = @($out) + "$Key=$Value" }
    [System.IO.File]::WriteAllLines($File, [string[]]$out)
}

function Invoke-Setup {
    $log = Join-Path $Logs "setup.log"
    "UNI.AI setup $(Get-Date -Format s)" | Out-File $log -Encoding utf8
    Write-Host ""
    Write-Host "UNI.AI Community Preview - setup" -ForegroundColor White
    Write-Host "Everything stays in this folder and runs on this computer only." -ForegroundColor DarkGray
    Test-Prerequisites

    if (Test-Path $PidFile) {
        Stop-WithMessage "UNI.AI is running. Run stop.bat first, then setup.bat again."
    }

    Write-Step "Installing JavaScript packages (first run: a few minutes)"
    Invoke-Logged "npm ci" $log $Root "npm" @("ci", "--no-audit", "--no-fund", "--loglevel=error")

    Write-Step "Installing the Python API"
    # --compile-bytecode: compile now, so the first start doesn't spend 20+ seconds doing it (measured).
    Invoke-Logged "uv sync" $log $Api "uv" @("sync", "--frozen", "--no-dev", "--compile-bytecode")

    Write-Step "Creating settings and secrets"
    Invoke-Logged "Local settings (apps\api\.env, secrets in Windows Credential Manager)" $log $Api "uv" @("run", "--no-sync", "python", "-m", "app.cli", "init")

    Write-Step "Creating the local database"
    Invoke-Logged "Database migrations (apps\api\uni.db)" $log $Api "uv" @("run", "--no-sync", "alembic", "upgrade", "head")

    Invoke-Logged "API check (loads the engine and the 25 skills once)" $log $Api "uv" @("run", "--no-sync", "python", "-c", "import app.main")

    Write-Step "Building the dashboard and the extension"
    $dashEnv = Join-Path $Dashboard ".env.local"
    Set-EnvLine $dashEnv "UNI_API_URL" "http://127.0.0.1:$ApiPort"
    Set-EnvLine $dashEnv "UNI_APP_URL" $DashboardUrl
    Set-EnvLine $dashEnv "NEXT_PUBLIC_UNI_LOCAL" "1"
    Invoke-Logged "Extension build" $log $Root "npm" @("run", "build", "-w", "@uni/extension")
    Invoke-Logged "Dashboard build" $log $Root "npm" @("run", "build", "-w", "@uni/dashboard")
    if (Test-Path $ExtensionDir) { Remove-Item -Recurse -Force $ExtensionDir }
    Copy-Item -Recurse (Join-Path $Root "apps\extension\dist") $ExtensionDir
    Get-ChildItem $ExtensionDir -Recurse -Filter "*.map" | Remove-Item -Force
    Write-Ok "Extension ready to load: $ExtensionDir"

    if (-not $NonInteractive) {
        Write-Step "AI engine"
        Write-Info "UNI.AI works now with its local engine: no key, no account, nothing leaves this computer."
        Write-Info "You can also use your own NVIDIA (free developer access) or Anthropic (paid) key."
        $answer = Read-Host "    Add a key now? [y/N]"
        if ($answer -match "^(y|yes)$") { Invoke-ConfigureAi }
        else { Write-Info "Kept the local engine. Change it later with configure-ai.bat." }
    }

    Write-Host ""
    Write-Host "Setup finished." -ForegroundColor Green
    Write-Host "  1. Double-click start.bat. Your browser opens the UNI.AI dashboard: create an account."
    Write-Host "  2. In Chrome, open chrome://extensions, turn on Developer mode, click Load unpacked"
    Write-Host "     and choose the folder: $ExtensionDir"
    Write-Host "  3. In the dashboard, open Devices, create a pairing code and enter it in the extension."
    Write-Host "  Full guide: docs\install.md"
}

function Get-RunningRecord {
    if (-not (Test-Path $PidFile)) { return @() }
    $parsed = Get-Content $PidFile -Raw | ConvertFrom-Json   # assign first: PS 5.1 emits a JSON array as one item
    $alive = @()
    foreach ($r in $parsed) {
        $p = Get-Process -Id $r.pid -ErrorAction SilentlyContinue
        # Same PID and same start time: it is still the process start.bat launched, not a reused PID.
        if ($p -and $p.StartTime.ToString("o") -eq $r.started) { $alive += $r }
    }
    return ,$alive
}

function Get-PortOwner([int]$Port) {
    $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $c) { return $null }
    $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
    if ($p) { return "$($p.ProcessName) (PID $($p.Id))" }
    return "PID $($c.OwningProcess)"
}

function Wait-Url([string]$Url, [int]$Seconds, $Process) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) { return $false }
        try {
            $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($r.StatusCode -lt 500) { return $true }
        } catch [System.Net.WebException] {
            if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -lt 500) { return $true }
        } catch { }
        Start-Sleep -Milliseconds 700
    }
    return $false
}

# Start a service fully detached from this window: created by Windows' process service (WMI), it shares no console
# and no handle with start.bat, so closing the window (or piping start.bat's output) never stops or blocks it.
# A WMI-created process gets the user's saved environment, not this script's, so variables go on the command line.
function Start-Detached([string]$Name, [string]$Exe, [string[]]$Arguments, [string]$WorkDir, [hashtable]$Vars) {
    $out = Join-Path $Logs "$Name.log"
    $err = Join-Path $Logs "$Name.err.log"
    $sets = ""
    if ($Vars) { foreach ($k in $Vars.Keys) { $sets += "set `"$k=$($Vars[$k])`"&& " } }
    $argText = ($Arguments | ForEach-Object { if ($_ -match "\s") { "`"$_`"" } else { $_ } }) -join " "
    $line = "cmd.exe /d /s /c `"$sets`"$Exe`" $argText > `"$out`" 2> `"$err`"`""
    $startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = $line; CurrentDirectory = $WorkDir; ProcessStartupInformation = $startup
    }
    if ($r.ReturnValue -ne 0) { Stop-WithMessage "Windows could not start the $Name (error $($r.ReturnValue))." }
    return Get-Process -Id $r.ProcessId
}

function Invoke-Start {
    Write-Host ""
    Write-Host "UNI.AI Community Preview - start" -ForegroundColor White
    $missing = @()
    if (-not (Test-Path $ApiPython)) { $missing += "the Python API" }
    if (-not (Test-Path (Join-Path $Api ".env"))) { $missing += "apps\api\.env" }
    if (-not (Test-Path $NextBin)) { $missing += "the JavaScript packages" }
    if (-not (Test-Path (Join-Path $Dashboard ".next\BUILD_ID"))) { $missing += "the dashboard build" }
    if ($missing.Count -gt 0) { Stop-WithMessage ("Setup hasn't finished (missing: " + ($missing -join ", ") + "). Run setup.bat first.") }

    if ((Get-RunningRecord).Count -gt 0) {
        Write-Ok "UNI.AI is already running: $DashboardUrl"
        if (-not $NoBrowser) { Start-Process $DashboardUrl }
        return
    }
    foreach ($port in @($ApiPort, $DashPort)) {
        $owner = Get-PortOwner $port
        if ($owner) { Stop-WithMessage "Port $port is already used by $owner. Close that program (or run stop.bat), then start.bat again." }
    }

    Write-Step "Starting the UNI API on 127.0.0.1:$ApiPort"
    $apiProc = Start-Detached "api" $ApiPython @("-m", "app.serve") $Api @{ UNI_HOST = "127.0.0.1"; UNI_PORT = "$ApiPort" }
    Write-Info "The first start after setup or an update can take up to a minute."
    if (-not (Wait-Url "http://127.0.0.1:$ApiPort/health" 120 $apiProc)) {
        if (-not $apiProc.HasExited) { & taskkill.exe /PID $apiProc.Id /T /F *> $null }
        Stop-WithMessage "The API did not start." (Join-Path $Logs "api.err.log")
    }
    Write-Ok "API ready"

    Write-Step "Starting the dashboard on 127.0.0.1:$DashPort"
    $dashProc = Start-Detached "dashboard" (Get-CommandPath "node") @($NextBin, "start", "-H", "127.0.0.1", "-p", "$DashPort") $Dashboard $null
    $records = @(
        @{ name = "api"; pid = $apiProc.Id; started = (Get-Process -Id $apiProc.Id).StartTime.ToString("o") },
        @{ name = "dashboard"; pid = $dashProc.Id; started = (Get-Process -Id $dashProc.Id).StartTime.ToString("o") }
    )
    New-Item -ItemType Directory -Force $RunDir | Out-Null
    ConvertTo-Json @($records) | Out-File $PidFile -Encoding utf8
    if (-not (Wait-Url "http://127.0.0.1:$DashPort/login" 90 $dashProc)) {
        Invoke-Stop -Quiet
        Stop-WithMessage "The dashboard did not start." (Join-Path $Logs "dashboard.err.log")
    }
    Write-Ok "Dashboard ready"

    try {
        $health = Invoke-RestMethod "http://127.0.0.1:$ApiPort/health" -TimeoutSec 5
        $engine = $health.engine.provider
        if ($engine -eq "local") { $engineText = "local engine (no AI provider, nothing leaves this computer)" }
        else { $engineText = "$engine with your key (configured: $($health.engine.configured)), local engine as fallback" }
        Write-Info "Engine: $engineText"
        Write-Info "Skills: $($health.skills)"
    } catch { }

    Write-Host ""
    Write-Host "UNI.AI is running." -ForegroundColor Green
    Write-Host "  Dashboard:  $DashboardUrl"
    Write-Host "  Extension:  load the folder $ExtensionDir in chrome://extensions (once)"
    Write-Host "  Logs:       $Logs"
    Write-Host "  Stop it with stop.bat. Closing this window does not stop UNI.AI."
    if (-not $NoBrowser) { Start-Process $DashboardUrl }
}

function Invoke-Stop([switch]$Quiet) {
    if (-not $Quiet) { Write-Host ""; Write-Host "UNI.AI Community Preview - stop" -ForegroundColor White }
    $records = Get-RunningRecord
    if ($records.Count -eq 0) {
        if (Test-Path $PidFile) { Remove-Item $PidFile -Force }
        if (-not $Quiet) { Write-Ok "UNI.AI is not running." }
        foreach ($port in @($ApiPort, $DashPort)) {
            $owner = Get-PortOwner $port
            if ($owner -and -not $Quiet) { Write-Info "Port $port is used by $owner, which start.bat did not launch: left alone." }
        }
        return
    }
    foreach ($r in $records) {
        # /T stops the process tree (the dashboard's Node workers too). SQLite commits each write, so the
        # database stays consistent; a request in flight at that moment is lost.
        & taskkill.exe /PID $r.pid /T /F *> $null
        if (-not $Quiet) { Write-Ok "Stopped $($r.name) (PID $($r.pid))" }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

function Invoke-Status {
    Write-Host ""
    Write-Host "UNI.AI Community Preview - status" -ForegroundColor White
    $records = Get-RunningRecord
    if ($records.Count -gt 0) {
        foreach ($r in $records) { Write-Ok "$($r.name) running (PID $($r.pid))" }
        Write-Info "Dashboard: $DashboardUrl"
    } else {
        Write-Info "Not running. Start it with start.bat."
    }
    if (Test-Path $ApiPython) {
        Push-Location $Api
        try { & uv run --no-sync python -m app.cli status } finally { Pop-Location }
    } else {
        Write-Info "Not set up yet: run setup.bat."
    }
}

function Invoke-ConfigureAi {
    if (-not (Test-Path $ApiPython)) { Stop-WithMessage "Run setup.bat first." }
    Push-Location $Api
    try { & uv run --no-sync python -m app.cli configure-ai } finally { Pop-Location }
    if ((Get-RunningRecord).Count -gt 0) {
        Write-Info "UNI.AI is running: restart it (stop.bat, then start.bat) to use the new engine."
    }
}

function Invoke-ResetPassword {
    if (-not (Test-Path $ApiPython)) { Stop-WithMessage "Run setup.bat first." }
    Push-Location $Api
    try { & uv run --no-sync python -m app.cli reset-password } finally { Pop-Location }
}

switch ($Command) {
    "setup" { Invoke-Setup }
    "start" { Invoke-Start }
    "stop" { Invoke-Stop }
    "status" { Invoke-Status }
    "configure-ai" { Invoke-ConfigureAi }
    "reset-password" { Invoke-ResetPassword }
}
exit 0
