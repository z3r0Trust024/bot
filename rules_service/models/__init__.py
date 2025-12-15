# rules_service/models/__init__.py
"""Modèles pour rules_service - Utilise les modèles partagés"""
from shared.models.rule import (
    Rule, RuleCreate, RuleUpdate, RuleRunResponse,
    RuleCriteria, RuleActions
)

__all__ = [
    "Rule", "RuleCreate", "RuleUpdate", "RuleRunResponse",
    "RuleCriteria", "RuleActions"
]