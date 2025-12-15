"""Configuration for the rules microservice"""
import os
from typing import List
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # MongoDB Configuration
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    MONGO_DB: str = os.getenv("MONGO_DB", "email_rules")
    RULES_COLLECTION: str = os.getenv("RULES_COLLECTION", "rules")
    
    # Email Service Integration (pour récupération des règles)
    EMAIL_SERVICE_URL: str = os.getenv("EMAIL_SERVICE_URL", "http://localhost:8000")
    EMAIL_SERVICE_API_KEY: str = os.getenv("API_KEY", "")
    
    # API Configuration
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    ALLOWED_ORIGINS: List[str] = [
        origin.strip()
        for origin in os.getenv("RULES_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    ]
    
    # Server
    HOST: str = os.getenv("RULES_HOST", "0.0.0.0")
    PORT: int = int(os.getenv("RULES_PORT", "8100"))


settings = Settings()

print(f"✅ Rules Service configuré:")
print(f"   - MongoDB: {settings.MONGO_URI}/{settings.MONGO_DB}")
print(f"   - Collection: {settings.RULES_COLLECTION}")
print(f"   - Server: {settings.HOST}:{settings.PORT}")
print(f"   - Email Service: {settings.EMAIL_SERVICE_URL}")