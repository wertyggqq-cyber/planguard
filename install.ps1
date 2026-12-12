$ErrorActionPreference = "Stop"

$RepositoryUrl = "https://github.com/wertyggqq-cyber/planguard.git"
$InstallRoot = Join-Path $env:LOCALAPPDATA "Programs\PlanGuard"
$BinDirectory = Join-Path $InstallRoot "bin"
$VenvDirectory = Join-Path $InstallRoot "venv"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git is required. Install Git for Windows and run this installer again."
}

$PythonCommand = Get-Command py -ErrorAction SilentlyContinue
if ($PythonCommand) {
    $PythonExecutable = $PythonCommand.Source
    $PythonArguments = @("-3")
} else {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        throw "Python 3.10 or newer was not found. Install Python and enable the PATH option."
    }
    $PythonExecutable = $PythonCommand.Source
    $PythonArguments = @()
}

$VersionOutput = & $PythonExecutable @PythonArguments --version 2>&1
if ($VersionOutput -notmatch "Python\s+(\d+)\.(\d+)") {
    throw "Could not determine the Python version: $VersionOutput"
}
$Major = [int]$Matches[1]
$Minor = [int]$Matches[2]
if (($Major -lt 3) -or (($Major -eq 3) -and ($Minor -lt 10))) {
    throw "PlanGuard requires Python 3.10 or newer. Detected: $VersionOutput"
}

New-Item -ItemType Directory -Force -Path $InstallRoot, $BinDirectory | Out-Null
& $PythonExecutable @PythonArguments -m venv $VenvDirectory
if ($LASTEXITCODE -ne 0) { throw "Failed to create the PlanGuard virtual environment." }

$VenvPython = Join-Path $VenvDirectory "Scripts\python.exe"
& $VenvPython -m pip install --upgrade "git+$RepositoryUrl"
if ($LASTEXITCODE -ne 0) { throw "PlanGuard installation failed." }

$ShimPath = Join-Path $BinDirectory "planguard.cmd"
$EntryPoint = Join-Path $VenvDirectory "Scripts\planguard.exe"
$ShimContent = "@echo off" + [Environment]::NewLine + '"' + $EntryPoint + '" %*' + [Environment]::NewLine
[IO.File]::WriteAllText($ShimPath, $ShimContent, [Text.Encoding]::ASCII)

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
$PathEntries = @()
if ($UserPath) {
    $PathEntries = $UserPath -split ";" | Where-Object { $_ }
}
if (-not ($PathEntries | Where-Object { $_.TrimEnd("\") -ieq $BinDirectory.TrimEnd("\") })) {
    $NewUserPath = (($PathEntries + $BinDirectory) -join ";")
    [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
}

if (($env:Path -split ";" | Where-Object { $_.TrimEnd("\") -ieq $BinDirectory.TrimEnd("\") }).Count -eq 0) {
    $env:Path = "$BinDirectory;$env:Path"
}

Write-Host ""
Write-Host "PlanGuard installed successfully."
Write-Host "Command: planguard -help"
Write-Host "If the command is not found in another terminal, close and reopen that terminal."
