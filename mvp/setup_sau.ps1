# One-click installer for social-auto-upload environment (Windows PowerShell)
# Usage: .\mvp\setup_sau.ps1 [-SkipBrowser] [-PythonPath <path>]
param(
    [switch]$SkipBrowser,
    [string]$PythonPath = ""
)

$ErrorActionPreference = "Stop"
$repo = "D:\autovideomaking\third_party\social-auto-upload"

# 自动检测 Python：优先 PATH，其次常见安装位置
$py = $PythonPath
if (-not $py) {
    $candidate = Get-Command python -ErrorAction SilentlyContinue
    if ($candidate) {
        $py = $candidate.Source
    } elseif (Test-Path "C:\Python312\python.exe") {
        $py = "C:\Python312\python.exe"
    } elseif (Test-Path "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe") {
        $py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
    }
}
if (-not $py) {
    Write-Host "Python 3.10-3.12 not found. Install from https://www.python.org/downloads/ (check 'Add to PATH'), then rerun." -ForegroundColor Red
    exit 1
}
Write-Host "Using Python: $py"

if (-not (Test-Path $repo)) {
    Write-Host "Repo not found: $repo" -ForegroundColor Yellow
    Write-Host "  git clone https://github.com/dreammis/social-auto-upload.git $repo"
    exit 1
}

Write-Host "[1/4] Creating virtualenv .venv ..."
if (-not (Test-Path "$repo\.venv")) {
    & $py -m venv "$repo\.venv"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$venvPy = "$repo\.venv\Scripts\python.exe"
Write-Host "[2/4] Installing dependencies from requirements.txt ..."
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r "$repo\requirements.txt"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Installing patchright + opencv (declared in pyproject.toml but missing from requirements.txt) ..."
& $venvPy -m pip install "patchright==1.58.2" "opencv-python>=4.13.0.92" "segno>=1.6.6"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $SkipBrowser) {
    Write-Host "[3/4] Installing patchright Chromium via npmmirror ..."
    $env:PLAYWRIGHT_DOWNLOAD_HOST = "https://npmmirror.com/mirrors/playwright"
    & $venvPy -m patchright install chromium
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "[3/4] Skipped browser install (configure LOCAL_CHROME_PATH in conf.py)" -ForegroundColor Yellow
}

Write-Host "[4/4] Verifying CLI ..."
& $venvPy "$repo\sau_cli.py" --help | Select-Object -First 15

Write-Host ""
Write-Host "Install finished. Next steps:" -ForegroundColor Green
Write-Host "  1. Copy mvp\publisher_sau.config.example.json to mvp\publisher_sau.config.json and fill accounts"
Write-Host "  2. Login once per platform: $venvPy $repo\sau_cli.py douyin login --account <name>"
Write-Host "  3. Publish: python mvp\cli.py publish --all"
