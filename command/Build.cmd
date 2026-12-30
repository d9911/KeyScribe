@echo off
rem Builds the files for Windows, macOS and Linux into build.
call "%~dp0..\tools\windows.cmd" all %*
exit /b %errorlevel%
