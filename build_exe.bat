@echo off
setlocal

if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
)

python -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    python -m pip install pyinstaller
)

python -m PyInstaller ^
  --noconfirm ^
  --name "AI Intraday Trend Navigator" ^
  --paths src ^
  --collect-data intraday_trend_navigator.app ^
  src\intraday_trend_navigator\__main__.py

if errorlevel 1 exit /b %ERRORLEVEL%

echo.
echo Build complete. Check the dist folder.
