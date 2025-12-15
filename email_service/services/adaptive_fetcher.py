# email_service/services/adaptive_fetcher.py
"""
Service pour récupérer les emails selon des critères dynamiques
"""
import logging
import time
from typing import List, Optional
from datetime import datetime

from email_service.services import IMAPService, EmailProcessor
from email_service.repository import EmailRepository
from email_service.models import Email, EmailSearchFilter, SyncResult
from email_service.config.settings import settings

logger = logging.getLogger(__name__)

class AdaptiveEmailFetcher:
    """
    Récupère les emails de manière adaptative selon des filtres simples
    Au lieu de tout récupérer, ne récupère que ce qui correspond aux critères
    """
    
    def __init__(self):
        """Initialise le fetcher"""
        self.repository = EmailRepository()
    
    def fetch_by_filters(self, from_domain: str = None, folder: str = None, limit: int = 100, unread_only: bool = False) -> SyncResult:
        """
        Récupère les emails selon des filtres simples
        
        Args:
            from_domain: Domaine expéditeur
            folder: Dossier IMAP
            limit: Max résultats
            unread_only: Seulement non-lus
            
        Returns:
            Résultat de la récupération
        """
        start_time = time.time()
        sync_start = datetime.utcnow()
        
        stats = {
            'found': 0,
            'processed': 0,
            'matched': 0,
            'failed': 0
        }
        
        errors = []
        
        try:
            with IMAPService(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD) as imap:
                if not imap.connected:
                    raise Exception("Failed to connect to IMAP server")
                
                if not imap.select_folder(folder or 'INBOX'):
                    raise Exception(f"Failed to select folder {folder or 'INBOX'}")
                
                # Construire critères IMAP simples
                criteria = 'ALL'
                if from_domain:
                    criteria += f' (FROM "{from_domain}")'
                if unread_only:
                    criteria += ' UNSEEN'
                
                uids = imap.search_emails(criteria)
                stats['found'] = len(uids)
                
                # Limiter
                if limit > 0:
                    uids = uids[-limit:]
                
                # Fetch et process en batches pour garder longueur
                matched_emails = []
                uids_to_fetch = []
                
                for uid in uids:
                    # Optionnel: Vérifier si déjà en DB pour skip
                    if self.repository.get_email(uid):
                        continue
                    uids_to_fetch.append(uid)
                
                stats['processed'] = len(uids_to_fetch)
                
                batch_size = settings.BATCH_SIZE
                for i in range(0, len(uids_to_fetch), batch_size):
                    batch_uids = uids_to_fetch[i:i + batch_size]
                    raw_emails = imap.fetch_emails(batch_uids)
                    
                    processed, batch_errors = EmailProcessor.process_batch([(uid, data) for uid, data in zip(batch_uids, raw_emails)])
                    
                    for email in processed:
                        try:
                            self.repository.save_email(email)
                            matched_emails.append(email)
                            stats['matched'] += 1
                        except Exception as e:
                            stats['failed'] += 1
                            errors.append({"uid": email.imap_uid, "error": str(e)})
                    
                    errors.extend(batch_errors)
                    
                    if len(matched_emails) >= limit:
                        break
                
                processing_time = time.time() - start_time
                
                return SyncResult(
                    sync_start=sync_start,
                    sync_end=datetime.utcnow(),
                    total_emails=stats['matched'],
                    new_emails=stats['matched'] - stats['failed'],  # Approximation
                    updated_emails=0,  # Pas d'updates ici
                    failed_emails=stats['failed'],
                    sync_status='success' if stats['failed'] == 0 else 'partial',
                    error_messages=[e['error'] for e in errors]
                )
        
        except Exception as e:
            logger.error(f"Error fetching emails: {e}")
            processing_time = time.time() - start_time
            return SyncResult(
                sync_start=sync_start,
                sync_end=datetime.utcnow(),
                total_emails=0,
                new_emails=0,
                updated_emails=0,
                failed_emails=1,
                sync_status='failed',
                error_messages=[str(e)]
            )
    
    def close(self) -> None:
        """Ferme les ressources"""
        self.repository.close()