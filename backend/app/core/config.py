from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv 
import urllib

load_dotenv()

# Configuration settings loaded from the environment/.env file.
class Settings(BaseSettings):
    
    APP_NAME: str = "Grid Stock"
    ENV_STATE: str = "development"

    DB_HOST: str
    DB_PORT: int
    DB_PASSWORD: str
    DB_NAME: str
    DB_USER: str
        
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    REDIS_URL: str

    SMTP_SERVER: str
    SMTP_PORT: int
    SMTP_PASSWORD: str
    SMTP_USER: str
    SMTP_TO_EMAIL: str
    SMTP_FROM_EMAIL: str

    debug: bool = False

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

settings = Settings()