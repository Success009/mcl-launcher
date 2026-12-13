# Universal MCL Launcher Installer & Updater for Windows
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "   MCL Launcher - Universal Windows Setup         " -ForegroundColor Yellow
Write-Host "==================================================" -ForegroundColor Cyan

function Write-Log($msg, $color="Cyan") {
    $timestamp = Get-Date -Format "HH:mm:ss"
    Write-Host "[$timestamp] $msg" -ForegroundColor $color
}

# 1. Target Directory (%LOCALAPPDATA%\mcl-launcher)
$TargetDir = Join-Path $env:LOCALAPPDATA "mcl-launcher"
$IsUpdate = Test-Path $TargetDir

if ($IsUpdate) {
    Write-Log "[UPDATE] Existing installation detected. Updating launcher files..." "Yellow"
} else {
    Write-Log "[INSTALL] Fresh installation starting..." "Yellow"
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

# 2. Check if local files exist
$HasLocalFiles = $false
$LocalSource = ""

try {
    if ($MyInvocation) {
        if ($MyInvocation.MyCommand) {
            if ($MyInvocation.MyCommand.Path) {
                $PotentialDir = Split-Path -Parent $MyInvocation.MyCommand.Path
                if ($PotentialDir) {
                    if (Test-Path (Join-Path $PotentialDir "mcl_launcher")) {
                        $HasLocalFiles = $true
                        $LocalSource = $PotentialDir
                    }
                }
            }
        }
    }
} catch {
    $HasLocalFiles = $false
}

if ($HasLocalFiles) {
    if ($LocalSource -ne $TargetDir) {
        Write-Log "Installing from local files ($LocalSource)..." "Cyan"
        if (Test-Path "$TargetDir\mcl_launcher") {
            Remove-Item -Path "$TargetDir\mcl_launcher" -Recurse -Force -ErrorAction SilentlyContinue
        }
        Copy-Item -Path "$LocalSource\mcl_launcher" -Destination "$TargetDir\mcl_launcher" -Recurse -Force
        if (Test-Path "$LocalSource\python-embed") {
            if (-not (Test-Path "$TargetDir\python-embed")) {
                Copy-Item -Path "$LocalSource\python-embed" -Destination "$TargetDir\python-embed" -Recurse -Force
            }
        }
        Copy-Item -Path "$LocalSource\mcl.bat" -Destination "$TargetDir\mcl.bat" -Force -ErrorAction SilentlyContinue
        Copy-Item -Path "$LocalSource\mcl_run.py" -Destination "$TargetDir\mcl_run.py" -Force
    }
} else {
    Write-Log "Downloading latest launcher package from GitHub..." "Cyan"
    $TempZip = Join-Path $env:TEMP "mcl-windows.zip"
    $TempExtract = Join-Path $env:TEMP "mcl-extract-$([guid]::NewGuid().ToString().Substring(0,8))"

    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri "https://github.com/Success009/mcl-launcher/archive/refs/heads/main.zip" -OutFile $TempZip -UseBasicParsing

    Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force
    $ExtractedRoot = (Get-ChildItem -Path $TempExtract -Directory)[0].FullName

    # Clean stale launcher files before updating
    if (Test-Path "$TargetDir\mcl_launcher") {
        Remove-Item -Path "$TargetDir\mcl_launcher" -Recurse -Force -ErrorAction SilentlyContinue
    }

    Copy-Item -Path "$ExtractedRoot\mcl_launcher" -Destination "$TargetDir\mcl_launcher" -Recurse -Force
    if (Test-Path "$ExtractedRoot\python-embed") {
        if (-not (Test-Path "$TargetDir\python-embed")) {
            Copy-Item -Path "$ExtractedRoot\python-embed" -Destination "$TargetDir\python-embed" -Recurse -Force
        }
    }
    Copy-Item -Path "$ExtractedRoot\mcl.bat" -Destination "$TargetDir\mcl.bat" -Force -ErrorAction SilentlyContinue
    Copy-Item -Path "$ExtractedRoot\mcl_run.py" -Destination "$TargetDir\mcl_run.py" -Force

    # Cleanup temporary files
    Remove-Item -Path $TempZip -Force -ErrorAction SilentlyContinue
    Remove-Item -Path $TempExtract -Recurse -Force -ErrorAction SilentlyContinue
}

# 3. Add to Global User PATH (if not present)
try {
    $UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($UserPath -notlike "*$TargetDir*") {
        Write-Log "Adding launcher to global User PATH..." "Cyan"
        $NewUserPath = if ([string]::IsNullOrWhiteSpace($UserPath)) { $TargetDir } else { "$UserPath;$TargetDir" }
        [Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
        $env:Path = "$env:Path;$TargetDir"
    }
} catch {
    Write-Log "Note: Could not automatically update PATH environment variable." "Yellow"
}

# 4. Create Desktop Shortcut
try {
    $WshShell = New-Object -ComObject WScript.Shell
    $DesktopPath = [System.Environment]::GetFolderPath("Desktop")
    $ShortcutPath = Join-Path $DesktopPath "Minecraft Launcher.lnk"
    $TargetBat = Join-Path $TargetDir "mcl.bat"

    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $TargetBat
    $Shortcut.WorkingDirectory = $TargetDir
    $Shortcut.Description = "Minecraft CLI Launcher for Windows"
    $Shortcut.IconLocation = "%SystemRoot%\System32\shell32.dll, 13"
    $Shortcut.Save()
    Write-Log "[SUCCESS] Created Desktop Shortcut: 'Minecraft Launcher'" "Green"
} catch {
    Write-Log "Note: Desktop shortcut creation skipped." "Yellow"
}

Write-Host "==================================================" -ForegroundColor Cyan
if ($IsUpdate) {
    Write-Host "   UPDATE COMPLETE - TYPE 'mcl' ANYWHERE!          " -ForegroundColor Green
} else {
    Write-Host "   INSTALLATION COMPLETE - TYPE 'mcl' ANYWHERE!    " -ForegroundColor Green
}
Write-Host "==================================================" -ForegroundColor Cyan
