@echo off
rem Builds the application and opens it.
call "%~dp0..\tools\windows.cmd" start %*
exit /b %errorlevel%
