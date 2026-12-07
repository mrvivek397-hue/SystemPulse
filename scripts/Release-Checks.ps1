# Shared checks for the frozen executable and the installed copy.
function Find-InnoCompiler {
    $installPath = 'Inno Setup 6\ISCC.exe'
    if ($env:LOCALAPPDATA) {
        $perUser = Join-Path $env:LOCALAPPDATA "Programs\$installPath"
        if (Test-Path -LiteralPath $perUser -PathType Leaf) {
            return $perUser
        }
    }

    $compiler = Get-Command ISCC.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($compiler) {
        return $compiler.Source
    }
    foreach ($parent in @(${env:ProgramFiles(x86)}, $env:ProgramFiles)) {
        if ($parent) {
            $path = Join-Path $parent $installPath
            if (Test-Path -LiteralPath $path -PathType Leaf) {
                return $path
            }
        }
    }
}

function Start-CheckedProcess {
    param(
        [Parameter(Mandatory)][string]$Program,
        [Parameter(Mandatory)][string[]]$Arguments,
        [int]$TimeoutSeconds = 90
    )
    $process = Start-Process -FilePath $Program -ArgumentList $Arguments -PassThru
    try {
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            throw "$Program timed out after $TimeoutSeconds seconds."
        }
        if ($process.ExitCode -ne 0) {
            throw "$Program failed with exit code $($process.ExitCode)."
        }
    }
    finally {
        $process.Dispose()
    }
}

function Test-FrozenApp {
    param([string]$Executable, [string]$Version)

    $info = (Get-Item -LiteralPath $Executable).VersionInfo
    if ($info.ProductVersion -ne $Version -or $info.FileVersion -ne $Version -or
        $info.ProductName -ne 'SystemPulse') {
        throw "Missing or mismatched Windows version metadata on $Executable."
    }
    $report = Join-Path ([IO.Path]::GetTempPath()) ("systempulse-check-" + [guid]::NewGuid() + ".txt")
    $previousPlatform = $env:QT_QPA_PLATFORM
    try {
        # Use the Windows Qt plugin and create a real QWidget during the check.
        $env:QT_QPA_PLATFORM = 'windows'
        Start-CheckedProcess $Executable @('--packaging-check', ('"{0}"' -f $report))
        if (-not (Test-Path -LiteralPath $report) -or
            (Get-Content -LiteralPath $report -Raw).Trim() -ne 'SystemPulse packaging check passed.') {
            throw "Frozen app did not produce a successful runtime check."
        }
    }
    catch {
        if (Test-Path -LiteralPath $report) { Write-Host (Get-Content -LiteralPath $report -Raw) }
        throw
    }
    finally {
        $env:QT_QPA_PLATFORM = $previousPlatform
        Remove-Item -LiteralPath $report -ErrorAction SilentlyContinue
    }
}
