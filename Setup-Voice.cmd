@echo off
setlocal
cd /d "%~dp0"
title Project MIA - optional voice setup
set "PYTHON=py -3"
where py >nul 2>&1
if errorlevel 1 set "PYTHON=python"
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)" >nul 2>&1
if errorlevel 1 goto missing
echo This optional setup downloads Python voice packages and a multilingual speech model.
echo Voice packages will be installed in your private MIA folder, not globally.
choice /C YN /M "Install voice recognition"
if errorlevel 2 goto finish
set "VENV=%USERPROFILE%\.mia\voice-venv"
if not exist "%VENV%\Scripts\python.exe" %PYTHON% -m venv "%VENV%"
if not exist "%VENV%\Scripts\python.exe" goto failed
"%VENV%\Scripts\python.exe" -m pip install -r requirements-voice.txt
if errorlevel 1 goto failed
"%VENV%\Scripts\python.exe" mia_voice.py --prepare
if errorlevel 1 goto failed
echo Voice setup complete. Double-click Start-MIA.cmd and type /listen.
goto finish
:missing
echo Install 64-bit Python 3.10 through 3.13, preferably Python 3.12, and retry.
goto finish
:failed
echo Voice setup did not complete. You can still use typed messages.
:finish
pause
endlocal
