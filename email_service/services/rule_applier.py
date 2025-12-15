"""
Service pour appliquer les règles aux emails.
Récupère les règles depuis rules_service et les applique localement.
Version tolérante aux indisponibilités.
"""
import logging
import httpx
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime

from email_service.config.settings import settings
from email_service.models.email import Email
from shared.models.rule import Rule
from shared.models.email import EmailEvent

logger = logging.getLogger(__name__)


class RuleApplier:
    """
    Applique les règles aux emails.
    Récupère les règles depuis rules_service et détermine si un email doit être stocké.
    Version tolérante aux indisponibilités.
    """
    
    def __init__(self):
        """Initialise le RuleApplier"""
        self.rules_service_url = settings.RULES_SERVICE_URL
        self.api_key = settings.RULES_SERVICE_API_KEY
        self.rules_cache: List[Rule] = []
        self.last_cache_update: Optional[datetime] = None
        self.cache_ttl = 300  # 5 minutes
        self.service_available = True  # Par défaut, on suppose disponible
        
    async def fetch_rules(self, bot_id: Optional[str] = None, force_refresh: bool = False) -> List[Rule]:
        """
        Récupère les règles depuis rules_service.
        Tolérant aux indisponibilités.
        
        Args:
            bot_id: ID du bot pour filtrer les règles (optionnel)
            force_refresh: Forcer le rafraîchissement du cache
        
        Returns:
            Liste des règles (vide si service indisponible)
        """
        # Si le service est marqué indisponible et qu'on ne force pas le refresh
        if not self.service_available and not force_refresh:
            logger.debug("Rules Service marqué comme indisponible, utilisation du cache")
            return self.rules_cache
        
        # Vérifier le cache
        if (not force_refresh and self.rules_cache and self.last_cache_update and
            (datetime.utcnow() - self.last_cache_update).seconds < self.cache_ttl):
            logger.debug("Using cached rules")
            return self.rules_cache
        
        try:
            # Construire l'URL
            url = f"{self.rules_service_url}/api/v1/rules"
            params = {"enabled": True}
            if bot_id:
                params["bot_id"] = bot_id
            
            # Headers
            headers = {}
            if self.api_key:
                headers["X-API-Key"] = self.api_key
            
            # Faire la requête avec timeout court
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(url, params=params, headers=headers)
                
                if response.status_code == 200:
                    rules_data = response.json()
                    rules = [Rule(**rule_data) for rule_data in rules_data]
                    
                    # Mettre à jour le cache
                    self.rules_cache = rules
                    self.last_cache_update = datetime.utcnow()
                    self.service_available = True  # Service disponible
                    
                    logger.info(f"Fetched {len(rules)} rules from rules_service")
                    return rules
                else:
                    logger.warning(f"Failed to fetch rules: {response.status_code} - {response.text}")
                    self.service_available = False  # Service indisponible
                    return self.rules_cache  # Retourner cache existant
                    
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            logger.warning(f"Rules Service unavailable: {e}")
            self.service_available = False
            return self.rules_cache  # Retourner cache existant
            
        except Exception as e:
            logger.error(f"Error fetching rules: {e}")
            self.service_available = False
            return self.rules_cache  # Retourner cache existant
    
    def apply_rules_to_email(self, email: Email, rules: List[Rule]) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Applique les règles à un email.
        
        Args:
            email: L'email à analyser
            rules: Liste des règles à appliquer
            
        Returns:
            Tuple (should_store, applied_actions)
            - should_store: True si l'email doit être stocké (match au moins une règle OU pas de règles)
            - applied_actions: Liste des actions appliquées
        """
        should_store = True  # Par défaut, on stocke tout
        applied_actions = []
        
        # Si pas de règles, on stocke tout
        if not rules:
            logger.debug("No rules available, storing all emails")
            return True, []
        
        # Convertir l'email en EmailEvent pour la compatibilité
        email_event = email.to_email_event()
        
        # Réinitialiser should_store - maintenant on ne stocke que si match
        should_store = False
        
        for rule in rules:
            try:
                # Vérifier si la règle correspond
                if rule.matches(email_event):
                    logger.info(f"Rule '{rule.name}' matches email: {email.subject}")
                    
                    # L'email doit être stocké
                    should_store = True
                    
                    # Enregistrer les actions à appliquer
                    actions = {
                        "rule_id": rule.id,
                        "rule_name": rule.name,
                        "actions": rule.actions.dict()
                    }
                    applied_actions.append(actions)
                    
                    # Mettre à jour les métadonnées de l'email
                    email.applied_by_rules.append(rule.id)
                    email.last_rule_applied_at = datetime.utcnow()
                    
                    # Appliquer les actions immédiatement si possible
                    self._apply_rule_actions(email, rule.actions)
                    
            except Exception as e:
                logger.error(f"Error applying rule {rule.name}: {e}")
                continue
        
        return should_store, applied_actions
    
    def _apply_rule_actions(self, email: Email, actions: Any):
        """
        Applique les actions d'une règle à un email.
        
        Args:
            email: L'email à modifier
            actions: Les actions à appliquer
        """
        try:
            # Marquer comme lu
            if actions.mark_as_read:
                email.is_unread = False
                email.status = "read"
            
            # Ajouter des labels
            if actions.add_labels:
                email.labels.extend(actions.add_labels)
                # Supprimer les doublons
                email.labels = list(set(email.labels))
            
            # Changer le dossier
            if actions.move_to_folder:
                email.folder = actions.move_to_folder
            
            # Changer le statut
            if actions.status:
                email.status = actions.status
            
            # Changer la priorité
            if actions.priority:
                email.priority = actions.priority
            
            logger.debug(f"Applied actions to email {email.id}")
            
        except Exception as e:
            logger.error(f"Error applying actions to email: {e}")
    
    async def should_store_email(self, email: Email, bot_id: Optional[str] = None) -> Tuple[bool, List[Dict[str, Any]]]:
        """
        Détermine si un email doit être stocké en fonction des règles.
        Tolérant aux indisponibilités.
        
        Args:
            email: L'email à analyser
            bot_id: ID du bot pour filtrer les règles
            
        Returns:
            Tuple (should_store, applied_actions)
            - should_store: True si l'email doit être stocké
            - applied_actions: Liste des actions appliquées
        """
        # Récupérer les règles
        rules = await self.fetch_rules(bot_id)
        
        # Si pas de règles disponibles (service down ou pas de règles)
        if not rules:
            # Mode dégradé: stocker tout
            logger.warning("No rules available, storing all emails (degraded mode)")
            return True, []
        
        # Appliquer les règles
        return self.apply_rules_to_email(email, rules)
    
    def get_status(self) -> Dict[str, Any]:
        """Retourne le statut du RuleApplier"""
        return {
            "rules_service_available": self.service_available,
            "cached_rules_count": len(self.rules_cache),
            "last_cache_update": self.last_cache_update.isoformat() if self.last_cache_update else None,
            "cache_ttl_seconds": self.cache_ttl
        }