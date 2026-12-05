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
"%CSP_QA_PYTHON%" -m qa.igird_endcapacity132_launcher %*
set "QA_EXIT=%ERRORLEVEL%"
echo ENDCAPACITY132 launcher exit: %QA_EXIT%. No production deployment was modified.
pause
exit /b %QA_EXIT%
