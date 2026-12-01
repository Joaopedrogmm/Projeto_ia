from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent

class Settings(BaseSettings):
    app_name: str = "Agente IA Escolar"
    secret_key: str = "troque-esta-chave-em-producao"
    access_token_minutes: int = 480
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    school_name: str = "Minha Escola"
    admin_user: str = "admin"
    admin_password: str = "admin123"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "school_agent.db"
DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)
