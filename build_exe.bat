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
  --windowed ^
  --name "AI Intraday Trend Navigator" ^
  --paths src ^
  src\intraday_trend_navigator\__main__.py

echo.
echo Build complete. Check the dist folder.
