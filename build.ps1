# Reproducible build of dist\StreamDeck.exe
#
#   powershell -ExecutionPolicy Bypass -File .\build.ps1
#
# Why Python 3.11 + PyInstaller 5.13.2 (both pinned in requirements*.txt):
# PyInstaller 6.x builds were flagged as "Backdoor.XWorm" (Zillya, Bkav, ...) on VirusTotal even for an
# empty hello-world program. The 5.13.2 build of the real app: 1/71. Do not upgrade without re-scanning.

param(
    [string]$Python311 = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
    [switch]$SkipSmokeTest
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Run($exe, $argList) {
    & $exe @argList
    if ($LASTEXITCODE -ne 0) { throw "Failed ($LASTEXITCODE): $exe $($argList -join ' ')" }
}

if (-not (Test-Path $Python311)) { throw "Python 3.11 not found at $Python311 (use -Python311 <path>)" }
$ver = & $Python311 --version
if ($ver -notmatch "3\.11\.") { throw "Expected Python 3.11, got: $ver" }

$venv = Join-Path $PSScriptRoot ".venv-build"
$py   = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Creating build venv ($ver)..."
    Run $Python311 @("-m", "venv", $venv)
}

Write-Host "Installing pinned dependencies..."
& $py -m pip install --quiet -r requirements.txt -r requirements-build.txt
if ($LASTEXITCODE -ne 0) {
    # Old pip inside a fresh venv may reject HTTPS certificates behind an antivirus that inspects TLS.
    # Fall back to downloading wheels with the system Python (TLS verification stays ON) and install offline.
    Write-Host "Online install failed; downloading wheels with the system Python instead..."
    $cache = Join-Path $PSScriptRoot ".wheelcache"
    Run "python" @("-m", "pip", "download", "-r", "requirements.txt", "-r", "requirements-build.txt",
                   "--python-version", "3.11", "--only-binary=:all:", "--platform", "win_amd64",
                   "--implementation", "cp", "-d", $cache, "--quiet")
    Run $py @("-m", "pip", "install", "--quiet", "--no-index", "--find-links", $cache,
              "-r", "requirements.txt", "-r", "requirements-build.txt")
}

Write-Host "Building..."
Run $py @("-m", "PyInstaller", "StreamDeck.spec", "--noconfirm", "--clean")

$exe = Join-Path $PSScriptRoot "dist\StreamDeck.exe"
if (-not (Test-Path $exe)) { throw "dist\StreamDeck.exe was not produced" }

# 1) the old build embedded a GitHub token; make sure no token-like string is ever in the exe again
$text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($exe))
if ($text -match "gh[pousr]_[A-Za-z0-9]{20,}") { throw "A GitHub token-like string was found inside the exe!" }
Write-Host "  no tokens inside exe: OK"

# 2) smoke test: the app must open a window and keep running
if (-not $SkipSmokeTest) {
    $log = Join-Path $env:APPDATA "StreamDeckController\app.log"
    if (Test-Path $log) { Remove-Item $log -Force }
    $proc = Start-Process $exe -PassThru
    $ok = $false
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Milliseconds 500
        if (Get-Process -Name "StreamDeck" -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 }) { $ok = $true; break }
    }
    Start-Sleep -Seconds 5
    $alive = [bool](Get-Process -Name "StreamDeck" -ErrorAction SilentlyContinue)
    Get-Process -Name "StreamDeck" -ErrorAction SilentlyContinue | Stop-Process -Force
    if (-not ($ok -and $alive)) { throw "Smoke test failed: window opened=$ok, still running=$alive" }
    $errors = if (Test-Path $log) { Select-String -Path $log -CaseSensitive -Pattern "\sERROR\s|Traceback" } else { @() }
    if ($errors) { throw "Smoke test: errors in app.log:`n$($errors | Out-String)" }
    Write-Host "  smoke test (window opens, no errors): OK"
}

$hash = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
$size = [math]::Round((Get-Item $exe).Length / 1MB, 2)
Write-Host ""
Write-Host "Done: $exe  ($size MB)"
Write-Host "SHA-256: $hash"
Write-Host "Next: upload to virustotal.com and check the result before publishing a release."
