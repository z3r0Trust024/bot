#email_service/services/webhook_dispatcher.py
"""
Service de dispatch de webhooks vers le Rule Engine.
Envoie les événements email au Rule Engine pour traitement.
"""
import asyncio
import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
from functools import lru_cache

from email_service.config.settings import settings
from email_service.models.email import Email
from shared.models.email import EmailEvent

logger = logging.getLogger(__name__)


class WebhookDispatcher:
    """
    Dispatcher de webhooks pour envoyer des événements email au Rule Engine.
    
    Fonctionnalités:
    - Envoi asynchrone de webhooks
    - Retry avec backoff exponentiel
    - Batching pour les performances
    - Gestion des erreurs
    - Journalisation
    """
    
    def __init__(self):
        """Initialise le WebhookDispatcher."""
        self.webhook_enabled = settings.WEBHOOK_ENABLED
        self.webhook_url = f"{settings.RULE_ENGINE_URL.rstrip('/')}{settings.RULE_ENGINE_WEBHOOK_PATH}"
        self.api_key = settings.RULE_ENGINE_API_KEY
        self.webhook_secret = settings.WEBHOOK_SECRET
        
        # Configuration de retry
        self.max_retries = settings.WEBHOOK_MAX_RETRIES
        self.retry_delay = settings.WEBHOOK_RETRY_DELAY
        self.timeout = settings.WEBHOOK_TIMEOUT
        
        # Configuration de batching
        self.batch_size = settings.WEBHOOK_BATCH_SIZE
        self.batch_delay = settings.WEBHOOK_BATCH_DELAY
        
        # Queue pour le batching
        self._batch_queue: List[Dict[str, Any]] = []
        self._batch_task: Optional[asyncio.Task] = None
        
        # Client HTTP
        self.client = httpx.AsyncClient(
            timeout=self.timeout,
            headers=self._get_default_headers()
        )
        
        # Statistiques
        self.stats = {
            "webhooks_sent": 0,
            "webhooks_failed": 0,
            "last_success": None,
            "last_error": None,
            "total_emails_dispatched": 0
        }
        
        logger.info(f"WebhookDispatcher initialized. URL: {self.webhook_url}")
        logger.info(f"Webhooks enabled: {self.webhook_enabled}")
        
        # Démarrer le task de batch processing si activé
        if self.webhook_enabled and self.batch_size > 1:
            self._start_batch_processor()
    
    def _get_default_headers(self) -> Dict[str, str]:
        """Retourne les headers HTTP par défaut."""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"EmailService/{settings.LOG_LEVEL}",
            "X-Webhook-Timestamp": str(int(time.time()))
        }
        
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        
        if self.webhook_secret:
            # Ajouter un hash simple pour la sécurité (à améliorer en production)
            import hashlib
            timestamp = str(int(time.time()))
            signature = hashlib.sha256(
                f"{timestamp}{self.webhook_secret}".encode()
            ).hexdigest()
            headers["X-Webhook-Signature"] = signature
        
        return headers
    
    def _start_batch_processor(self):
        """Démarre le processeur de batch en arrière-plan."""
        if self._batch_task is None or self._batch_task.done():
            self._batch_task = asyncio.create_task(self._batch_processor())
            logger.debug("Batch processor started")
    
    async def _batch_processor(self):
        """Processeur de batch qui envoie les webhooks par lots."""
        while True:
            try:
                if self._batch_queue:
                    # Préparer un batch
                    batch = self._batch_queue[:self.batch_size]
                    self._batch_queue = self._batch_queue[self.batch_size:]
                    
                    if batch:
                        await self._send_batch(batch)
                
                # Attendre avant de vérifier à nouveau
                await asyncio.sleep(self.batch_delay)
                
            except asyncio.CancelledError:
                logger.info("Batch processor cancelled")
                break
            except Exception as e:
                logger.error(f"Error in batch processor: {e}")
                await asyncio.sleep(1)  # Attendre avant de réessayer
    
    async def _send_batch(self, batch: List[Dict[str, Any]]):
        """Envoie un batch de webhooks."""
        for webhook_data in batch:
            try:
                await self._send_single_webhook(webhook_data)
            except Exception as e:
                logger.error(f"Failed to send webhook from batch: {e}")
                self.stats["webhooks_failed"] += 1
    
    async def _send_single_webhook(self, webhook_data: Dict[str, Any]) -> bool:
        """
        Envoie un webhook unique au Rule Engine.
        
        Args:
            webhook_data: Données du webhook
            
        Returns:
            True si envoyé avec succès
        """
        if not self.webhook_enabled:
            logger.debug("Webhooks disabled, skipping")
            return False
        
        for attempt in range(self.max_retries + 1):
            try:
                response = await self.client.post(
                    self.webhook_url,
                    json=webhook_data,
                    headers=self._get_default_headers()
                )
                
                if response.status_code in (200, 201, 202):
                    logger.debug(f"Webhook sent successfully: {response.status_code}")
                    self.stats["webhooks_sent"] += 1
                    self.stats["last_success"] = datetime.utcnow().isoformat()
                    return True
                else:
                    logger.warning(
                        f"Webhook failed with status {response.status_code}: {response.text}"
                    )
                    
                    if attempt < self.max_retries:
                        # Attendre avant de réessayer (backoff exponentiel)
                        wait_time = self.retry_delay * (2 ** attempt)
                        logger.debug(f"Retrying in {wait_time}s...")
                        await asyncio.sleep(wait_time)
                    
            except httpx.TimeoutException:
                logger.warning(f"Webhook timeout (attempt {attempt + 1}/{self.max_retries + 1})")
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))
            except httpx.NetworkError as e:
                logger.warning(f"Network error sending webhook: {e}")
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))
            except Exception as e:
                logger.error(f"Unexpected error sending webhook: {e}")
                break
        
        # Toutes les tentatives ont échoué
        logger.error(f"Failed to send webhook after {self.max_retries + 1} attempts")
        self.stats["webhooks_failed"] += 1
        self.stats["last_error"] = datetime.utcnow().isoformat()
        return False
    
    async def dispatch_email(self, email: Email) -> bool:
        """
        Envoie un email au Rule Engine via webhook.
        
        Args:
            email: L'email à envoyer
            
        Returns:
            True si le webhook a été envoyé avec succès
        """
        if not self.webhook_enabled:
            logger.debug("Webhooks disabled, not dispatching email")
            return False
        
        try:
            # Convertir l'Email en EmailEvent pour le webhook
            email_event = email.to_email_event()
            
            # Préparer les données du webhook
            webhook_data = {
                "event_type": "new_email",
                "timestamp": datetime.utcnow().isoformat(),
                "data": email_event.model_dump(by_alias=True, exclude_none=True)
            }
            
            if settings.WEBHOOK_DEBUG:
                logger.debug(f"Dispatching email: {email.id} - {email.subject}")
            
            # Ajouter à la queue ou envoyer immédiatement
            if self.batch_size > 1:
                self._batch_queue.append(webhook_data)
                self.stats["total_emails_dispatched"] += 1
                return True  # On assume que ça va réussir
            else:
                success = await self._send_single_webhook(webhook_data)
                if success:
                    self.stats["total_emails_dispatched"] += 1
                return success
                
        except Exception as e:
            logger.error(f"Error preparing webhook for email {email.id}: {e}")
            return False
    
    async def dispatch_email_batch(self, emails: List[Email]) -> List[bool]:
        """
        Envoie un batch d'emails au Rule Engine.
        
        Args:
            emails: Liste d'emails à envoyer
            
        Returns:
            Liste des résultats (True/False) pour chaque email
        """
        if not self.webhook_enabled:
            logger.debug("Webhooks disabled, not dispatching batch")
            return [False] * len(emails)
        
        results = []
        
        for email in emails:
            try:
                result = await self.dispatch_email(email)
                results.append(result)
            except Exception as e:
                logger.error(f"Error dispatching email {email.id}: {e}")
                results.append(False)
        
        return results
    
    async def dispatch_new_email_notification(self, email_id: str, folder: str = "INBOX") -> bool:
        """
        Envoie une notification simple pour un nouvel email.
        Utilisé par les tâches WATCH.
        
        Args:
            email_id: ID de l'email
            folder: Dossier de l'email
            
        Returns:
            True si envoyé avec succès
        """
        if not self.webhook_enabled:
            return False
        
        webhook_data = {
            "event_type": "new_email_notification",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "email_id": email_id,
                "folder": folder,
                "action": "new_email_detected"
            }
        }
        
        return await self._send_single_webhook(webhook_data)
    
    async def dispatch_sync_complete(self, sync_result: Dict[str, Any]) -> bool:
        """
        Envoie une notification de fin de synchronisation.
        
        Args:
            sync_result: Résultat de la synchronisation
            
        Returns:
            True si envoyé avec succès
        """
        if not self.webhook_enabled:
            return False
        
        webhook_data = {
            "event_type": "sync_complete",
            "timestamp": datetime.utcnow().isoformat(),
            "data": sync_result
        }
        
        return await self._send_single_webhook(webhook_data)
    
    async def dispatch_watch_task_status(self, task_id: str, status: str, folder: str) -> bool:
        """
        Envoie le statut d'une tâche WATCH.
        
        Args:
            task_id: ID de la tâche
            status: Statut de la tâche
            folder: Dossier surveillé
            
        Returns:
            True si envoyé avec succès
        """
        if not self.webhook_enabled:
            return False
        
        webhook_data = {
            "event_type": "watch_task_status",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "task_id": task_id,
                "status": status,
                "folder": folder,
                "timestamp": datetime.utcnow().isoformat()
            }
        }
        
        return await self._send_single_webhook(webhook_data)
    
    async def test_connection(self) -> bool:
        """
        Teste la connexion au Rule Engine.
        
        Returns:
            True si la connexion est réussie
        """
        if not self.webhook_enabled:
            logger.debug("Webhooks disabled, connection test skipped")
            return False
        
        try:
            # Envoyer un ping
            webhook_data = {
                "event_type": "ping",
                "timestamp": datetime.utcnow().isoformat(),
                "data": {
                    "message": "Connection test from Email Service",
                    "service": "email_service",
                    "version": "1.0.0"
                }
            }
            
            response = await self.client.post(
                self.webhook_url,
                json=webhook_data,
                headers=self._get_default_headers()
            )
            
            success = response.status_code in (200, 201, 202)
            
            if success:
                logger.info(f"Rule Engine connection test successful: {response.status_code}")
            else:
                logger.warning(f"Rule Engine connection test failed: {response.status_code} - {response.text}")
            
            return success
            
        except Exception as e:
            logger.error(f"Rule Engine connection test error: {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du dispatcher.
        
        Returns:
            Dictionnaire de statistiques
        """
        return {
            **self.stats,
            "webhook_enabled": self.webhook_enabled,
            "webhook_url": self.webhook_url if self.webhook_enabled else None,
            "batch_queue_size": len(self._batch_queue),
            "batch_size": self.batch_size,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def flush_batch_queue(self):
        """Force l'envoi de tous les webhooks en attente."""
        if self._batch_queue:
            logger.info(f"Flushing batch queue with {len(self._batch_queue)} items")
            batch = self._batch_queue.copy()
            self._batch_queue.clear()
            await self._send_batch(batch)
    
    async def close(self):
        """Ferme le dispatcher proprement."""
        # Flusher la queue avant de fermer
        await self.flush_batch_queue()
        
        # Annuler le task de batch processing
        if self._batch_task and not self._batch_task.done():
            self._batch_task.cancel()
            try:
                await self._batch_task
            except asyncio.CancelledError:
                pass
        
        # Fermer le client HTTP
        await self.client.aclose()
        
        logger.info("WebhookDispatcher closed")


# Singleton pour faciliter l'utilisation
_webhook_dispatcher_instance: Optional[WebhookDispatcher] = None

def get_webhook_dispatcher() -> WebhookDispatcher:
    """
    Retourne l'instance singleton du WebhookDispatcher.
    
    Returns:
        Instance du WebhookDispatcher
    """
    global _webhook_dispatcher_instance
    
    if _webhook_dispatcher_instance is None:
        _webhook_dispatcher_instance = WebhookDispatcher()
    
    return _webhook_dispatcher_instance


async def close_webhook_dispatcher():
    """Ferme l'instance singleton du WebhookDispatcher."""
    global _webhook_dispatcher_instance
    
    if _webhook_dispatcher_instance is not None:
        await _webhook_dispatcher_instance.close()
        _webhook_dispatcher_instance = None