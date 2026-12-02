@echo off
setlocal
cd /d "%~dp0"
title Project MIA
if not exist mia_start.py goto missing_files
set "PYTHON=py -3.12"
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else 1)" >nul 2>&1
if not errorlevel 1 goto launch
set "PYTHON=py -3"
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else 1)" >nul 2>&1
if not errorlevel 1 goto launch
set "PYTHON=python"
%PYTHON% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) and sys.maxsize > 2**32 else 1)" >nul 2>&1
if errorlevel 1 goto missing_python
:launch
%PYTHON% mia_start.py --voice-only
if errorlevel 1 echo MIA reported an error. Review the messages above.
goto finish
:missing_files
echo Extract the entire MIA GitHub ZIP, not just this CMD file.
goto finish
:missing_python
echo Install 64-bit Python 3.12 from https://www.python.org/downloads/windows/
:finish
pause
endlocal
