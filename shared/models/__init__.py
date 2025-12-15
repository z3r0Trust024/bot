# shared/models/__init__.py
"""
Modèles partagés entre tous les microservices.
"""
from .email import (
    EmailEvent, EmailAddress, EmailAttachment, 
    EmailPriority, EmailStatus  # Retiré Email
)

from .rule import (
    Rule, RuleCreate, RuleUpdate, RuleRunResponse,
    RuleCriteria, RuleActions, RuleType, SortBy
)

from .bot import (
    Bot, BotCreate, BotUpdate, BotResponse, BotExecutionLog,
    BotStatus, BotType, NotificationMethod, BotNotification, BotStats
)

__all__ = [
    # Email models
    "EmailEvent", "EmailAddress", "EmailAttachment", 
    "EmailPriority", "EmailStatus",  # Retiré "Email"
    
    # Rule models
    "Rule", "RuleCreate", "RuleUpdate", "RuleRunResponse",
    "RuleCriteria", "RuleActions", "RuleType", "SortBy",
    
    # Bot models
    "Bot", "BotCreate", "BotUpdate", "BotResponse", "BotExecutionLog",
    "BotStatus", "BotType", "NotificationMethod", "BotNotification", "BotStats"
]