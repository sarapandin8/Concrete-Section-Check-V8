@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
python -m qa.report_chartparity100_native --out QA_REPORT100_OUTPUT
set "QA_EXIT=%ERRORLEVEL%"
echo.
echo Result: QA_REPORT100_OUTPUT\QA_Report100_Result.json
if not "%QA_EXIT%"=="0" echo QA not passed. See the result JSON. No installation or deployment was performed.
pause
exit /b %QA_EXIT%
