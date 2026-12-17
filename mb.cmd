@echo off
setlocal
set "HERE=%~dp0"
if exist "%HERE%.venv\Scripts\python.exe" (
  "%HERE%.venv\Scripts\python.exe" "%HERE%mb.py" %*
) else (
  python "%HERE%mb.py" %*
)
