#shared/models/rule.py
"""Modèles de règles partagés entre microservices"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum
from bson import ObjectId

from .email import EmailEvent


class RuleType(str, Enum):
    """Type de règle pour déterminer le mode d'exécution"""
    EVENT_DRIVEN = "event_driven"  # Pour emails futurs (temps réel)
    BATCH_PROCESSING = "batch_processing"  # Pour emails passés (historique)


class SortBy(str, Enum):
    DATE_DESC = "date_desc"
    DATE_ASC = "date_asc"
    SYNCED_DESC = "synced_desc"
    SUBJECT = "subject"


class RuleCriteria(BaseModel):
    # === Critères classiques ===
    status: Optional[str] = None  # Changé de EmailStatus à str pour flexibilité
    folder: Optional[str] = "INBOX"
    from_email: Optional[str] = None
    from_name: Optional[str] = None
    to_email: Optional[str] = None
    cc_email: Optional[str] = None
    bcc_email: Optional[str] = None
    sender_domain: Optional[str] = None
    subject: Optional[str] = None
    body_contains: Optional[str] = None
    has_body_html: Optional[bool] = None

    # === Dates ===
    date_after: Optional[str] = Field(None, description="ISO date: 2025-01-01")
    date_before: Optional[str] = None
    synced_after: Optional[str] = None
    synced_before: Optional[str] = None

    # === Pièces jointes ===
    has_attachment: Optional[bool] = None
    attachment_filename: Optional[str] = None
    attachment_type: Optional[str] = None
    attachment_size_min: Optional[int] = None
    attachment_size_max: Optional[int] = None

    # === Thread & headers ===
    thread_id: Optional[str] = None
    message_id: Optional[str] = None
    in_reply_to: Optional[str] = None
    has_references: Optional[bool] = None
    label: Optional[str] = None
    header_key: Optional[str] = None
    header_value: Optional[str] = None

    # === Techniques ===
    id: Optional[str] = None
    imap_uid: Optional[str] = None
    sort_by: Optional[SortBy] = SortBy.DATE_DESC
    has_engagement: Optional[bool] = None
    min_size: Optional[int] = None
    search_criteria: Optional[str] = "ALL"
    unread_only: Optional[bool] = True
    max_results: Optional[int] = 50
    
    # === Pour batch processing ===
    process_existing: Optional[bool] = Field(
        default=False, 
        description="Traiter les emails existants lors de l'activation"
    )


class RuleActions(BaseModel):
    priority: Optional[str] = None  # Changé de EmailPriority à str
    status: Optional[str] = None  # Changé de EmailStatus à str
    add_labels: List[str] = Field(default_factory=list)
    remove_labels: List[str] = Field(default_factory=list)
    move_to_folder: Optional[str] = None
    mark_as_read: Optional[bool] = False
    
    # === Nouvelles actions pour bots ===
    send_notification: Optional[bool] = False
    notification_message: Optional[str] = None
    webhook_url: Optional[str] = None
    custom_action: Optional[Dict[str, Any]] = None


class Rule(BaseModel):
    """Modèle de règle partagé - MIS À JOUR avec bot_id"""
    id: Optional[str] = Field(default=None, alias="_id")
    
    # NOUVEAU: Référence au bot propriétaire
    bot_id: Optional[str] = Field(default=None, description="ID du bot propriétaire")
    
    name: str
    enabled: bool = True
    rule_type: RuleType = RuleType.EVENT_DRIVEN
    
    # Critères et actions
    criteria: RuleCriteria = Field(default_factory=RuleCriteria)
    actions: RuleActions = Field(default_factory=RuleActions)
    
    # Métadonnées
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    priority: int = 1  # Priorité d'exécution (1=haute, 10=basse)
    
    # Timestamps
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_executed: Optional[datetime] = None
    
    # Statistiques
    execution_count: int = 0
    match_count: int = 0
    error_count: int = 0
    
    # Configuration
    config: Dict[str, Any] = Field(default_factory=lambda: {
        "stop_on_match": False,
        "log_level": "info",
        "retry_on_fail": True
    })

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

    def matches(self, email: EmailEvent) -> bool:
        """
        Vérifie si un email correspond à la règle
        Compatible avec les deux modèles d'email
        """
        c = self.criteria
        
        # From email
        if c.from_email:
            email_from = email.from_email or (email.from_address.email if email.from_address else "")
            if c.from_email.lower() not in email_from.lower():
                return False

        # From name
        if c.from_name:
            email_name = email.from_name or (email.from_address.name if email.from_address else "")
            if c.from_name.lower() not in (email_name or "").lower():
                return False

        # Subject
        if c.subject and c.subject.lower() not in (email.subject or "").lower():
            return False

        # Body contains
        if c.body_contains:
            body = (email.body_text or "") + (email.body_html or "")
            if c.body_contains.lower() not in body.lower():
                return False

        # Has attachment
        if c.has_attachment is not None and c.has_attachment != email.has_attachment:
            return False

        # Dates
        if c.date_after and email.received_date:
            try:
                if email.received_date.date() < datetime.strptime(c.date_after, "%Y-%m-%d").date():
                    return False
            except:
                pass

        if c.date_before and email.received_date:
            try:
                if email.received_date.date() > datetime.strptime(c.date_before, "%Y-%m-%d").date():
                    return False
            except:
                pass

        # Label
        if c.label and c.label.lower() not in [l.lower() for l in email.labels]:
            return False

        # Unread only
        if c.unread_only is not None and c.unread_only != email.is_unread:
            return False

        # Sender domain
        if c.sender_domain:
            sender_domain = email.sender_domain or (email.from_email.split('@')[-1] if email.from_email and '@' in email.from_email else "")
            if c.sender_domain.lower() not in sender_domain.lower():
                return False

        return True


class RuleCreate(BaseModel):
    """Modèle pour création de règle - MIS À JOUR avec bot_id"""
    name: str
    bot_id: Optional[str] = None  # NOUVEAU
    description: Optional[str] = None
    rule_type: RuleType = RuleType.EVENT_DRIVEN
    criteria: RuleCriteria = Field(default_factory=RuleCriteria)
    actions: RuleActions = Field(default_factory=RuleActions)
    enabled: bool = True
    priority: int = 1
    tags: List[str] = Field(default_factory=list)
    config: Dict[str, Any] = Field(default_factory=dict)


class RuleUpdate(BaseModel):
    """Modèle pour mise à jour de règle"""
    name: Optional[str] = None
    bot_id: Optional[str] = None  # NOUVEAU
    description: Optional[str] = None
    enabled: Optional[bool] = None
    rule_type: Optional[RuleType] = None
    criteria: Optional[RuleCriteria] = None
    actions: Optional[RuleActions] = None
    priority: Optional[int] = None
    tags: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None


class RuleRunResponse(BaseModel):
    """Réponse d'exécution de règle"""
    rule_id: str
    rule_name: str
    rule_type: str
    bot_id: Optional[str] = None  # NOUVEAU
    synced: bool
    total_processed: int
    matched: int
    updated: int
    failed: int
    execution_time: float
    emails: List[Dict[str, Any]] = Field(default_factory=list)