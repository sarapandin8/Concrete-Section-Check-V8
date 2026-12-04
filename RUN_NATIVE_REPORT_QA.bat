@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
rem Use the existing activated Python environment, or the local .venv.
if not defined CSP_QA_PYTHON if defined VIRTUAL_ENV set "CSP_QA_PYTHON=%VIRTUAL_ENV%\Scripts\python.exe"
if not defined CSP_QA_PYTHON (
    if exist ".venv\Scripts\python.exe" (
        set "CSP_QA_PYTHON=%CD%\.venv\Scripts\python.exe"
    ) else (
        set "CSP_QA_PYTHON=python"
    )
)
"%CSP_QA_PYTHON%" -m qa.native_report_gate %*
set "QA_EXIT=%ERRORLEVEL%"
echo.
echo QA outputs: QA_NATIVE_REPORT_OUTPUT
if not "%QA_EXIT%"=="0" echo QA not passed. No installation or deployment was performed.
pause
exit /b %QA_EXIT%
