"""
Application FastAPI pour le microservice Email
Version simplifiée avec application directe des règles.
"""
from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    BackgroundTasks,
    Depends,
    status,
)
import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from fastapi.concurrency import run_in_threadpool
from contextlib import asynccontextmanager
from typing import Optional
import logging
from uuid import uuid4

from email_service.api.routes import EmailAPI
from email_service.models import (
    SyncResult,
    EmailBatchResponse,
    EmailSearchFilter,
    Email,
)
from email_service.config.settings import settings

# Task Engine
from email_service.repository.task_repository import TaskRepository
from email_service.services.task_manager import TaskManager
from email_service.models.task import Task, TaskType, TaskStatus, TaskMode
from email_service.services.imap_service import IMAPService
from email_service.services.imap_pool import IMAPConnectionPool


# -----------------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------------

log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
logging.basicConfig(level=log_level)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Sécurité API Key
# -----------------------------------------------------------------------------

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def api_key_auth(x_api_key: str = Depends(api_key_header)):
    if not settings.API_KEY:
        return
    if x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return x_api_key

# -----------------------------------------------------------------------------
# Cycle de vie de l'application
# -----------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Email Microservice...")
    
    # Initialiser les composants principaux
    email_api = EmailAPI()
    task_repository = TaskRepository()
    
    # Initialiser le pool de connexions IMAP
    connection_pool = None
    imap_service = None
    
    if settings.EMAIL_ADDRESS and settings.EMAIL_PASSWORD:
        # Utiliser le pool de connexions par défaut
        use_pool = settings.USE_IMAP_POOL
        
        if use_pool:
            connection_pool = IMAPConnectionPool(
                max_size=settings.IMAP_POOL_SIZE,
                max_idle_time=settings.IMAP_POOL_IDLE_TIME,
                max_lifetime=settings.IMAP_POOL_LIFETIME,
                email=settings.EMAIL_ADDRESS,
                password=settings.EMAIL_PASSWORD
            )
            connection_pool.start()
            logger.info("IMAP connection pool initialized")
        else:
            # Mode legacy: service IMAP direct
            imap_service = IMAPService(
                email=settings.EMAIL_ADDRESS,
                password=settings.EMAIL_PASSWORD,
            )
            logger.info("Direct IMAP service initialized")
    
    # Task Manager avec support du pool
    task_manager = TaskManager(
        task_repository=task_repository,
        email_api=email_api,
        imap_service=imap_service,
        use_connection_pool=bool(connection_pool)
    )
    
    # Nettoyage des tâches RUNNING après redémarrage
    task_manager.load_tasks()
    
    # Stocker les instances dans l'état de l'application
    app.state.email_api = email_api
    app.state.task_repository = task_repository
    app.state.task_manager = task_manager
    app.state.connection_pool = connection_pool
    app.state.imap_service = imap_service
    
    logger.info("Email Microservice started successfully")
    
    yield
    
    # Nettoyage à l'arrêt
    logger.info("Shutting down Email Microservice...")
    
    # Arrêter le TaskManager
    task_manager.shutdown()
    
    # Fermer l'API email
    email_api.close()
    
    # Arrêter le pool de connexions
    if connection_pool:
        connection_pool.stop()
    
    logger.info("Email Microservice shutdown complete")

# -----------------------------------------------------------------------------
# Création de l'application
# -----------------------------------------------------------------------------

app = FastAPI(
    title="Email Task Engine API",
    description="Moteur de tâches pour l'automatisation email avec règles intégrées",
    version="4.0.0",  # Version incrémentée
    lifespan=lifespan,
)

# -----------------------------------------------------------------------------
# Middleware CORS
# -----------------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# ENDPOINTS
# =============================================================================

@app.post("/api/v1/sync")
async def sync_emails(
    background_tasks: BackgroundTasks,
    from_domain: Optional[str] = Query(None),
    folder: Optional[str] = Query(None),
    bot_id: Optional[str] = Query(None, description="ID du bot pour filtrer les règles"),
    auth: str = Depends(api_key_auth),
):
    """
    Crée et démarre une Task SEARCH.
    """
    task_repository = app.state.task_repository
    task_manager = app.state.task_manager

    task = Task(
        task_id=str(uuid4()),
        type=TaskType.SEARCH,
        mode=TaskMode.ONE_SHOT,
        status=TaskStatus.CREATED,
        params={
            "from_domain": from_domain,
            "folder": folder,
            "bot_id": bot_id,  # NOUVEAU: stocker bot_id dans les params
        },
    )

    task_repository.create(task)

    background_tasks.add_task(task_manager.start_task, task.task_id)

    return {
        "task_id": task.task_id,
        "type": task.type,
        "status": task.status,
        "message": "SEARCH task created and started",
        "bot_id": bot_id,
    }

