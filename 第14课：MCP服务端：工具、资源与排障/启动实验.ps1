$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) { throw '请先运行安装环境.ps1。' }
& '.venv/Scripts/python.exe' -m jupyterlab notebooks
