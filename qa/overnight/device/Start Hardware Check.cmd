@echo off
setlocal
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "MANAGED=%LOCALAPPDATA%\Project MIA\Python312\python.exe"
if defined GITHUB_ACTIONS if defined pythonLocation set "MANAGED=%pythonLocation%\python.exe"
if exist "%MANAGED%" goto managed
py -3.12 -I -B "%~dp0launch.py"
goto check
:managed
"%MANAGED%" -I -B "%~dp0launch.py"
:check
if not errorlevel 1 exit /b 0
echo Hardware check stopped. No update was applied.
if not defined GITHUB_ACTIONS pause
exit /b 1
