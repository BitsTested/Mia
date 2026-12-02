@echo off
setlocal
cd /d "%~dp0"
title Project MIA - Stage 2
set "MODEL=qwen3:4b-instruct-2507-q4_K_M"
set "PYTHON=py -3"
where py >nul 2>&1
if errorlevel 1 set "PYTHON=python"
if exist "%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" set PYTHON="%USERPROFILE%\.mia\voice-venv\Scripts\python.exe"
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto python_missing
where ollama >nul 2>&1
if errorlevel 1 goto ollama_missing
ollama list >nul 2>&1
if errorlevel 1 goto server_missing
ollama show %MODEL% >nul 2>&1
if not errorlevel 1 goto run_mia
echo The first-time model download is approximately 2.5 GB.
choice /C YN /M "Download MIA's initial language model now"
if errorlevel 2 goto offline
ollama pull %MODEL%
if errorlevel 1 goto download_failed
:run_mia
echo Starting MIA with local language intelligence.
echo Type /listen for voice after optional Setup-Voice.cmd, or type a message.
%PYTHON% mia_cognition.py --intelligent
goto finish
:offline
echo Starting MIA in offline rule-based mode.
%PYTHON% mia_cognition.py
goto finish
:python_missing
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
goto finish
:ollama_missing
echo Install Ollama from https://ollama.com/download/windows then reopen this launcher.
goto offer_offline
:server_missing
echo Open the Ollama application, then reopen this launcher.
goto offer_offline
:download_failed
echo Model download did not complete. Check internet and disk space.
:offer_offline
choice /C YN /M "Open MIA without a language model"
if not errorlevel 2 goto offline
:finish
pause
endlocal
