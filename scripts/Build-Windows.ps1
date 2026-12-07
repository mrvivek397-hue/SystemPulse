[CmdletBinding()]
param([string]$InnoCompiler, [string]$PythonExecutable)

$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw 'Windows packaging must be built on Windows.'
}
. (Join-Path $PSScriptRoot 'Release-Checks.ps1')

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Program failed with exit code $LASTEXITCODE."
    }
}

$root = Split-Path -Parent $PSScriptRoot
$environment = Join-Path $root '.venv-build'
$python = Join-Path $environment 'Scripts\python.exe'
$release = Join-Path $root 'release'

if (-not $InnoCompiler) {
    $compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($compiler) {
        $InnoCompiler = $compiler.Source
    }
    else {
        foreach ($parent in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, "$env:LOCALAPPDATA\Programs")) {
            if ($parent) {
                $candidate = Join-Path $parent 'Inno Setup 6\ISCC.exe'
                if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                    $InnoCompiler = $candidate
                    break
                }
            }
        }
    }
}
if (-not $InnoCompiler -or -not (Test-Path -LiteralPath $InnoCompiler -PathType Leaf)) {
    throw 'Inno Setup 6 was not found. Install it, or provide its ISCC.exe path with -InnoCompiler.'
}
$InnoCompiler = (Resolve-Path -LiteralPath $InnoCompiler).Path

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    if ($PythonExecutable) {
        Invoke-Checked $PythonExecutable @('-m', 'venv', $environment)
    }
    else {
        Invoke-Checked 'py' @('-3.12', '-m', 'venv', $environment)
    }
}
Invoke-Checked $python @('-c', "import platform,struct,sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8 and platform.machine().upper() in ('AMD64','X86_64') else 'Use x64 Python 3.12')")
$previousPlatform = $env:QT_QPA_PLATFORM
$work = Join-Path ([IO.Path]::GetTempPath()) ("systempulse-build-" + [guid]::NewGuid())

Push-Location $root
try {
    New-Item -ItemType Directory -Path $work -ErrorAction Stop | Out-Null
    Invoke-Checked $python @('-m', 'pip', 'install', '-r', 'requirements-build.txt')
    $env:QT_QPA_PLATFORM = 'offscreen'
    Invoke-Checked $python @('-m', 'pytest', '-q')

    $version = & $python -c 'from core.version import VERSION; print(VERSION)'
    if ($LASTEXITCODE -ne 0 -or $version -notmatch '^\d+\.\d+\.\d+$') {
        throw 'The application version could not be read.'
    }
    $stage = Join-Path $work 'output'
    $dist = Join-Path $work 'dist'
    New-Item -ItemType Directory -Path $stage | Out-Null
    Invoke-Checked $python @('-m', 'PyInstaller', '--clean', '--noconfirm', '--distpath', $dist,
                            '--workpath', (Join-Path $work 'build'), 'packaging\SystemPulse.spec')
    $app = Join-Path $dist 'SystemPulse'
    $runtimeVersion = & $python -c 'import platform, PySide6; from PySide6.QtCore import qVersion; print("Python " + platform.python_version() + "; PySide6 " + PySide6.__version__ + "; Qt " + qVersion())'
    if ($LASTEXITCODE -ne 0) { throw 'Could not record runtime version information.' }
    Set-Content -LiteralPath (Join-Path $app '_internal\licenses\Runtime-Versions.txt') -Value $runtimeVersion -Encoding ASCII

    $portableName = "SystemPulse-Portable-v$version.zip"
    $setupName = "SystemPulse-Setup-v$version.exe"
    $portableFile = Join-Path $stage $portableName
    Compress-Archive -LiteralPath $app -DestinationPath $portableFile
    $extracted = Join-Path $work 'portable'
    Expand-Archive -LiteralPath $portableFile -DestinationPath $extracted
    Test-FrozenApp (Join-Path $extracted 'SystemPulse\SystemPulse.exe') $version

    Invoke-Checked $InnoCompiler @("/DAppVersion=$version", "/DPayloadDir=$app", "/DOutputPath=$stage",
                                  'packaging\SystemPulse.iss')
    $checksums = foreach ($name in @($setupName, $portableName)) {
        $hash = Get-FileHash -LiteralPath (Join-Path $stage $name) -Algorithm SHA256
        "$($hash.Hash.ToLowerInvariant())  $name"
    }
    Set-Content -LiteralPath (Join-Path $stage 'SHA256SUMS.txt') -Value $checksums -Encoding ASCII
    New-Item -ItemType Directory -Path $release -Force | Out-Null
    foreach ($asset in @($setupName, $portableName, 'SHA256SUMS.txt')) {
        Copy-Item -LiteralPath (Join-Path $stage $asset) -Destination $release -Force
    }
    Write-Host "Built $setupName, $portableName and SHA256SUMS.txt in $release"
}
finally {
    $env:QT_QPA_PLATFORM = $previousPlatform
    Pop-Location
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
