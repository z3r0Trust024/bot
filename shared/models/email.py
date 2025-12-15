# shared/models/email.py
"""Modèle Email partagé entre tous les microservices"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum
from bson import ObjectId


class EmailPriority(str, Enum):
    """Énumération des priorités d'email"""
    URGENT = "urgent"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class EmailStatus(str, Enum):
    """Énumération des statuts d'email"""
    UNREAD = "unread"
    READ = "read"
    ARCHIVED = "archived"
    FLAGGED = "flagged"
    SPAM = "spam"
    TRASH = "trash"


class EmailAddress(BaseModel):
    """Modèle pour une adresse email avec nom optionnel"""
    email: EmailStr
    name: Optional[str] = None

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>" if self.name else self.email


class EmailAttachment(BaseModel):
    """Modèle pour une pièce jointe"""
    filename: Optional[str] = None
    content_type: Optional[str] = None
    size: Optional[int] = None
    attachment_id: Optional[str] = None


class EmailEvent(BaseModel):
    """
    Modèle unique d'email pour tous les microservices
    Utilisé dans Redis Stream et entre services
    """
    # Identifiants
    id: Optional[str] = Field(default=None, alias="_id")
    imap_uid: str
    message_id: Optional[str] = None
    thread_id: Optional[str] = None
    
    # Expéditeur
    from_email: Optional[str] = None
    from_name: Optional[str] = None
    sender_domain: Optional[str] = None
    
    # Destinataires
    to_email: Optional[List[str]] = None
    cc_email: Optional[List[str]] = None
    bcc_email: Optional[List[str]] = None
    
    # Contenu
    subject: Optional[str] = None
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    has_body_html: bool = False
    
    # Dates
    date: Optional[datetime] = None
    received_date: Optional[datetime] = None
    synced_at: Optional[datetime] = None
    
    # Métadonnées
    has_attachment: bool = False
    attachments: List[EmailAttachment] = Field(default_factory=list)
    labels: List[str] = Field(default_factory=list)
    folder: Optional[str] = "INBOX"
    is_unread: bool = True
    priority: EmailPriority = EmailPriority.NORMAL
    status: EmailStatus = EmailStatus.UNREAD
    
    # Technique
    size: Optional[int] = None
    headers: Dict[str, str] = Field(default_factory=dict)
    processed: bool = False
    applied_by_rules: List[str] = Field(default_factory=list)
    last_rule_applied_at: Optional[datetime] = None
    
    # Anciens champs pour compatibilité
    from_address: Optional[EmailAddress] = None
    to_addresses: Optional[List[EmailAddress]] = None

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
    
    @classmethod
    def from_complete_email(cls, email_dict: dict):
        """Crée un EmailEvent à partir d'un email complet"""
        # Conversion des champs
        if 'from_address' in email_dict and isinstance(email_dict['from_address'], dict):
            email_dict['from_email'] = email_dict['from_address'].get('email')
            email_dict['from_name'] = email_dict['from_address'].get('name')
        
        if 'to_addresses' in email_dict and isinstance(email_dict['to_addresses'], list):
            email_dict['to_email'] = [addr.get('email') for addr in email_dict['to_addresses']]
        
        # Nettoyage
        email_dict.pop('from_address', None)
        email_dict.pop('to_addresses', None)
        email_dict.pop('cc_addresses', None)
        email_dict.pop('bcc_addresses', None)
        
        return cls(**email_dict)