@echo off
REM Double-click this file to open the dsh command-line chat.
REM It automatically switches to the folder containing this script,
REM so the .env file and the dsh package are always found.
cd /d "%~dp0"
python -m dsh
echo.
echo Chat closed. If you saw an error, check that .env exists and python is installed.
pause
