# 新电脑一键初始化：检查环境 -> 装依赖 -> 改配置 -> 自测 -> 提示登录
# Usage: powershell -ExecutionPolicy Bypass -File .\mvp\init_new_machine.ps1 [-PythonPath <path>]
param(
    [string]$PythonPath = "",
    [switch]$SkipSetup
)
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$repo = Join-Path $root "third_party\social-auto-upload"
$mvp = $PSScriptRoot

Write-Host "=== [1/6] Checking Python ===" -ForegroundColor Cyan
$py = $PythonPath
if (-not $py) {
    $py = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $py) {
    Write-Host "Python not found in PATH. Install Python 3.12 from https://www.python.org/downloads/ (check 'Add to PATH') and rerun." -ForegroundColor Red
    exit 1
}
Write-Host "Python: $py"

Write-Host "=== [2/6] Checking browser (Edge/Chrome) ===" -ForegroundColor Cyan
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$chrome86 = "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
$browser = ""
if (Test-Path $edge) { $browser = $edge }
elseif (Test-Path $chrome) { $browser = $chrome }
elseif (Test-Path $chrome86) { $browser = $chrome86 }
if (-not $browser) {
    Write-Host "Neither Edge nor Chrome found. Install Microsoft Edge or Google Chrome and rerun." -ForegroundColor Red
    exit 1
}
Write-Host "Browser: $browser"

Write-Host "=== [3/6] Installing environment (venv + deps) ===" -ForegroundColor Cyan
if (-not $SkipSetup) {
    & powershell -ExecutionPolicy Bypass -File "$mvp\setup_sau.ps1" -PythonPath $py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} else {
    Write-Host "Skipped setup (SkipSetup)." -ForegroundColor Yellow
}

Write-Host "=== [4/6] Updating config paths ===" -ForegroundColor Cyan
$venvPy = "$repo\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    Write-Host "venv python not found: $venvPy" -ForegroundColor Red
    exit 1
}

# 更新 publisher_sau.config.json 的 sau_python
$pcfg = Join-Path $mvp "publisher_sau.config.json"
if (-not (Test-Path $pcfg)) {
    Copy-Item (Join-Path $mvp "publisher_sau.config.example.json") $pcfg
    Write-Host "Created publisher_sau.config.json from example." -ForegroundColor Yellow
}
$pcfgEsc = $pcfg.Replace("\", "/")
$venvPyEsc = $venvPy.Replace("\", "/")
& $venvPy -c "import json,sys; p=r'$pcfgEsc'; d=json.load(open(p,encoding='utf-8-sig')); d['sau_python']=r'$venvPyEsc'; json.dump(d,open(p,'w',encoding='utf-8'),ensure_ascii=False,indent=2); print('updated sau_python:', d['sau_python'])"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 更新 conf.py 的 LOCAL_CHROME_PATH
$conf = Join-Path $repo "conf.py"
if (-not (Test-Path $conf)) {
    Copy-Item (Join-Path $repo "conf.example.py") $conf
}
$confEsc = $conf.Replace("\", "/")
$browserEsc = $browser.Replace("\", "/")
& $venvPy "$mvp\update_conf.py" $confEsc $browserEsc
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "conf.py -> LOCAL_CHROME_PATH: $browser"

Write-Host "=== [5/6] Smoke test ===" -ForegroundColor Cyan
& $venvPy "$mvp\test_smoke.py"
if ($LASTEXITCODE -ne 0) { Write-Host "Smoke test failed." -ForegroundColor Red; exit $LASTEXITCODE }

Write-Host ""
Write-Host "=== [6/6] Done. Next: login to platforms ===" -ForegroundColor Green
Write-Host "  1. Douyin :  python mvp\login_douyin.py <account>"
Write-Host "  2. WeChat :  python mvp\login_platform.py tencent <account>"
Write-Host "  3. Bilibili: python mvp\login_bilibili.py <account>"
Write-Host ""
Write-Host "Then verify:  .\mvp\run.ps1 test   and   .\mvp\run.ps1 publish --all --dry-run"
