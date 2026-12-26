@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 python -m venv .venv || goto fail
)
if not exist ".venv\alpha-ready" (
 ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
 echo done > ".venv\alpha-ready"
)
".venv\Scripts\python.exe" -m author_alchemy || goto fail
exit /b
:fail
echo Setup or launch failed. Check the message above.
pause
