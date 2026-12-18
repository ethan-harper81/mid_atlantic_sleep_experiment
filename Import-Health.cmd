@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" -m ingestion.apple_health_parser %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
