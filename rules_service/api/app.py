"""
FastAPI app pour rules_service refactorisé.
Ne fait QUE la gestion des règles (CRUD).
Pas d'exécution, pas de logique métier.
"""
import logging
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import FastAPI, HTTPException, Depends, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo import MongoClient

from fastapi.staticfiles import StaticFiles
import os
from rules_service.config.settings import settings
from shared.models.rule import Rule, RuleCreate, RuleUpdate
from rules_service.repository.rule_repository import RuleRepository

log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
logging.basicConfig(level=log_level)
logger = logging.getLogger(__name__)

# Global repository
rule_repo: Optional[RuleRepository] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Cycle de vie de l'application"""
    global rule_repo
    
    logger.info("Starting Rules Service...")
    
    # Initialiser le repository
    rule_repo = RuleRepository()
    
    logger.info(f"Connected to MongoDB: {settings.MONGO_URI}")
    logger.info("Rules Service started successfully")
    
    yield
    
    # Nettoyage à l'arrêt
    logger.info("Shutting down Rules Service...")
    
    if rule_repo:
        rule_repo.close()
    
    logger.info("Rules Service stopped")


app = FastAPI(
    title="Rules Service API",
    description="Microservice pour la gestion des règles email",
    version="3.0.0",
    lifespan=lifespan,
)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_rule_repository() -> RuleRepository:
    """Dependency injection pour RuleRepository"""
    if rule_repo is None:
        raise HTTPException(status_code=503, detail="Rule repository not ready")
    return rule_repo


# ============================================================================
# ENDPOINTS DE BASE
# ============================================================================

@app.get("/health", tags=["Health"])
async def health_check():
    """Vérification de santé du service"""
    return {
        "status": "healthy",
        "service": "rules_service",
        "version": "3.0.0",
        "timestamp": datetime.utcnow().isoformat()
    }


# ============================================================================
# ENDPOINTS RULES
# ============================================================================

@app.get("/api/v1/rules", response_model=List[Rule], tags=["Rules"])
async def list_rules(
    bot_id: Optional[str] = Query(None, description="Filtrer par bot_id"),
    enabled: Optional[bool] = Query(None, description="Filtrer par état activé/désactivé"),
    rule_type: Optional[str] = Query(None, description="Filtrer par type de règle"),
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Liste toutes les règles avec filtres optionnels.
    """
    filters = {}
    if bot_id:
        filters["bot_id"] = bot_id
    if enabled is not None:
        filters["enabled"] = enabled
    if rule_type:
        filters["rule_type"] = rule_type
    
    return repository.list_rules(filters)


@app.post("/api/v1/rules", response_model=Rule, status_code=status.HTTP_201_CREATED, tags=["Rules"])
async def create_rule(
    rule_data: RuleCreate,
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Crée une nouvelle règle.
    """
    try:
        logger.info(f"Creating rule: {rule_data.name}")
        rule = repository.create_rule(rule_data)
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating rule: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/api/v1/rules/{rule_id}", response_model=Rule, tags=["Rules"])
async def get_rule(
    rule_id: str,
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Récupère une règle par son ID.
    """
    rule = repository.get_rule(rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@app.put("/api/v1/rules/{rule_id}", response_model=Rule, tags=["Rules"])
async def update_rule(
    rule_id: str,
    rule_data: RuleUpdate,
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Met à jour une règle existante.
    """
    try:
        rule = repository.update_rule(rule_id, rule_data)
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        return rule
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating rule: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.delete("/api/v1/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Rules"])
async def delete_rule(
    rule_id: str,
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Supprime une règle.
    """
    deleted = repository.delete_rule(rule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Rule not found")


@app.get("/api/v1/rules/by-bot/{bot_id}", response_model=List[Rule], tags=["Rules"])
async def get_rules_by_bot(
    bot_id: str,
    enabled: Optional[bool] = Query(True, description="Seulement les règles activées"),
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Récupère toutes les règles d'un bot.
    """
    filters = {"bot_id": bot_id}
    if enabled is not None:
        filters["enabled"] = enabled
    
    return repository.list_rules(filters)


# ============================================================================
# ENDPOINTS STATISTIQUES
# ============================================================================

@app.get("/api/v1/stats", tags=["Stats"])
async def get_service_stats(
    repository: RuleRepository = Depends(get_rule_repository)
):
    """
    Récupère les statistiques globales du service.
    """
    try:
        rule_stats = repository.get_rule_stats()
        
        return {
            "rules": rule_stats,
            "summary": {
                "total_rules": rule_stats.get("total", 0),
                "enabled_rules": rule_stats.get("enabled", 0),
                "disabled_rules": rule_stats.get("disabled", 0),
                "timestamp": datetime.utcnow().isoformat()
            }
        }
    except Exception as e:
        logger.error(f"Error getting service stats: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


# ============================================================================
# ENDPOINTS UTILITAIRES
# ============================================================================

@app.get("/api/v1/rule-types", tags=["Utils"])
async def get_rule_types():
    """
    Retourne les types de règles disponibles.
    """
    from shared.models.rule import RuleType
    
    return [
        {
            "id": rule_type.value,
            "name": rule_type.value.replace("_", " ").title(),
            "description": get_rule_type_description(rule_type)
        }
        for rule_type in RuleType
    ]


def get_rule_type_description(rule_type) -> str:
    """Retourne la description d'un type de règle"""
    descriptions = {
        RuleType.EVENT_DRIVEN: "Appliqué en temps réel sur les nouveaux emails",
        RuleType.BATCH_PROCESSING: "Appliqué par lot sur l'historique des emails"
    }
    return descriptions.get(rule_type, "Type de règle")


# ============================================================================
# GESTION DES ERREURS
# ============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Gestion des exceptions HTTP"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "message": exc.detail,
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Gestion des exceptions générales"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": "Internal server error",
            "path": request.url.path,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# Trouve le chemin absolu du dossier static dans rules_service
static_dir = os.path.join(os.path.dirname(__file__), "..", "static")

if os.path.isdir(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")
    print(f"✅ Dossier static servi depuis : {static_dir}")
else:
    print("⚠️ Dossier static non trouvé")