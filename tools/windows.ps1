# Prepares Windows for a command and runs it: windows.ps1 all
# Missing tools are found, or installed with winget after one question. The PATH of Windows
# and the usual version of Rust stay as they are. Works in Windows PowerShell 5.1 and later.
param(
    [Parameter(Mandatory)][string]$Action,
    [Parameter(ValueFromRemainingArguments)][string[]]$Rest = @()
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$app = Join-Path $root 'app'
# This Rust brings its own linker, so Visual Studio is not needed.
$toolchain = 'stable-x86_64-pc-windows-gnu'
$winget = @{
    'Python' = 'Python.Python.3.13'
    'Rust'   = 'Rustlang.Rustup'
    'NSIS'   = 'NSIS.NSIS'
}

# Runs a program quietly and returns its output, or nothing if it failed.
function Read-Program([string]$Program, [string[]]$Arguments) {
    # Windows PowerShell 5.1 takes any line in stderr for an error of the script.
    $ErrorActionPreference = 'Continue'
    try { $output = & $Program @Arguments 2>$null } catch { return }
    if ($LASTEXITCODE -eq 0) { $output }
}

function Invoke-Program([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$(Split-Path -Leaf $Program) failed with code $LASTEXITCODE" }
}

# A program that was just installed is in the registry, but not yet in this window.
function Update-Path {
    $known = $env:PATH -split ';'
    foreach ($scope in 'Machine', 'User') {
        foreach ($folder in ([Environment]::GetEnvironmentVariable('Path', $scope) -split ';')) {
            if ($folder -and $known -notcontains $folder) { $env:PATH += ";$folder"; $known += $folder }
        }
    }
    $cargo = Join-Path $env:USERPROFILE '.cargo\bin'
    if ($known -notcontains $cargo) { $env:PATH = "$cargo;$env:PATH" }
}

function Find-Python {
    $candidates = @($env:KEYSCRIBE_PYTHON)
    $candidates += @(Read-Program 'py' @('-3', '-c', 'import sys; print(sys.executable)'))
    $candidates += @(Get-Command python.exe, python3.exe -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    # Python from uv and from the installer does not have to be in PATH.
    $folders = @(
        $env:UV_PYTHON_INSTALL_DIR
        "$env:APPDATA\uv\python"
        "$env:LOCALAPPDATA\Programs\Python"
        "$env:LOCALAPPDATA\Python"
        $env:ProgramFiles
    )
    foreach ($folder in $folders) {
        if (-not $folder -or -not (Test-Path -LiteralPath $folder)) { continue }
        $candidates += @(Get-ChildItem -LiteralPath $folder -Directory -ErrorAction SilentlyContinue |
            Where-Object Name -Match '^(cpython-|pythoncore-|Python)3?' | Sort-Object Name -Descending |
            ForEach-Object { Join-Path $_.FullName 'python.exe' })
    }
    foreach ($candidate in $candidates) {
        # The files in WindowsApps only open the Store.
        if (-not $candidate -or $candidate -like '*\WindowsApps\*' -or -not (Test-Path -LiteralPath $candidate)) { continue }
        # Python from MSYS2 has no ready packages; it is not made with MSC.
        # No double quotes: Windows PowerShell 5.1 loses them on the way to a program.
        $probe = "import sys, tomllib; print('MSC' in sys.version and sys.maxsize > 2**32)"
        if ((Read-Program $candidate @('-I', '-c', $probe)) -eq 'True') { return $candidate }
    }
}

function Find-Tool([string]$Name) {
    switch ($Name) {
        'Python' { Find-Python }
        'Rust' { Get-Command rustup.exe -ErrorAction SilentlyContinue | Select-Object -First 1 | ForEach-Object Source }
        'NSIS' {
            $places = @(Get-Command makensis.exe -ErrorAction SilentlyContinue | ForEach-Object Source)
            $places += "${env:ProgramFiles(x86)}\NSIS\makensis.exe", "$env:ProgramFiles\NSIS\makensis.exe"
            $places | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        }
    }
}

function Install-Missing([string[]]$Names) {
    $commands = $Names | ForEach-Object { "winget install --exact --id $($winget[$_])" }
    Write-Host "`nMissing: $($Names -join ', ')"
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "winget is missing too. Get 'App Installer' from the Microsoft Store, or install by hand: $($Names -join ', ')"
    }
    Write-Host "Commands:`n  $($commands -join "`n  ")"
    if (-not $env:CI -and (Read-Host 'Install them now and accept their licenses? [Y/n]') -notmatch '^\s*(y|yes|)\s*$') {
        throw 'Install the tools above and try again.'
    }
    foreach ($name in $Names) {
        Invoke-Program 'winget' @('install', '--exact', '--id', $winget[$name], '--source', 'winget',
            '--accept-package-agreements', '--accept-source-agreements')
    }
    Update-Path
}

function Initialize-Rust {
    $needed = [version]([regex]::Match([IO.File]::ReadAllText("$app\Cargo.toml"), '(?m)^rust-version = "([\d.]+)"').Groups[1].Value + '.0')
    $current = [regex]::Match("$(Read-Program 'rustup' @('run', $toolchain, 'rustc', '--version'))", '\d+\.\d+\.\d+').Value
    if (-not $current -or [version]$current -lt $needed) {
        Write-Host "Rust with its own linker: $(if ($current) { "$current is older than $needed, updating" } else { 'installing' })"
        Invoke-Program 'rustup' @('toolchain', 'install', $toolchain, '--profile', 'minimal', '--no-self-update')
    }
    $env:RUSTUP_TOOLCHAIN = $toolchain
    if ($Action -eq 'check') { Invoke-Program 'rustup' @('component', 'add', 'rustfmt', 'clippy') }
}

try {
    $env:PYTHONUTF8 = '1'
    Update-Path
    $names = @('Python')
    if ($Action -in 'all', 'start', 'dev', 'check') { $names += 'Rust' }
    if ($Action -eq 'all') { $names += 'NSIS' }
    $missing = @($names | Where-Object { -not (Find-Tool $_) })
    if ($missing) { Install-Missing $missing }
    $found = @{}
    foreach ($name in $names) {
        $found[$name] = Find-Tool $name
        if (-not $found[$name]) { throw "$name is installed, but not found. Open a new window and try again." }
        Write-Host ("  {0,-8} {1}" -f $name, $found[$name])
    }
    if ($found['Rust']) { Initialize-Rust }
    if ($found['NSIS']) { $env:PATH += ";$(Split-Path -Parent $found['NSIS'])" }
    $arguments = @((Join-Path $PSScriptRoot 'project.py'), $Action) + $Rest
    & $found['Python'] @arguments
    exit $LASTEXITCODE
} catch {
    Write-Host "`nERROR: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
