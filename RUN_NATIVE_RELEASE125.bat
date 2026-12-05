@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
if defined CSP_QA_PYTHON goto run
if exist ".qa-runtime\Scripts\python.exe" (
    set "CSP_QA_PYTHON=%CD%\.qa-runtime\Scripts\python.exe"
    goto run
)
if defined VIRTUAL_ENV (
    set "CSP_QA_PYTHON=%VIRTUAL_ENV%\Scripts\python.exe"
    goto run
)
set "CSP_QA_PYTHON=python"
:run
"%CSP_QA_PYTHON%" -m qa.native_release125 %*
set "QA_EXIT=%ERRORLEVEL%"
echo Evidence: QA_NATIVE125_OUTPUT
if not "%QA_EXIT%"=="0" echo QA not passed. Production was not changed.
pause
exit /b %QA_EXIT%
