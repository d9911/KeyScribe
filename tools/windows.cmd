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
python tools\project.py %ACTION%
set "STATUS=%ERRORLEVEL%"
echo.
if "%STATUS%"=="0" (echo Done. The files are in the build folder.) else (echo Failed. The reason is above.)
if "%~2"=="" if not defined CI pause
exit /b %STATUS%
