@echo off
setlocal EnableExtensions

cd /d "%~dp0"

set "APP_MODULE=intraday_trend_navigator"
set "VENV_PY=.venv\Scripts\python.exe"
set "PYTHON_CMD="
set "SETUP_ONLY="

if /I "%~1"=="--setup-only" set "SETUP_ONLY=1"

if exist "%VENV_PY%" goto InstallDependencies

call :FindPython
if not defined PYTHON_CMD goto NoPython

echo Checking Python version...
%PYTHON_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 goto BadPython

if not exist ".venv" (
    echo Creating virtual environment...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto VenvFailed
)

if not exist "%VENV_PY%" goto VenvFailed

:InstallDependencies
echo Installing/updating required Python libraries...
"%VENV_PY%" -m pip install --upgrade pip
if errorlevel 1 goto PipFailed

"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto PipFailed

"%VENV_PY%" -m pip install -e .
if errorlevel 1 goto PipFailed

if defined SETUP_ONLY (
    echo.
    echo Setup complete. Run the app with run_app.bat
    exit /b 0
)

echo.
echo Starting AI Intraday Trend Navigator...
"%VENV_PY%" -m %APP_MODULE%
if errorlevel 1 goto RunFailed
exit /b 0

:FindPython
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=python"
        exit /b 0
    )
)

where python3 >nul 2>nul
if not errorlevel 1 (
    python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=python3"
        exit /b 0
    )
)

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=py -3"
        exit /b 0
    )

    py -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=py"
        exit /b 0
    )
)

exit /b 0

:NoPython
echo.
echo Python 3.10 or newer was not found.
echo Install Python from https://www.python.org/downloads/windows/
echo During install, check "Add python.exe to PATH", then reopen this terminal.
echo.
pause
exit /b 1

:BadPython
echo.
echo Python 3.10 or newer is required.
echo Install Python 3.12 from https://www.python.org/downloads/windows/
echo.
pause
exit /b 1

:VenvFailed
echo.
echo Could not create the virtual environment.
echo Confirm Python is installed correctly, then try run_app.bat again.
echo.
pause
exit /b 1

:PipFailed
echo.
echo Library installation failed.
echo Check your internet connection and try run_app.bat again.
echo.
pause
exit /b 1

:RunFailed
echo.
echo The app stopped with an error.
echo Review the message above, then try run_app.bat again.
echo.
pause
exit /b 1

