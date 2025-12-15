# email_service/api/server.py
"""
Script de démarrage du serveur FastAPI
"""
import uvicorn
import logging
import sys
import os

from email_service.api.app import app
from email_service.config.settings import settings

logger = logging.getLogger(__name__)


def run_server(
    host: str = "0.0.0.0",
    port: int = 8000,
    reload: bool = False,
    log_level: str = "info",
    workers: int = 1,
):
    """
    Démarre le serveur FastAPI
    """
    logger.info(f"Starting Email Service API at {host}:{port}")
    logger.info(f"API Documentation: http://{host}:{port}/docs")

    uvicorn.run(
        "email_service.api.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level=log_level,
        access_log=True,
        workers=workers if not reload else 1,
    )


if __name__ == "__main__":
    reload = "--reload" in sys.argv
    log_level = settings.LOG_LEVEL.lower()
    workers = int(os.getenv("UVICORN_WORKERS", "1"))

    run_server(
        host="0.0.0.0",
        port=8000,
        reload=reload,
        log_level=log_level,
        workers=workers,
    )