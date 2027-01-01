@echo off
setlocal
set "MANAGED=%LOCALAPPDATA%\Project MIA\Python312\python.exe"
if defined GITHUB_ACTIONS if defined pythonLocation set "MANAGED=%pythonLocation%\python.exe"
if defined LOCALAPPDATA if exist "%MANAGED%" goto managed
py -3.12 -I -B "%~dp0controlled_update.py" %*
goto result
:managed
"%MANAGED%" -I -B "%~dp0controlled_update.py" %*
:result
if not errorlevel 1 exit /b 0
if /i not "%~1"=="--automate" pause
exit /b 1
