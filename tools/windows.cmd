@echo off
rem The files in the command folder call it: windows.cmd DEFAULT_ACTION [all^|local^|build^|start^|check^|dev^|doctor]
rem all needs only Python and Docker, the others Visual Studio Build Tools with C++.
chcp 65001 >nul
cd /d "%~dp0.."
set PYTHONUTF8=1
set "ACTION=%~2"
if "%ACTION%"=="" set "ACTION=%~1"
if "%ACTION%"=="all" goto build
where cl.exe >nul 2>nul && goto build
set "INSTALLER=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
if not exist "%INSTALLER%\vswhere.exe" goto build
pushd "%INSTALLER%"
for /f "usebackq delims=" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
popd
if defined VS call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
:build
rem The Microsoft Store puts a fake python into PATH, so every candidate must really start.
set "FOUND="
for %%p in (python py) do call :try %%p
for /d %%d in ("%APPDATA%\uv\python\cpython-3*" "%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do call :try "%%~d\python.exe"
if not defined FOUND echo Python 3.11 or newer is missing. Install it: winget install Python.Python.3.13
if not defined FOUND set "STATUS=1"
if not defined FOUND goto result
"%FOUND%" tools\project.py %ACTION%
set "STATUS=%ERRORLEVEL%"
:result
echo.
if "%STATUS%"=="0" (echo Done. The files are in the build folder.) else (echo Failed. The reason is above.)
if "%~2"=="" if not defined CI pause
exit /b %STATUS%

:try
if defined FOUND exit /b
%1 -c "import tomllib" >nul 2>nul
if not errorlevel 1 set "FOUND=%~1"
exit /b
