@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================================
echo  AI-Powered Predictive Maintenance System for IoT Devices
echo  Startup script (Windows)
echo ============================================================

REM ---- 1. Check Python -------------------------------------------------
where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python was not found on PATH. Install Python 3.12+ from python.org
  pause
  exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [1/6] Python found: %PYVER%

REM ---- 2. Isolated environment ----------------------------------------
if not exist ".venv\Scripts\activate.bat" (
  echo [2/6] Creating isolated virtual environment .venv ...
  python -m venv .venv
  if errorlevel 1 ( echo [ERROR] venv creation failed & pause & exit /b 1 )
) else (
  echo [2/6] Reusing existing .venv
)
call .venv\Scripts\activate.bat

REM ---- 3. Dependencies --------------------------------------------------
python -c "import flask, sklearn, pandas, matplotlib, seaborn, joblib" >nul 2>nul
if errorlevel 1 (
  echo [3/6] Installing dependencies from requirements.txt ...
  python -m pip install --upgrade pip >nul
  python -m pip install -r requirements.txt
  if errorlevel 1 ( echo [ERROR] Dependency installation failed & pause & exit /b 1 )
) else (
  echo [3/6] Dependencies already installed
)

REM ---- 4. Dataset -------------------------------------------------------
if not exist "data\raw\ai4i2020.csv" (
  echo [4/6] Downloading AI4I 2020 dataset from UCI ...
  python scripts\download_dataset.py
) else (
  echo [4/6] Dataset present
)

REM ---- 5. Model + database ---------------------------------------------
if not exist "models\failure_prediction_pipeline.joblib" (
  echo [5/6] Training models (first run only, ~30 s) ...
  python scripts\prepare_data.py
  python -m src.training.train
) else (
  echo [5/6] Trained model present
)
python scripts\init_db.py

REM ---- 6. Start the web application ------------------------------------
echo [6/6] Starting the application ...
echo.
echo    Website : http://localhost:5000/
echo    API     : http://localhost:5000/api/health
echo    Guest   : click "Continue as Guest" on the login page
echo.
echo    Press Ctrl+C inside this window to stop, or run STOP_APPLICATION.bat
echo ============================================================
start "" "http://localhost:5000/"
python -m backend.app

pause
