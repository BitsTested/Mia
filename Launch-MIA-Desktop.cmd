@echo off
setlocal
cd /d "%~dp0"
title Project MIA 0.8.2-dev - Ally acceptance
if not exist "mia_desktop.pyw" goto missing
if not exist "MIA-VERSION.txt" goto missing
set "VOICE_PY=%USERPROFILE%\.mia\voice-venv\Scripts\python.exe"
if not exist "%VOICE_PY%" goto basepython
"%VOICE_PY%" -c "import sys, tkinter; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else 1)"
if errorlevel 1 goto basepython
set PY="%VOICE_PY%"
goto launch
:basepython
py -3.12 -c "import sys, tkinter; sys.exit(0 if sys.maxsize > 2**32 else 1)" >nul 2>&1
if errorlevel 1 goto missingpython
set "PY=py -3.12"
:launch
echo Close the old Project Mia window before continuing.
echo This test copy uses your existing local profiles, models and voice cache.
echo Creating verified local SQLite backups before launch...
%PY% mia_maintenance.py backup
if errorlevel 1 goto backupfailed
%PY% mia_desktop.pyw
if errorlevel 1 goto launchfailed
exit /b 0
:missing
echo Extract the entire downloaded ZIP before launching.
goto failed
:missingpython
echo Existing 64-bit Python 3.12 with Tk was not found. No files changed.
goto failed
:backupfailed
echo Backup failed. MIA has not been started.
goto failed
:launchfailed
echo Desktop launch returned an error. Keep the previous installation intact.
:failed
pause
exit /b 1
