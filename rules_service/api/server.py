#rules_service/api/server.py
"""Server entrypoint for rules service"""
import uvicorn
import os
import sys
import logging
from rules_service.api.app import app
from rules_service.config.settings import settings

logger = logging.getLogger(__name__)


def run():
    """Démarre le serveur FastAPI"""
    reload = "--reload" in sys.argv
    workers = int(os.getenv("UVICORN_WORKERS", "1"))
    
    logger.info(f"Starting Rules Service on {settings.HOST}:{settings.PORT}")
    logger.info(f"API Documentation: http://{settings.HOST}:{settings.PORT}/docs")
    logger.info(f"Admin Interface: http://{settings.HOST}:{settings.PORT}/")
    
    uvicorn.run(
        "rules_service.api.app:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=reload,
        log_level=settings.LOG_LEVEL.lower(),
        workers=workers if not reload else 1,
    )


if __name__ == "__main__":
    run()