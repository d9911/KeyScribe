@echo off
rem Formatting, Clippy and tests.
call "%~dp0..\tools\windows.cmd" check %*
exit /b %errorlevel%