# -----------------------------------------------------------------------------

@app.post("/api/v1/sync/sync", response_model=SyncResult)
async def sync_emails_sync(
    from_domain: Optional[str] = Query(None),
    folder: Optional[str] = Query(None),
    bot_id: Optional[str] = Query(None, description="ID du bot pour filtrer les règles"),
    auth: str = Depends(api_key_auth),
):
    email_api = app.state.email_api
    return await run_in_threadpool(email_api.sync_emails, from_domain, folder, bot_id)

# -----------------------------------------------------------------------------

@app.get("/api/v1/emails", response_model=EmailBatchResponse)
async def search_emails(
    status: Optional[str] = Query(None),
    from_email: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    folder: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    auth: str = Depends(api_key_auth),
):
    email_api = app.state.email_api

    filter = EmailSearchFilter(
        status=status,
        from_email=from_email,
        query=query,
        folder=folder,
        limit=limit,
        offset=offset,
    )

    emails = email_api.search_emails(filter)
    total = email_api.count(filter.dict(exclude_none=True))

    return EmailBatchResponse(
        emails=emails,
        total=total,
        limit=limit,
        offset=offset,
    )

# -----------------------------------------------------------------------------

@app.get("/api/v1/emails/{email_id}", response_model=Email)
async def get_email(email_id: str, auth: str = Depends(api_key_auth)):
    email_api = app.state.email_api
    email = email_api.get_email(email_id)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")
    return email

# -----------------------------------------------------------------------------
# TASKS WATCH
# -----------------------------------------------------------------------------

@app.post("/api/v1/tasks/watch")
async def create_watch_task(
    background_tasks: BackgroundTasks,
    folder: Optional[str] = Query(None),
    poll_interval: int = Query(30, ge=5, le=3600),
    bot_id: Optional[str] = Query(None, description="ID du bot pour filtrer les règles"),
    auth: str = Depends(api_key_auth),
):
    task_repository = app.state.task_repository
    task_manager = app.state.task_manager

    task = Task(
        task_id=str(uuid4()),
        type=TaskType.WATCH,
        mode=TaskMode.CONTINUOUS,
        status=TaskStatus.CREATED,
        params={
            "folder": folder,
            "poll_interval": poll_interval,
            "bot_id": bot_id,  # NOUVEAU: stocker bot_id dans les params
        },
    )

    task_repository.create(task)

    background_tasks.add_task(task_manager.start_task, task.task_id)

    return {
        "task_id": task.task_id,
        "type": task.type,
        "status": task.status,
        "message": "WATCH task created and started",
        "bot_id": bot_id,
    }

# -----------------------------------------------------------------------------

@app.post("/api/v1/tasks/{task_id}/stop")
async def stop_task(task_id: str, auth: str = Depends(api_key_auth)):
    task_manager = app.state.task_manager
    task_manager.stop_task(task_id)

    return {
        "task_id": task_id,
        "status": "STOPPED",
    }

# -----------------------------------------------------------------------------

@app.get("/api/v1/tasks")
async def list_tasks(auth: str = Depends(api_key_auth)):
    task_repository = app.state.task_repository
    tasks = task_repository.list()
    return [task.dict() for task in tasks]

# -----------------------------------------------------------------------------
# ENDPOINTS RULES INTEGRATION
# -----------------------------------------------------------------------------

@app.get("/api/v1/rules/info", tags=["Rules"])
async def get_rules_info(auth: str = Depends(api_key_auth)):
    """
    Récupère des informations sur l'intégration avec rules_service.
    """
    from email_service.services.rule_applier import RuleApplier
    
    rule_applier = RuleApplier()
    
    return {
        "rules_service_url": settings.RULES_SERVICE_URL,
        "rule_filtering_enabled": settings.TASK_RULE_FILTER_ENABLED,
        "default_bot_id": settings.TASK_DEFAULT_BOT_ID,
        "cache_info": {
            "last_update": rule_applier.last_cache_update.isoformat() if rule_applier.last_cache_update else None,
            "cached_rules_count": len(rule_applier.rules_cache)
        }
    }

