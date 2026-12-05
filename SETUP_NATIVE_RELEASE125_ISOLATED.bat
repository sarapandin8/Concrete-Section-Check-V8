@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo Optional isolated QA setup. Requires Python 3.12 and access to package index.
echo No production installation or deployment is modified.
choice /C YN /M "Install requirements into local .qa-runtime"
if errorlevel 2 exit /b 2
py -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)" >nul 2>&1
if errorlevel 1 goto failed
if not exist ".qa-runtime\Scripts\python.exe" (
    py -3.12 -m venv .qa-runtime
    if errorlevel 1 goto failed
)
set "CSP_QA_PYTHON=%CD%\.qa-runtime\Scripts\python.exe"
"%CSP_QA_PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
call RUN_NATIVE_RELEASE125.bat %*
exit /b %ERRORLEVEL%
:failed
echo Setup blocked. No changes to production.
pause
exit /b 2
