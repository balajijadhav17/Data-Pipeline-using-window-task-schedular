param(
    [string]$TaskName = "SanjeevKapoorDailyPipelinePython",
    [string]$RunTime = "10:00",
    [string]$PythonExe = "py",
    [int]$StartPage = 1,
    [int]$MaxPages = 20,
    [double]$DelaySec = 0.9
)

$ErrorActionPreference = "Stop"

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$scriptPath = Join-Path $projectDir "scripts\scrape_sanjeev.py"
$runnerPath = Join-Path $projectDir "run_daily_scrape_python.cmd"

if (-not (Test-Path $scriptPath)) {
    throw "Python scraper script not found: $scriptPath"
}

$runnerBody = @(
    "@echo off",
    "cd /d `"$projectDir`"",
    "$PythonExe `"$scriptPath`" --start-page $StartPage --max-pages $MaxPages --delay-sec $DelaySec"
) -join "`r`n"

Set-Content -LiteralPath $runnerPath -Value $runnerBody -Encoding ASCII

$taskCommand = "`"$runnerPath`""
$argsList = @(
    "/Create",
    "/F",
    "/TN", $TaskName,
    "/SC", "DAILY",
    "/ST", $RunTime,
    "/TR", $taskCommand
)

& schtasks.exe @argsList | Out-Host

Write-Host ""
Write-Host "Task created/updated successfully."
Write-Host "Task Name : $TaskName"
Write-Host "Run Time  : $RunTime (uses your Windows local timezone)"
Write-Host "Runner    : $runnerPath"
Write-Host "Python    : $PythonExe"
Write-Host ""
Write-Host "Important: Install Python + dependencies first:"
Write-Host "  $PythonExe -m pip install requests beautifulsoup4"
Write-Host ""
Write-Host "If your PC timezone is IST, it will run at 10:00 AM India time."
