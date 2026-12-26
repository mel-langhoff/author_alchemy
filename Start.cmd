@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 python -m venv .venv || goto fail
)
if exist wheels (
 ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links=wheels -r requirements.txt || goto fail
)
if exist speech_wheels (
 ".venv\Scripts\python.exe" -c "import pythoncom" >nul 2>&1
 if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links=speech_wheels pywin32==312
  if errorlevel 1 echo Read aloud is unavailable until the matching offline pywin32 wheel is installed.
 )
)
".venv\Scripts\python.exe" -m author_alchemy || goto fail
exit /b
:fail
echo Offline start failed. See OFFLINE.md for local prerequisites.
pause
