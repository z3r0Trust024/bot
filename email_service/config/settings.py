"""Configuration centralisée du microservice email"""
import os
from typing import Optional, List
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Configuration globale du microservice"""
    
    # IMAP Configuration
    IMAP_SERVER: str = os.getenv('IMAP_SERVER', 'imap.gmail.com')
    IMAP_PORT: int = int(os.getenv('IMAP_PORT', '993'))
    IMAP_USE_SSL: bool = os.getenv('IMAP_USE_SSL', 'True').lower() == 'true'
    IMAP_TIMEOUT: int = int(os.getenv('IMAP_TIMEOUT', '30'))
    IMAP_MAX_RETRIES: int = int(os.getenv('IMAP_MAX_RETRIES', '3'))
    IMAP_RETRY_DELAY: float = float(os.getenv('IMAP_RETRY_DELAY', '2.0'))
    
    # Email Credentials
    EMAIL_ADDRESS: str = os.getenv('EMAIL_GMAIL', '')
    EMAIL_PASSWORD: str = os.getenv('PASSWORD_GMAIL', '')
    
    # MongoDB Configuration (standardisé)
    MONGO_URI: str = os.getenv('MONGO_URI', 'mongodb://localhost:27017')
    MONGO_DB: str = os.getenv('MONGO_DB', 'email_intelligence')
    MONGO_COLLECTION: str = os.getenv('EMAILS_COLLECTION', 'emails')
    MONGO_CONNECT_TIMEOUT_MS: int = int(os.getenv('MONGO_CONNECT_TIMEOUT_MS', '5000'))
    
    # Redis Configuration
    REDIS_URL: str = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    REDIS_STREAM_NAME: str = os.getenv('REDIS_STREAM_NAME', 'email_events')
    REDIS_MAX_LEN: int = int(os.getenv('REDIS_MAX_LEN', '10000'))
    REDIS_CONNECT_TIMEOUT: int = int(os.getenv('REDIS_CONNECT_TIMEOUT', '5'))
    
    # Sync Configuration
    MAX_EMAILS: int = int(os.getenv('MAX_EMAILS', '0'))
    BATCH_SIZE: int = int(os.getenv('BATCH_SIZE', '50'))
    MARK_AS_READ: bool = os.getenv('MARK_AS_READ', 'False').lower() == 'true'
    SEARCH_CRITERIA: str = os.getenv('SEARCH_CRITERIA', 'ALL')
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')
    
    # Connection Pool Configuration
    USE_IMAP_POOL: bool = os.getenv('USE_IMAP_POOL', 'True').lower() == 'true'
    IMAP_POOL_SIZE: int = int(os.getenv('IMAP_POOL_SIZE', '3'))
    IMAP_POOL_IDLE_TIME: int = int(os.getenv('IMAP_POOL_IDLE_TIME', '180'))
    IMAP_POOL_LIFETIME: int = int(os.getenv('IMAP_POOL_LIFETIME', '1800'))
    
    # API Protection / CORS
    API_KEY: str = os.getenv('API_KEY', '')
    ALLOWED_ORIGINS: list[str] = (
        [origin.strip() for origin in os.getenv('ALLOWED_ORIGINS', '').split(',') if origin.strip()]
    )
    
    # Rules Service Integration (NOUVEAU)
    RULES_SERVICE_URL: str = os.getenv('RULES_SERVICE_URL', 'http://localhost:8100')
    RULES_SERVICE_API_KEY: str = os.getenv('RULES_SERVICE_API_KEY', '')
    
    # Task Configuration (NOUVEAU)
    TASK_RULE_FILTER_ENABLED: bool = os.getenv('TASK_RULE_FILTER_ENABLED', 'True').lower() == 'true'
    TASK_DEFAULT_BOT_ID: str = os.getenv('TASK_DEFAULT_BOT_ID', 'default')


# Instance globale
settings = Settings()

# Avertissements
if not settings.EMAIL_ADDRESS or not settings.EMAIL_PASSWORD:
    print("⚠️  EMAIL_ADDRESS / EMAIL_PASSWORD manquants dans les variables d'environnement.")

if not settings.API_KEY:
    print("⚠️  API_KEY manquant : l'API n'est pas protégée.")

print(f"✅ Configuration chargée.")
print(f"   - Pool IMAP: {'activé' if settings.USE_IMAP_POOL else 'désactivé'}")
print(f"   - Rules Service: {settings.RULES_SERVICE_URL}")
print(f"   - Rule Filtering: {'activé' if settings.TASK_RULE_FILTER_ENABLED else 'désactivé'}")