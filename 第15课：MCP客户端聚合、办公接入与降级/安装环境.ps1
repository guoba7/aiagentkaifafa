$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
py -3.11 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw '请先安装Python 3.11，并确认py -3.11可用。' }
& '.venv/Scripts/python.exe' -m pip install -r requirements-lock.txt
if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请检查网络或软件源；不要跳过此步。' }
& '.venv/Scripts/python.exe' -m ipykernel install --user --name lesson15-mcp --display-name 'Python (第15课 MCP)'
if ($LASTEXITCODE -ne 0) { throw '内核注册失败，请查看上方错误。' }
Write-Host '安装完成。可运行 .venv\Scripts\python.exe -m jupyterlab notebooks'
