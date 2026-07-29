@echo off
setlocal

cd /d "%~dp0"
call run_app.bat --setup-only
exit /b %ERRORLEVEL%
