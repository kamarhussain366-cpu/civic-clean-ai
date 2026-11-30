@echo off
echo ====================================================
echo Starting Civic Clean AI - FastAPI Backend Server
echo ====================================================
cd /d "%~dp0"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
pause
