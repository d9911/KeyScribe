@echo off
rem Builds the files for this system and opens the installer.
call "%~dp0..\tools\windows.cmd" local %*
exit /b %errorlevel%
