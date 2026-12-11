@echo off
setlocal
cd /d "%~dp0"
title Stream Deck Controller

set "VENV=%~dp0.venv"
set "PY=%VENV%\Scripts\python.exe"

if exist "%VENV%\ready.txt" goto run

set "BASE="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "BASE=py -3"
if defined BASE goto setup
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "BASE=python"
if defined BASE goto setup

echo Python 3.10 or newer is needed.
echo Download it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
echo Then run this file again.
pause
exit /b 1

:setup
echo First start: installing what the app needs. This takes a minute or two...
%BASE% -m venv "%VENV%" || goto fail
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt && goto installed
echo Retrying with the Windows certificate store...
"%PY%" -m pip install --disable-pip-version-check --use-feature=truststore -r requirements.txt || goto fail

:installed
echo ok> "%VENV%\ready.txt"
echo Creating a "Stream Deck Controller" shortcut on your desktop...
set "ROOT=%~dp0"
powershell -NoProfile -Command "$q=[string][char]34; $d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Stream Deck Controller.lnk')); $s.TargetPath=$env:ROOT+'.venv\Scripts\pythonw.exe'; $s.Arguments=$q+$env:ROOT+'app\main.py'+$q; $s.WorkingDirectory=$env:ROOT+'app'; $s.IconLocation=$env:ROOT+'app\icon.ico'; $s.Save()"

:run
start "" "%VENV%\Scripts\pythonw.exe" "%~dp0app\main.py"
exit /b 0

:fail
echo.
echo Setup failed. Read the message above, then run this file again.
pause
exit /b 1
