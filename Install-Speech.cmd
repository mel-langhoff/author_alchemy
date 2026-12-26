@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Author Alchemy's Python environment was not found.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links=speech_wheels pywin32==312
if errorlevel 1 (
 echo This package includes the Windows 64-bit Python 3.14 wheel.
 pause
 exit /b 1
)
echo Local voice dependency installed.
pause
