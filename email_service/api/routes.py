"""
Routes API du microservice email
Version mise à jour avec application directe des règles
"""
import logging
from typing import List, Optional, Dict, Any
from tqdm import tqdm

from email_service.services import IMAPService, EmailProcessor
from email_service.repository import EmailRepository
from email_service.models import Email, EmailSearchFilter, SyncResult, EmailBatchResponse
from email_service.config.settings import settings
from email_service.services.rule_applier import RuleApplier
from datetime import datetime

logger = logging.getLogger(__name__)


class EmailAPI:
    """API pour gérer la synchronisation et requêtes d'emails"""
    
    def __init__(self):
        """Initialise l'API"""
        self.repository = EmailRepository()
        self.rule_applier = RuleApplier()
    
    def sync_emails(self, from_domain: Optional[str] = None, folder: Optional[str] = None, 
                    bot_id: Optional[str] = None) -> SyncResult:
        """
        Synchronise les emails depuis le serveur IMAP
        et applique les règles pour filtrer les emails.
        
        Returns:
            Résultat de la synchronisation
        """
        sync_start = datetime.utcnow()
        
        try:
            stats = {
                'new': 0,
                'updated': 0,
                'failed': 0,
                'total': 0,  # emails effectivement stockés
                'matched': 0,  # emails qui correspondent aux règles
                'filtered': 0  # emails filtrés (non stockés)
            }
            
            errors = []
            
            # Se connecter à IMAP
            with IMAPService(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD) as imap:
                if not imap.connected:
                    raise Exception("Failed to connect to IMAP server")
                
                # Sélectionner le dossier
                if not imap.select_folder(folder or 'INBOX'):
                    raise Exception(f"Failed to select folder {folder or 'INBOX'}")
                
                # Rechercher les emails avec filtre simple
                criteria = settings.SEARCH_CRITERIA
                if from_domain:
                    criteria = f'(FROM "{from_domain}") {criteria}'  # Ajout filtre domain
                
                uids = imap.search_emails(criteria)
                
                # Limiter si configuré
                if settings.MAX_EMAILS > 0:
                    uids = uids[-settings.MAX_EMAILS:]
                
                logger.info(f"Found {len(uids)} emails to sync")
                
                # Récupérer les règles si le filtrage est activé
                use_rule_filtering = settings.TASK_RULE_FILTER_ENABLED
                if use_rule_filtering and bot_id is None:
                    bot_id = settings.TASK_DEFAULT_BOT_ID
                
                # Progress bar pour batches
                for i in tqdm(range(0, len(uids), settings.BATCH_SIZE), desc="Syncing emails"):
                    batch_uids = uids[i:i + settings.BATCH_SIZE]
                    
                    # Récupérer les emails bruts
                    raw_emails_data = []
                    for uid in batch_uids:
                        success, raw_data = imap.fetch_email_raw(uid)
                        if success:
                            raw_emails_data.append((uid, raw_data))
                    
                    # Process batch
                    processed_emails, batch_errors = EmailProcessor.process_batch(raw_emails_data)
                    
                    for email in processed_emails:
                        try:
                            # Définir le dossier
                            email.folder = folder or 'INBOX'
                            
                            # Vérifier si l'email doit être stocké (selon les règles)
                            should_store = True
                            applied_actions = []
                            
                            if use_rule_filtering:
                                import asyncio
                                # Exécuter de manière synchrone
                                loop = asyncio.new_event_loop()
                                asyncio.set_event_loop(loop)
                                should_store, applied_actions = loop.run_until_complete(
                                    self.rule_applier.should_store_email(email, bot_id)
                                )
                                loop.close()
                            
                            if should_store:
                                existing = self.repository.get_email(email.id)
                                if existing:
                                    # Update si changements
                                    if email.synced_at > existing.synced_at:
                                        self.repository.update_email(email.id, email.model_dump(by_alias=True))
                                        stats['updated'] += 1
                                else:
                                    self.repository.save_email(email)
                                    stats['new'] += 1
                                    stats['matched'] += 1 if applied_actions else 0
                                stats['total'] += 1
                                
                                if applied_actions:
                                    logger.debug(f"Email {email.id} matched {len(applied_actions)} rules")
                            else:
                                stats['filtered'] += 1
                                logger.debug(f"Email {email.id} filtered out (no rule match)")
                                
                        except Exception as e:
                            logger.error(f"Failed to process email {email.id}: {e}")
                            stats['failed'] += 1
                            errors.append({'uid': email.imap_uid, 'error': str(e)})
                    
                    errors.extend(batch_errors)
                
                # Marquer comme lu si configuré
                if settings.MARK_AS_READ:
                    for uid in uids:
                        imap.mark_as_read(uid)
                
                sync_end = datetime.utcnow()
                
                return SyncResult(
                    sync_start=sync_start,
                    sync_end=sync_end,
                    total_emails=stats['total'],
                    new_emails=stats['new'],
                    updated_emails=stats['updated'],
                    failed_emails=stats['failed'],
                    matched_emails=stats['matched'],  # Emails qui correspondent aux règles
                    filtered_emails=stats['filtered'],  # Emails filtrés
                    sync_status='success' if stats['failed'] == 0 else 'partial',
                    error_messages=[e['error'] for e in errors]
                )
        
        except Exception as e:
            logger.error(f"Sync error: {e}")
            
            return SyncResult(
                sync_start=sync_start,
                sync_end=datetime.utcnow(),
                total_emails=0,
                new_emails=0,
                updated_emails=0,
                failed_emails=0,
                matched_emails=0,
                filtered_emails=0,
                sync_status='failed',
                error_messages=[str(e)]
            )
    
    def search_emails(self, filter: EmailSearchFilter) -> List[Email]:
        """
        Recherche des emails
        
        Args:
            filter: Critères de recherche simples (status, from_email, query, etc.)
            
        Returns:
            Liste d'emails
        """
        mongo_filter = {}
        if filter.status:
            mongo_filter['status'] = filter.status
        if filter.from_email:
            mongo_filter['from_email'] = filter.from_email
        if filter.query:
            # Utiliser l'opérateur $regex pour la recherche simple
            mongo_filter['$or'] = [
                {'subject': {'$regex': filter.query, '$options': 'i'}},
                {'body_text': {'$regex': filter.query, '$options': 'i'}}
            ]
        if filter.folder:
            mongo_filter['folder'] = filter.folder
        
        return self.repository.search(mongo_filter, limit=filter.limit, skip=filter.offset)

    def count(self, filters: Dict[str, Any]) -> int:
        """
        Compte le nombre d'emails correspondant aux filtres
        
        NOTE: Transforme $or en requête de comptage valide
        """
        # Si $or est présent dans filters, on doit le gérer différemment
        if '$or' in filters:
            # Pour le comptage avec $or, on utilise aggregate
            try:
                pipeline = [
                    {'$match': filters},
                    {'$count': 'total'}
                ]
                result = list(self.repository.collection.aggregate(pipeline))
                return result[0]['total'] if result else 0
            except Exception as e:
                logger.error(f"Error counting with $or: {e}")
                # Fallback: compter tous les documents
                return self.repository.collection.count_documents({})
        else:
            # Comptage normal
            return self.repository.count(filters)
    
    def get_email(self, email_id: str) -> Optional[Email]:
        """
        Récupère un email par ID
        
        Args:
            email_id: ID de l'email
            
        Returns:
            L'email ou None
        """
        return self.repository.get_email(email_id)
    
    def get_inbox_stats(self) -> dict:
        """
        Récupère les statistiques de la boîte mail
        
        Returns:
            Dictionnaire avec les statistiques
        """
        return self.repository.inbox_stats()
    
    def get_stats_by_sender(self, limit: int = 10) -> dict:
        """
        Statistiques par expéditeur
        """
        pipeline = [
            {"$group": {"_id": "$from_email", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit}
        ]
        results = list(self.repository.collection.aggregate(pipeline))
        return {"data": [{"sender": r["_id"], "count": r["count"]} for r in results]}
    
    
    
    def close(self) -> None:
        """Ferme les ressources"""
        self.repository.close()