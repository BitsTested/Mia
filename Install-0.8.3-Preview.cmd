@echo off
setlocal
cd /d "%~dp0"
title MIA 0.8.3 Preview enrollment
if not exist mia_maintenance.py goto missing
if not exist mia_release.py goto missing
if exist .git goto missing
echo This is an OPTIONAL development preview, not a certified stable release.
echo Live recall, speech and handheld quality gates are not all passed.
echo Close MIA before proceeding. Local profiles will be backed up.
choice /C YN /M "Install MIA 0.8.3-dev and opt in to preview updates"
if errorlevel 2 goto finish
set "PYTHON=py -3.12"
%PYTHON% -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)" >nul 2>&1
if errorlevel 1 set "PYTHON=python"
%PYTHON% -c "import json; from pathlib import Path; from mia_release import API,installed_version,version_key; from mia_maintenance import request_bytes,stage_update; tag='v0.8.3-dev'; root=Path.cwd(); r=json.loads(request_bytes(API+'/releases/tags/'+tag,2097152)); c=json.loads(request_bytes(API+'/commits/'+tag,2097152)); valid=r.get('tag_name')==tag and r.get('draft') is False and r.get('prerelease') is True and version_key(installed_version(root))<version_key(tag[1:]); valid or __import__('sys').exit('Preview not published or not newer; no changes made.'); stage_update(root,target_sha=c['sha'],expected_version=tag[1:],expected_tree=c['commit']['tree']['sha'])"
if errorlevel 1 goto failed
echo Preview installation completed. Open your existing Project MIA shortcut.
goto finish
:missing
echo Place this CMD in the existing extracted MIA application folder. Do not use a Git checkout.
goto finish
:failed
echo Update did not complete. Check the reported error; do not overwrite files manually.
:finish
pause
endlocal
