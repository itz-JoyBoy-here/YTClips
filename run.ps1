$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv")) { py -m venv .venv }
& .venv\Scripts\python.exe -m pip install -q -r requirements.txt
Start-Process "http://127.0.0.1:8790/"
& .venv\Scripts\python.exe app.py
