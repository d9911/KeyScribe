@echo off
rem Windows: build the current code and open the installer.
rem Double click, or in a terminal: build.cmd [local^|build^|start^|dev^|doctor]
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set "ACTION=%~1"
if "%ACTION%"=="" set "ACTION=local"
where cl.exe >nul 2>nul && goto build
set "INSTALLER=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer"
if not exist "%INSTALLER%\vswhere.exe" goto build
pushd "%INSTALLER%"
for /f "usebackq delims=" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
popd
if defined VS call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
:build
python scripts\project.py %ACTION%
set "STATUS=%ERRORLEVEL%"
echo.
if "%STATUS%"=="0" (echo Done. The files are in the dist folder.) else (echo Failed. The reason is above.)
if "%~1"=="" pause
exit /b %STATUS%
