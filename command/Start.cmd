@echo off
rem Opens the application, compiles it first if needed.
call "%~dp0..\tools\windows.cmd" start %*
exit /b %errorlevel%
