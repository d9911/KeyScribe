@echo off
rem The files in the command folder call it: windows.cmd DEFAULT_ACTION [all^|start^|check^|dev^|build^|doctor]
rem windows.ps1 finds the tools; the window stays open to read the result.
setlocal
chcp 65001 >nul
set "ACTION=%~2"
if "%ACTION%"=="" set "ACTION=%~1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows.ps1" %ACTION%
set "RESULT=%ERRORLEVEL%"
echo.
if "%RESULT%"=="0" (echo Done.) else (echo Failed. The reason is above.)
if "%ACTION%"=="start" if "%RESULT%"=="0" exit /b 0
if "%~2"=="" if not defined CI pause
exit /b %RESULT%
