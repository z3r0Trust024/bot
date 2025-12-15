"""Modèles de données du microservice email"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from .email import Email, EmailAddress, EmailMetadata, EmailPriority, EmailStatus
from .task import Task, TaskType, TaskMode, TaskStatus

class SyncResult(BaseModel):
    """Résultat d'une synchronisation d'emails"""
    sync_start: datetime
    sync_end: datetime
    total_emails: int
    new_emails: int
    updated_emails: int
    failed_emails: int
    matched_emails: int = 0  # NOUVEAU: emails qui correspondent aux règles
    filtered_emails: int = 0  # NOUVEAU: emails filtrés (non stockés)
    sync_status: str  # 'success', 'partial', 'failed'
    error_messages: List[str] = []

class EmailSearchFilter(BaseModel):
    """Modèle pour les filtres de recherche d'emails"""
    query: Optional[str] = None
    from_email: Optional[str] = None
    from_domain: Optional[str] = None
    to_email: Optional[str] = None
    subject: Optional[str] = None
    status: Optional[EmailStatus] = None
    priority: Optional[EmailPriority] = None
    labels: Optional[List[str]] = None
    folder: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    has_attachments: Optional[bool] = None
    limit: int = 50
    offset: int = 0


class EmailBatchResponse(BaseModel):
    """Modèle pour la réponse de traitement par batch"""
    emails: List[Email]
    total: int
    limit: int
    offset: int


class IMAPSyncConfig(BaseModel):
    """Configuration pour la synchronisation IMAP"""
    max_emails: int = 200
    batch_size: int = 50
    mark_as_read: bool = False
    search_criteria: str = "ALL"
    imap_server: str = "imap.gmail.com"
    imap_port: int = 993
    ssl_enabled: bool = True
    timeout: int = 30


__all__ = [
    'Email',
    'EmailAddress',
    'EmailMetadata',
    'EmailStatus',
    'EmailPriority',
    'EmailSearchFilter',
    'EmailBatchResponse',
    'IMAPSyncConfig',
    'SyncResult',
    "Task",
    "TaskType",
    "TaskMode",
    "TaskStatus",
]