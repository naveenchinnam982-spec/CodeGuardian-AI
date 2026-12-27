@echo off
setlocal enabledelayedexpansion

title CodeGuardian AI - Local Launcher
echo ============================================================
echo   CodeGuardian AI - Local Development Launcher
echo ============================================================
echo.

set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    pause
    exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not on PATH.
    pause
    exit /b 1
)

if not exist "%BACKEND_DIR%\.venv\Scripts\python.exe" (
    echo [INFO] Creating Python virtual environment in backend\.venv...
    python -m venv "%BACKEND_DIR%\.venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [INFO] Installing backend dependencies...
    "%BACKEND_DIR%\.venv\Scripts\pip.exe" install -r "%BACKEND_DIR%\requirements.txt"
    if errorlevel 1 (
        echo [ERROR] Failed to install backend dependencies.
        pause
        exit /b 1
    )
)

if not exist "%BACKEND_DIR%\.env" (
    echo [WARN] backend\.env not found. Copying from .env.example...
    copy /Y "%BACKEND_DIR%\.env.example" "%BACKEND_DIR%\.env" >nul
    echo [WARN] Edit backend\.env to set GEMINI_API_KEY for AI-powered code reviews.
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [INFO] Installing frontend dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install
    popd
)

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo [INFO] Starting FastAPI backend on http://localhost:8000 ...
    start "CodeGuardian Backend" cmd /k "cd /d ""%BACKEND_DIR%"" && .venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
) else (
    echo [INFO] Port 8000 is already listening; skipping duplicate backend launch.
)

netstat -ano | findstr ":5173 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 (
    echo [INFO] Starting React frontend on http://localhost:5173 ...
    start "CodeGuardian Frontend" cmd /k "cd /d ""%FRONTEND_DIR%"" && npm run dev"
) else (
    echo [INFO] Port 5173 is already listening; skipping duplicate frontend launch.
)

echo.
echo ============================================================
echo   Frontend: http://localhost:5173
echo   Backend:  http://localhost:8000
echo   API Docs: http://localhost:8000/docs
echo ============================================================
echo.
pause
