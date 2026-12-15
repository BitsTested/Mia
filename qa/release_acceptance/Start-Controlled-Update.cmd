@echo off
setlocal
py -3.12 "%~dp0controlled_update.py" %*
if errorlevel 1 pause