@app.get("/api/v1/rules/test-connection", tags=["Rules"])
async def test_rules_service_connection(auth: str = Depends(api_key_auth)):
    """
    Teste la connexion au rules_service.
    """
    import httpx
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            headers = {}
            if settings.RULES_SERVICE_API_KEY:
                headers["X-API-Key"] = settings.RULES_SERVICE_API_KEY
            
            response = await client.get(
                f"{settings.RULES_SERVICE_URL}/health",
                headers=headers
            )
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "✅ Connection to Rules Service successful",
                    "rules_service_url": settings.RULES_SERVICE_URL
                }
            else:
                return {
                    "success": False,
                    "message": f"❌ Cannot connect to Rules Service: {response.status_code}",
                    "rules_service_url": settings.RULES_SERVICE_URL
                }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error testing rules service connection: {str(e)}"
        )
    
# Ajouter cet endpoint dans la section des endpoints Rules Integration
@app.get("/api/v1/rules/status", tags=["Rules"])
async def get_rules_status(auth: str = Depends(api_key_auth)):
    """
    Récupère le statut de l'intégration avec rules_service.
    """
    from email_service.services.rule_applier import RuleApplier
    
    rule_applier = RuleApplier()
    
    return {
        "rules_service": {
            "url": settings.RULES_SERVICE_URL,
            "available": rule_applier.service_available
        },
        "rule_filtering": {
            "enabled": settings.TASK_RULE_FILTER_ENABLED,
            "default_bot_id": settings.TASK_DEFAULT_BOT_ID
        },
        "cache": {
            "rules_count": len(rule_applier.rules_cache),
            "last_update": rule_applier.last_cache_update.isoformat() if rule_applier.last_cache_update else None
        }
    }
# -----------------------------------------------------------------------------
# ENDPOINTS POOL DE CONNEXIONS
# -----------------------------------------------------------------------------

@app.get("/api/v1/system/pool-stats")
async def get_pool_stats(auth: str = Depends(api_key_auth)):
    """
    Récupère les statistiques du pool de connexions IMAP.
    """
    task_manager = app.state.task_manager
    stats = task_manager.get_pool_stats()
    
    if stats is None:
        raise HTTPException(
            status_code=404,
            detail="Connection pool not enabled"
        )
    
    return stats

@app.get("/api/v1/system/running-tasks")
async def get_running_tasks(auth: str = Depends(api_key_auth)):
    """
    Récupère les tâches en cours d'exécution.
    """
    task_manager = app.state.task_manager
    tasks = task_manager.get_running_tasks()
    
    return {
        "count": len(tasks),
        "tasks": [
            {
                "task_id": task_id,
                "type": task.type,
                "status": task.status,
                "started_at": task.started_at.isoformat() if task.started_at else None,
                "bot_id": task.params.get("bot_id") if task.params else None
            }
            for task_id, task in tasks.items()
        ]
    }

# -----------------------------------------------------------------------------
# HEALTH CHECK AMÉLIORÉ
# -----------------------------------------------------------------------------

@app.get("/health")
async def health_check():
    """
    Endpoint de vérification de santé amélioré.
    """
    status_info = {
        "status": "healthy",
        "service": "email_microservice",
        "version": "4.0.0",
        "timestamp": "now",
        "components": {}
    }
    
    # Vérifier les dépendances critiques
    try:
        # Vérifier MongoDB
        task_repo = app.state.task_repository
        if hasattr(task_repo, 'client'):
            task_repo.client.server_info()
            status_info["components"]["mongodb"] = "connected"
        
        # Vérifier le pool de connexions
        task_manager = app.state.task_manager
        pool_stats = task_manager.get_pool_stats()
        if pool_stats:
            status_info["components"]["imap_pool"] = pool_stats
        
        # Vérifier Rules Service
        import httpx
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                headers = {}
                if settings.RULES_SERVICE_API_KEY:
                    headers["X-API-Key"] = settings.RULES_SERVICE_API_KEY
                
                response = await client.get(
                    f"{settings.RULES_SERVICE_URL}/health",
                    headers=headers
                )
                status_info["components"]["rules_service"] = {
                    "connected": response.status_code == 200,
                    "url": settings.RULES_SERVICE_URL
                }
        except Exception as e:
            status_info["components"]["rules_service"] = {
                "connected": False,
                "error": str(e)
            }
        
    except Exception as e:
        status_info["status"] = "degraded"
        status_info["error"] = str(e)
        status_info["components"]["error"] = str(e)
    
    return status_info

# -----------------------------------------------------------------------------
# ERROR HANDLERS
# -----------------------------------------------------------------------------

@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": str(exc)},
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.exception("Unhandled exception")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"},
    )