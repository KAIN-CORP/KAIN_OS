# Install_WSL2_And_Build_KAIN_Linux.ps1
# Installs WSL2 Ubuntu (requires UAC Administrator + reboot if not enabled yet)
# and invokes tools/release/build_baremetal_linux_usb.sh inside WSL2.

$ErrorActionPreference = "Stop"

function Test-WslReady {
    $out = wsl -l -q 2>&1
    return ($LASTEXITCODE -eq 0 -and ($out -match "Ubuntu"))
}

if (-not (Test-WslReady)) {
    Write-Host "[SETUP] WSL2 Ubuntu is not installed yet." -ForegroundColor Yellow
    Write-Host "[ACTION] Requesting WSL2 Ubuntu installation (you may need to approve UAC and reboot)..." -ForegroundColor Cyan
    wsl --install -d Ubuntu
    Write-Host ""
    Write-Host "After restarting Windows and completing Ubuntu user setup, re-run this script to build bzImage + rootfs + BOOTX64.EFI." -ForegroundColor Green
    exit 0
}

$repoWin = (Resolve-Path "$PSScriptRoot\..\..").Path
$repoWsl = wsl wslpath -u ($repoWin -replace '\\', '/')
Write-Host "[BUILD] Running bare-metal Linux kernel + UEFI USB build inside WSL2 Ubuntu..." -ForegroundColor Cyan
wsl -d Ubuntu -- bash "$repoWsl/tools/release/build_baremetal_linux_usb.sh"
