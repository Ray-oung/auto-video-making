# 一键运行助手：python mvp/run.ps1 <命令>
# 例：.\mvp\run.ps1 test | .\mvp\run.ps1 server | .\mvp\run.ps1 gen-script --topic "食品包装袋"
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Command,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$python = "C:\Users\21435\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (-not (Test-Path $python)) {
    $python = "python"
}

$scriptPath = Join-Path $PSScriptRoot "cli.py"
if ($Command -eq "server") {
    & $python (Join-Path $PSScriptRoot "server.py") @Args
} elseif ($Command -eq "test") {
    & $python (Join-Path $PSScriptRoot "test_smoke.py")
} else {
    & $python $scriptPath $Command @Args
}
