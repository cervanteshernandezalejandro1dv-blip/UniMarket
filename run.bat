@echo off
if exist "%~dp0config\db_config.bat" call "%~dp0config\db_config.bat"
cd /d "%~dp0config"

if "%~1"=="" (
    "%~dp0.venv\Scripts\python.exe" manage.py runserver
) else (
    "%~dp0.venv\Scripts\python.exe" manage.py %*
)
