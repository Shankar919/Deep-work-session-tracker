@echo off
echo Starting backend...
if exist env\Scripts\activate.bat call env\Scripts\activate.bat
echo Applying database migrations...
python -m alembic upgrade head
if errorlevel 1 (
    echo Database migration failed. Resolve the error above before starting the backend.
    pause
    exit /b 1
)
start "Deep Work Backend" cmd /k "python main.py"

echo Starting frontend...
cd frontend
start "Deep Work Frontend" cmd /k "npm.cmd start"
