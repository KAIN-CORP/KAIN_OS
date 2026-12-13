param(
    [switch]$Unregister
)

$ErrorActionPreference = "Stop"
$TaskName = "KAIN_OS_Daily_Sprint"
$RunnerScript = "D:\KAIN CORP\KAIN_OS\tools\automation\run_sprint_cycle.ps1"

if ($Unregister) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -ne $existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "[SCHEDULE] Unregistered task '$TaskName'."
    } else {
        Write-Host "[SCHEDULE] Task '$TaskName' was not registered."
    }
    exit 0
}

if (-not (Test-Path $RunnerScript)) {
    throw "Missing sprint runner script: $RunnerScript"
}

$ActionArgs = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$RunnerScript`" --verify-vm"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $ActionArgs -WorkingDirectory "D:\KAIN CORP\KAIN_OS"

# PowerShell 5.1 New-ScheduledTaskTrigger -Daily does not accept -RepetitionInterval directly;
# create a -Once repetition trigger and copy its Repetition object onto the daily 09:00 trigger.
$Trigger = New-ScheduledTaskTrigger -Daily -At "09:00"
$RepTrigger = New-ScheduledTaskTrigger -Once -At "09:00" -RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Hours 12)
$Trigger.Repetition = $RepTrigger.Repetition

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 45) `
    -MultipleInstances IgnoreNew `
    -WakeToRun:$false

$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "KAIN_OS daily 09:00-21:00 local engineering sprint (runs when laptop is open/awake)." `
    -Force | Out-Null

$Task = Get-ScheduledTask -TaskName $TaskName
Write-Host ("[SCHEDULE] Registered: {0} (State: {1})" -f $Task.TaskName, $Task.State)
& schtasks.exe /Query /TN $TaskName /V /FO LIST
exit $LASTEXITCODE
