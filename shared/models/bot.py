#shared/models/bot.py
"""
Modèle Bot partagé entre tous les microservices.
Un Bot représente une instance autonome de traitement d'emails.
"""
from enum import Enum
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from bson import ObjectId


class BotStatus(str, Enum):
    """Énumération des statuts d'un bot"""
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class BotType(str, Enum):
    """Types de bots disponibles"""
    EMAIL_MONITOR = "email_monitor"
    EMAIL_PROCESSOR = "email_processor"
    EMAIL_RESPONDER = "email_responder"
    CUSTOM = "custom"


class NotificationMethod(str, Enum):
    """Méthodes de notification disponibles"""
    WEBSOCKET = "websocket"
    SLACK = "slack"
    EMAIL = "email"
    WEBHOOK = "webhook"
    NONE = "none"


class BotNotification(BaseModel):
    """Configuration des notifications pour un bot"""
    enabled: bool = True
    methods: List[NotificationMethod] = Field(default_factory=list)
    slack_webhook_url: Optional[str] = None
    email_address: Optional[EmailStr] = None
    webhook_url: Optional[str] = None


class BotStats(BaseModel):
    """Statistiques d'exécution d'un bot"""
    total_emails_processed: int = 0
    total_rules_matched: int = 0
    total_actions_executed: int = 0
    last_execution_time: Optional[datetime] = None
    avg_execution_time_ms: float = 0.0
    error_count: int = 0
    success_rate: float = 100.0


class Bot(BaseModel):
    """
    Modèle complet d'un Bot.
    Un bot est une instance autonome qui exécute des règles sur des emails.
    """
    # Identifiant
    id: Optional[str] = Field(default=None, alias="_id")
    
    # Informations de base
    name: str
    description: Optional[str] = None
    bot_type: BotType = BotType.EMAIL_MONITOR
    owner_id: str = Field(default="system")  # ID de l'utilisateur/propriétaire
    
    # Configuration
    status: BotStatus = BotStatus.STOPPED
    enabled: bool = True
    notification_config: BotNotification = Field(default_factory=BotNotification)
    
    # Références
    rule_ids: List[str] = Field(default_factory=list)  # IDs des règles associées
    email_account_id: Optional[str] = None  # Référence au compte email
    
    # Métadonnées
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_started_at: Optional[datetime] = None
    last_stopped_at: Optional[datetime] = None
    last_error_at: Optional[datetime] = None
    
    # Statistiques
    stats: BotStats = Field(default_factory=BotStats)
    
    # Configuration d'exécution
    execution_config: Dict[str, Any] = Field(default_factory=lambda: {
        "batch_size": 50,
        "retry_count": 3,
        "timeout_seconds": 30,
        "concurrent_processing": False
    })
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
    
    def is_active(self) -> bool:
        """Vérifie si le bot est actif (RUNNING ou PAUSED)"""
        return self.status in [BotStatus.RUNNING, BotStatus.PAUSED]
    
    def can_start(self) -> bool:
        """Vérifie si le bot peut être démarré"""
        return self.status == BotStatus.STOPPED and self.enabled and len(self.rule_ids) > 0
    
    def to_dict(self) -> dict:
        """Convertit le bot en dictionnaire pour MongoDB"""
        data = self.model_dump(by_alias=True, exclude_none=True)
        if "id" in data:
            data.pop("id")
        return data


class BotCreate(BaseModel):
    """Modèle pour la création d'un bot"""
    name: str
    description: Optional[str] = None
    bot_type: BotType = BotType.EMAIL_MONITOR
    owner_id: str = "system"
    tags: List[str] = Field(default_factory=list)
    notification_config: Optional[BotNotification] = None
    email_account_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BotUpdate(BaseModel):
    """Modèle pour la mise à jour d'un bot"""
    name: Optional[str] = None
    description: Optional[str] = None
    bot_type: Optional[BotType] = None
    status: Optional[BotStatus] = None
    enabled: Optional[bool] = None
    tags: Optional[List[str]] = None
    notification_config: Optional[BotNotification] = None
    email_account_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    execution_config: Optional[Dict[str, Any]] = None


class BotResponse(BaseModel):
    """Réponse API pour un bot (avec relations résolues)"""
    bot: Bot
    rules: List[Dict[str, Any]] = Field(default_factory=list)
    stats: Dict[str, Any] = Field(default_factory=dict)


class BotExecutionLog(BaseModel):
    """Journal d'exécution d'un bot"""
    id: Optional[str] = Field(default=None, alias="_id")
    bot_id: str
    execution_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str  # "success", "error", "partial"
    emails_processed: int = 0
    rules_executed: int = 0
    actions_performed: int = 0
    error_message: Optional[str] = None
    duration_ms: Optional[float] = None
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}