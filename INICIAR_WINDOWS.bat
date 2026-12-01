@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv (
  echo Criando ambiente virtual...
  python -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env >nul
echo.
echo Abrindo Agente IA Escolar em http://localhost:8000
echo Login inicial: admin / admin123
start "" http://localhost:8000
uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
