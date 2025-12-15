# email_service/api/config.py
"""
Configuration FastAPI pour développement et production
"""
from pydantic_settings import BaseSettings
from typing import Optional


class FastAPISettings(BaseSettings):
    """Configuration FastAPI"""
    
    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_TITLE: str = "Email Microservice API"
    API_VERSION: str = "1.0.0"
    
    # Mode
    DEBUG: bool = False
    
    # CORS
    CORS_ORIGINS: list = ["*"]
    
    class Config:
        env_file = ".env"


fastapi_settings = FastAPISettings()
