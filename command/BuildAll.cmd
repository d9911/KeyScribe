@echo off
rem Builds the files for every system into build. Windows and Linux are built in Docker.
call "%~dp0..\tools\windows.cmd" all %*
exit /b %errorlevel%
