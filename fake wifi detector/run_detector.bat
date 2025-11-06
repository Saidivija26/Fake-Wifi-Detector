@echo off
echo Starting Fake WiFi Detector...

REM Check for admin rights
net session >nul 2>&1
if %errorLevel% == 0 (
    echo Running with administrator privileges
) else (
    echo This application requires administrator privileges
    echo Please right-click and select "Run as administrator"
    pause
    exit /b 1
)

REM Create and activate virtual environment if it doesn't exist
if not exist ".venv" (
    echo Creating Python virtual environment...
    python -m venv .venv
)

REM Activate virtual environment
call .venv\Scripts\activate

REM Install requirements
echo Installing requirements...
pip install -r requirements.txt

REM Set environment variables
set DATABASE_URL=sqlite:///./wifi_scans.db
set PYTHONPATH=%CD%

REM Start the backend server
echo Starting backend server...
start cmd /k "cd backend && python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

REM Wait a moment for the backend to start
timeout /t 2 > nul

REM Start a simple HTTP server for the frontend
echo Starting frontend server...
start cmd /k "cd frontend && python -m http.server 5500"

REM Open the application in the default browser
timeout /t 2 > nul
start http://localhost:5500/

echo.
echo Fake WiFi Detector is running!
echo Backend API: http://localhost:8000
echo Frontend UI: http://localhost:5500
echo.
echo Press any key to close all servers...
pause > nul

REM Clean up
taskkill /F /IM cmd.exe /FI "WINDOWTITLE eq *python*"