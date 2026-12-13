param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThruArgs
)

Set-Location "D:\KAIN CORP\KAIN_OS"

$LogDir = "D:\KAIN CORP\KAIN_OS\evidence\automation"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogFile = Join-Path $LogDir ("sprint_" + $Timestamp + ".log")
$LatestLog = Join-Path $LogDir "latest_sprint.log"

$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"

try {
    $Header = @(
        "=== KAIN_OS Daily Sprint Cycle ==="
        ("Started: " + (Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"))
        ("Args: " + ($PassThruArgs -join " "))
        ""
    )
    $Header | Out-File -FilePath $LogFile -Encoding utf8

    & python "tools\automation\kain_daily_sprint.py" @PassThruArgs 2>&1 |
        ForEach-Object { $_.ToString() } |
        Out-File -FilePath $LogFile -Encoding utf8 -Append

    $rc = $LASTEXITCODE
    if ($null -eq $rc) { $rc = 0 }

    "" | Out-File -FilePath $LogFile -Encoding utf8 -Append
    ("Finished: " + (Get-Date -Format "yyyy-MM-ddTHH:mm:ssK") + " (exit=" + $rc + ")") |
        Out-File -FilePath $LogFile -Encoding utf8 -Append

    Copy-Item -Path $LogFile -Destination $LatestLog -Force
    Write-Host ("[SPRINT] Log saved to $LatestLog (exit=$rc)")
    exit $rc
}
finally {
    $ErrorActionPreference = $prevPref
}
