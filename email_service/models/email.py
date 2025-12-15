#email_service/models/email.py
"""
Modèle d'email complet pour email_service
Utilise le modèle partagé comme base
Version corrigée avec champs unifiés
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr, model_validator
from enum import Enum

from shared.models.email import EmailEvent, EmailAddress, EmailAttachment, EmailPriority, EmailStatus


class EmailMetadata(BaseModel):
    """Métadonnées supplémentaires de l'email"""
    is_draft: bool = False
    is_sent: bool = False
    is_multipart: bool = False
    has_attachments: bool = False
    reply_to: Optional[EmailAddress] = None
    in_reply_to: Optional[str] = None
    references: Optional[List[str]] = None
    headers: Dict[str, str] = Field(default_factory=dict)


class Email(EmailEvent):
    """
    Email complet avec tous les champs pour email_service
    Version corrigée : utilisation cohérente des champs
    """
    # Champs principaux (priorité aux EmailAddress objets)
    from_address: Optional[EmailAddress] = None
    to_addresses: List[EmailAddress] = Field(default_factory=list)
    cc_addresses: List[EmailAddress] = Field(default_factory=list)
    bcc_addresses: List[EmailAddress] = Field(default_factory=list)
    
    # Métadonnées spécifiques
    body_preview: Optional[str] = None
    metadata: EmailMetadata = Field(default_factory=EmailMetadata)
    
    # Validateur pour synchroniser les champs
    @model_validator(mode='after')
    def sync_fields(self):
        """
        Synchronise les champs from_address/to_addresses avec from_email/to_email
        pour assurer la cohérence des données.
        """
        # Synchronisation from_address -> from_email/from_name
        if self.from_address:
            if not self.from_email or self.from_email != self.from_address.email:
                self.from_email = self.from_address.email
            if not self.from_name or self.from_name != self.from_address.name:
                self.from_name = self.from_address.name
        elif self.from_email:
            # Créer un EmailAddress si from_email existe mais pas from_address
            self.from_address = EmailAddress(
                email=self.from_email,
                name=self.from_name
            )
        
        # Synchronisation to_addresses -> to_email
        if self.to_addresses and not self.to_email:
            self.to_email = [addr.email for addr in self.to_addresses]
        elif self.to_email and not self.to_addresses:
            # Créer des EmailAddress si to_email existe mais pas to_addresses
            self.to_addresses = [
                EmailAddress(email=email) for email in self.to_email
            ]
        
        # Synchronisation sender_domain
        if self.from_email and not self.sender_domain:
            try:
                self.sender_domain = self.from_email.split('@')[-1]
            except (IndexError, AttributeError):
                self.sender_domain = "unknown"
        
        # Générer un body_preview si manquant
        if self.body_text and not self.body_preview:
            self.body_preview = (self.body_text[:300] + "...") if len(self.body_text) > 300 else self.body_text
        
        return self
    
    def to_email_event(self) -> EmailEvent:
        """
        Convertit l'Email en EmailEvent pour le webhook.
        
        Returns:
            EmailEvent pour l'envoi au Rule Engine
        """
        # Assurer la synchronisation avant conversion
        self.sync_fields()
        
        # Créer un dictionnaire avec les champs de base
        event_data = self.model_dump(
            exclude={
                'from_address', 'to_addresses', 'cc_addresses', 'bcc_addresses',
                'body_preview', 'metadata'
            },
            by_alias=True,
            exclude_none=True
        )
        
        # Ajouter les champs spécifiques si nécessaires
        if self.metadata:
            event_data['headers'] = self.metadata.headers
        
        return EmailEvent(**event_data)
    
    @classmethod
    def from_email_event(cls, event: EmailEvent) -> 'Email':
        """
        Crée un Email à partir d'un EmailEvent.
        """
        # Convertir l'EmailEvent en dictionnaire
        event_dict = event.model_dump(by_alias=True)
        
        # Extraire et organiser les adresses
        from_address = None
        if event.from_email:
            from_address = EmailAddress(
                email=event.from_email,
                name=event.from_name
            )
        
        to_addresses = []
        if event.to_email:
            to_addresses = [
                EmailAddress(email=email) for email in event.to_email
            ]
        
        # Créer l'Email
        return cls(
            **event_dict,
            from_address=from_address,
            to_addresses=to_addresses,
            metadata=EmailMetadata()
        )
    
    class Config:
        use_enum_values = True
        populate_by_name = True
        arbitrary_types_allowed = True
        json_schema_extra = {
            "example": {
                "_id": "12345",
                "imap_uid": "123",
                "message_id": "<abc123@gmail.com>",
                "subject": "Exemple d'email",
                "from_address": {"email": "sender@example.com", "name": "Sender Name"},
                "from_email": "sender@example.com",
                "from_name": "Sender Name",
                "to_addresses": [{"email": "recipient@example.com", "name": "Recipient"}],
                "to_email": ["recipient@example.com"],
                "date": "2025-12-09T10:00:00",
                "body_text": "Contenu nettoyé de l'email",
                "body_preview": "Contenu nettoyé de l'email...",
                "status": "unread",
                "priority": "normal",
                "labels": ["important"],
                "attachments": [],
                "folder": "INBOX"
            }
        }