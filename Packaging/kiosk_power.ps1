# Kiosk power settings helper, run by the installer/uninstaller (as admin).
#   apply   - save the current AC timeouts (first time only), then set them to Never
#   restore - put the saved AC timeouts back and forget them
param([Parameter(Mandatory)][ValidateSet("apply", "restore")][string]$Action)

$key   = "HKLM:\SOFTWARE\CartersLakeHub\OriginalPower"
$items = @(
    @("SUB_SLEEP", "STANDBYIDLE"),
    @("SUB_SLEEP", "HIBERNATEIDLE"),
    @("SUB_VIDEO", "VIDEOIDLE")
)

function Get-AcSeconds($sub, $setting) {
    # powercfg output is localized; the AC value is the second-to-last 0x line.
    $hex = @(powercfg /q SCHEME_CURRENT $sub $setting | Where-Object { $_ -match "0x[0-9a-fA-F]+" })
    if ($hex.Count -lt 2) { return $null }
    [Convert]::ToUInt32(([regex]::Match($hex[-2], "0x[0-9a-fA-F]+").Value), 16)
}

if ($Action -eq "apply") {
    if (-not (Test-Path $key)) {
        New-Item $key -Force | Out-Null
        foreach ($i in $items) {
            $v = Get-AcSeconds $i[0] $i[1]
            if ($null -ne $v) { New-ItemProperty $key -Name $i[1] -Value ([string]$v) -PropertyType String -Force | Out-Null }
        }
    }
    foreach ($i in $items) { powercfg /setacvalueindex SCHEME_CURRENT $i[0] $i[1] 0 | Out-Null }
    powercfg /setactive SCHEME_CURRENT | Out-Null
}
else {
    if (Test-Path $key) {
        foreach ($i in $items) {
            $v = (Get-ItemProperty $key -ErrorAction SilentlyContinue).($i[1])
            if ($null -ne $v) { powercfg /setacvalueindex SCHEME_CURRENT $i[0] $i[1] $v | Out-Null }
        }
        powercfg /setactive SCHEME_CURRENT | Out-Null
        Remove-Item $key -Force
        $parent = Split-Path $key
        if (-not (Get-ChildItem $parent -ErrorAction SilentlyContinue)) { Remove-Item $parent -Force -ErrorAction SilentlyContinue }
    }
}
