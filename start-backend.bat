@echo off
cd /d "%~dp0backend"
if not exist venv (
  python -m venv venv
  call venv\Scripts\python.exe -m pip install -r requirements.txt
)
call venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
