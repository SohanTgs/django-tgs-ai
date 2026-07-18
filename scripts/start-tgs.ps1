$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

& (Join-Path $PSScriptRoot "start-mysql.ps1")
& (Join-Path $projectRoot ".venv\Scripts\python.exe") manage.py runserver

