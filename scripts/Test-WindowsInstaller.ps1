# Run on a clean Windows CI runner. Refuse to replace a registered installation.
[CmdletBinding()]
param([string]$Version = '1.2.0')

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Release-Checks.ps1')
$registered = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{38A217F9-F405-4BEA-8F4E-DAC5376F84F1}_is1'
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'SystemPulse.lnk'
$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'SystemPulse\SystemPulse.lnk'
if ((Test-Path $registered) -or (Test-Path $desktop) -or (Test-Path $start)) {
    throw 'The installer smoke test needs a clean Windows user without SystemPulse installed.'
}
$root = Split-Path -Parent $PSScriptRoot
$setup = Join-Path $root "release\SystemPulse-Setup-v$Version.exe"
$testDir = Join-Path ([IO.Path]::GetTempPath()) ("systempulse-install-" + [guid]::NewGuid())
$uninstall = Join-Path $testDir 'unins000.exe'

try {
    Start-CheckedProcess $setup @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART',
                                   ('/DIR="{0}"' -f $testDir), '/TASKS=desktopicon')
    if (-not (Test-Path -LiteralPath $desktop) -or -not (Test-Path -LiteralPath $start) -or
        -not (Test-Path -LiteralPath $registered)) {
        throw 'Installer did not create the expected shortcuts or Windows uninstall entry.'
    }
    Test-FrozenApp (Join-Path $testDir 'SystemPulse.exe') $Version
}
finally {
    if (Test-Path -LiteralPath $uninstall) {
        Start-CheckedProcess $uninstall @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
    }
}
if ((Test-Path $registered) -or (Test-Path $desktop) -or (Test-Path $start) -or
    (Test-Path -LiteralPath (Join-Path $testDir 'SystemPulse.exe'))) {
    throw 'Uninstaller left behind the application, its shortcuts, or its Windows uninstall entry.'
}
Write-Host 'Installer, installed runtime, shortcuts, and uninstall checks passed.'
