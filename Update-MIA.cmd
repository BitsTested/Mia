@echo off
setlocal
cd /d "%~dp0"
title Project MIA - update
set "PYTHON=py -3"
where py >nul 2>&1
if errorlevel 1 set "PYTHON=python"
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto missing
%PYTHON% mia_maintenance.py update
if errorlevel 1 echo Maintenance reported an error. Your original program and database were not replaced.
goto finish
:missing
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
:finish
pause
endlocal
