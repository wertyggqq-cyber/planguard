$ErrorActionPreference = "Stop"

$ReleaseAssetUrl = "https://github.com/wertyggqq-cyber/planguard/releases/latest/download/planguard-package.zip"
$InstallRoot = Join-Path $env:LOCALAPPDATA "Programs\PlanGuard"
$BinDirectory = Join-Path $InstallRoot "bin"
$VenvDirectory = Join-Path $InstallRoot "venv"
$TempDirectory = Join-Path ([IO.Path]::GetTempPath()) ("planguard-" + [guid]::NewGuid().ToString())

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Git is required for PlanGuard verification. Install Git for Windows and retry."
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

try {
    New-Item -ItemType Directory -Force -Path $InstallRoot, $BinDirectory, $TempDirectory | Out-Null
    $PackageArchive = Join-Path $TempDirectory "planguard-package.zip"

    try {
        Invoke-WebRequest -Uri $ReleaseAssetUrl -OutFile $PackageArchive
    } catch {
        throw "Could not download the latest PlanGuard release asset. Check that a GitHub Release has been published. Details: $($_.Exception.Message)"
    }

    & $PythonExecutable @PythonArguments -c "import pathlib,sys,zipfile; package=zipfile.ZipFile(sys.argv[1]); wheels=[name for name in package.namelist() if name.startswith('planguard-') and name.endswith('.whl')]; assert len(wheels)==1 and pathlib.PurePosixPath(wheels[0]).name==wheels[0], 'Expected exactly one PlanGuard wheel at the archive root'; package.extract(wheels[0],sys.argv[2])" $PackageArchive $TempDirectory
    if ($LASTEXITCODE -ne 0) { throw "Could not safely extract the PlanGuard release package." }

    $Wheels = @(Get-ChildItem -Path $TempDirectory -Filter "planguard-*.whl" -File)
    if ($Wheels.Count -ne 1) { throw "The release package must contain exactly one PlanGuard wheel." }
    $Wheel = $Wheels[0]

    & $PythonExecutable @PythonArguments -m venv $VenvDirectory
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the PlanGuard virtual environment." }

    $VenvPython = Join-Path $VenvDirectory "Scripts\python.exe"
    & $VenvPython -m pip install --upgrade $Wheel.FullName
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
        [Environment]::SetEnvironmentVariable("Path", (($PathEntries + $BinDirectory) -join ";"), "User")
    }

    if (($env:Path -split ";" | Where-Object { $_.TrimEnd("\") -ieq $BinDirectory.TrimEnd("\") }).Count -eq 0) {
        $env:Path = "$BinDirectory;$env:Path"
    }

    Write-Host ""
    Write-Host "PlanGuard installed from the latest GitHub Release."
    Write-Host "Command: planguard -help"
    Write-Host "If needed, close and reopen your terminal to refresh PATH."
}
finally {
    if (Test-Path $TempDirectory) {
        Remove-Item -Path $TempDirectory -Recurse -Force
    }
}
