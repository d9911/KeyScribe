@echo off
rem Pass the Visual Studio build environment to the next steps of the job.
pushd "%ProgramFiles(x86)%\Microsoft Visual Studio\Installer" || exit /b 1
for /f "usebackq delims=" %%i in (`vswhere.exe -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
popd
if not defined VS exit /b 1
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 1
where rc.exe cl.exe dumpbin.exe || exit /b 1
>>"%GITHUB_ENV%" echo PATH=%PATH%
>>"%GITHUB_ENV%" echo INCLUDE=%INCLUDE%
>>"%GITHUB_ENV%" echo LIB=%LIB%
>>"%GITHUB_ENV%" echo LIBPATH=%LIBPATH%
