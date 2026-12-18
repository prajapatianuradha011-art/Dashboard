@echo off
cd /d "%~dp0"
if not exist .venv py -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env (
  copy .env.example .env
  echo.
  echo A new .env file was created. Add your API keys to .env, then run run_windows.bat again.
  notepad .env
  pause
  exit /b
)
echo Starting Export Intelligence Dashboard at http://127.0.0.1:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
