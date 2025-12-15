""" Modèle métier Task (Phase 1)

Ce fichier introduit explicitement le concept de Task comme agrégat racine.
Aucune logique IMAP ou d'exécution n'est incluse à ce stade. 
""" 
from enum import Enum
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator

class TaskType(str, Enum):
    SEARCH = "search"
    WATCH = "watch"

class TaskMode(str, Enum):
    ONE_SHOT = "one_shot"
    CONTINUOUS = "continuous"

class TaskStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    COMPLETED = "completed"
    FAILED = "failed"
    ERROR = "error"  # NOUVEAU: pour compatibilité avec les anciennes données

class Task(BaseModel):
    task_id: str
    name: Optional[str] = None

    type: TaskType
    mode: TaskMode
    status: TaskStatus = TaskStatus.CREATED

    # 🔥 CORRECTION MAJEURE
    params: Dict[str, Any] = Field(default_factory=dict)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    last_activity_at: Optional[datetime] = None

    result_summary: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None

    @field_validator('status', mode='before')
    @classmethod
    def validate_status(cls, v):
        """Valide et convertit les anciens statuts 'error' en 'failed' pour la compatibilité"""
        if v == "error":
            return "failed"
        return v

    class Config:
        use_enum_values = True