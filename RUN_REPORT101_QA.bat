@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
python -m qa.report_igirdparity101_native --out QA_REPORT101_OUTPUT
set "QA_EXIT=%ERRORLEVEL%"
echo.
echo Result: QA_REPORT101_OUTPUT\QA_Report101_Result.json
if not "%QA_EXIT%"=="0" echo QA not passed. No installation or deployment was performed.
pause
exit /b %QA_EXIT%
