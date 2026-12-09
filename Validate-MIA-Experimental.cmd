@echo off
setlocal
cd /d "%~dp0"
title MIA 0.9.2 - Isolated experimental validation
if /I not "%USERNAME%"=="MIA-Validation" (
  echo STOP: Sign into the separate local Windows account MIA-Validation first.
  echo Never run this launcher in your normal MIA account.
  goto failed
)
echo Experimental candidate only. No installer, model download, updater or hardware tuning.
echo Close your normal MIA application before proceeding. Use synthetic profiles only.
choice /C YN /M "Have you backed up the original and signed into the isolated test account"
if errorlevel 2 goto failed
py -3.12 -c "import sys,tkinter; assert sys.maxsize > 2**32" 
if errorlevel 1 (
  echo STOP: 64-bit Python 3.12 with Tk is required in this account.
  goto failed
)
set "CACHE=%USERPROFILE%\.ollama\models"
if defined OLLAMA_MODELS (
  echo STOP: OLLAMA_MODELS is overridden. Use the isolated default cache for this launcher.
  goto failed
)
echo Verifying the pinned model in the test account cache. This reads the files only.
py -3.12 tools\acquire_pinned_model.py verify-cache --cache-root "%CACHE%"
if errorlevel 1 goto failed
:menu
echo.
echo 1 - CPU-only comparison (Compact and Scoped)
echo 2 - Docked CPU / GPU-dominant / hybrid comparison
echo 3 - Docked coordinated speech comparison (requires approved voice environment)
echo 4 - Open isolated MIA GUI for synthetic profile tests
echo 5 - Exit
choice /C 12345 /M "Select a validation task"
if errorlevel 5 exit /b 0
if errorlevel 4 goto gui
if errorlevel 3 goto speech
if errorlevel 2 goto gpu
goto cpu
:cpu
py -3.12 evaluate_1eb_acceleration.py --physical --arm cpu-compact --arm cpu-scoped --trials 3 --warm 4 --continuity --models "%CACHE%" --power "operator-recorded CPU session" --output "ally-cpu.jsonl"
goto result
:gpu
choice /C YN /M "Confirm external power, normal power settings, no thermal warnings"
if errorlevel 2 goto menu
py -3.12 evaluate_1eb_acceleration.py --physical --arm cpu-scoped --arm gpu-dominant --arm hybrid --trials 3 --warm 4 --continuity --models "%CACHE%" --power "docked" --output "ally-gpu.jsonl"
goto result
:speech
if not exist "%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" (
  echo STOP: The approved voice environment is not installed in the test account.
  goto menu
)
choice /C YN /M "Confirm external power, normal power settings, no thermal warnings"
if errorlevel 2 goto menu
"%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" evaluate_1eb_acceleration.py --physical --arm cpu-scoped --arm gpu-dominant --arm gpu-parallel --speech --trials 3 --warm 4 --models "%CACHE%" --power "docked speech" --output "ally-speech.jsonl"
goto result
:gui
py -3.12 -c "import socket; s=socket.socket(); s.bind(('127.0.0.1',11434)); s.close()"
if errorlevel 1 (
  echo STOP: Default local engine port is not available. Do not terminate external services.
  goto menu
)
echo Use synthetic profiles only. Do not use the update menu.
if exist "%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" (
  "%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" mia_desktop.pyw
) else (
  py -3.12 mia_desktop.pyw
)
goto result
:result
if errorlevel 1 (
  echo Validation stopped or failed. Preserve the JSONL evidence and report the exact error.
  echo Existing output files are intentionally never overwritten.
  goto failed
)
echo Task completed. Keep all JSONL evidence. No GPU speed or accuracy acceptance is implied.
pause
goto menu
:failed
echo No automatic repair or installation was attempted. Consult the physical protocol.
pause
exit /b 1
