@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
rem Optional: installs dependencies into an isolated QA venv only.
rem Requires existing Python 3.12, internet access and disk write permission.
echo This optional command creates .qa-runtime and installs requirements.txt.
echo It does not modify the installed app, deploy, or change system Python.
choice /C YN /M "Install dependencies into the isolated QA environment"
if errorlevel 2 exit /b 2
where py >nul 2>&1
if errorlevel 1 goto :no_python
py -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)" >nul 2>&1
if errorlevel 1 goto :no_python
if not exist ".qa-runtime\Scripts\python.exe" (
    py -3.12 -m venv .qa-runtime
    if errorlevel 1 goto :setup_failed
)
set "CSP_QA_PYTHON=%CD%\.qa-runtime\Scripts\python.exe"
"%CSP_QA_PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto :setup_failed
"%CSP_QA_PYTHON%" -m pip check
if errorlevel 1 goto :setup_failed
call RUN_NATIVE_REPORT_QA.bat %*
exit /b %ERRORLEVEL%
:no_python
echo Python 3.12 launcher or installation not found. No installation attempted.
pause
exit /b 2
:setup_failed
echo Isolated environment setup failed. Production app was not changed.
pause
exit /b 2
