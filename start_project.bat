@echo off
echo ========================================
echo   ForensicAI Platform - Startup Script
echo ========================================
echo.
echo [1/3] Setting up Python virtual environment...
cd /d %~dp0\backend
if not exist venv (
    python -m venv venv
    echo Virtual environment created.
)
call venv\Scripts\activate.bat
echo [2/3] Installing Python dependencies...
pip install -r requirements.txt
echo [3/3] Starting backend server...
start "ForensicAI Backend" cmd /k "cd /d %~dp0\backend && venv\Scripts\activate.bat && python run.py"
echo.
echo [Frontend] Installing Node dependencies and starting...
cd /d %~dp0\frontend
start "ForensicAI Frontend" cmd /k "npm install && npm run dev"
echo.
echo ========================================
echo   Application starting...
echo   Backend:  http://localhost:5000
echo   Frontend: http://localhost:5173
echo ========================================
echo.
pause
