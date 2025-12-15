"""
Runner pour les tâches WATCH (surveillance continue).
Version corrigée avec application directe des règles.
"""
import time
import threading
import logging
from typing import List, Optional
from datetime import datetime
import asyncio
from email_service.models.task import Task, TaskStatus
from email_service.models.email import Email
from email_service.services.email_processor import EmailProcessor
from email_service.repository.email_repository import EmailRepository
from email_service.services.rule_applier import RuleApplier

logger = logging.getLogger(__name__)


class WatchTaskRunner:
    """
    Runner pour les tâches WATCH (surveillance continue).
    Implémentation complète avec détection de nouveaux emails et application de règles.
    """

    def __init__(self, imap_service, task_repository):
        self.imap_service = imap_service
        self.task_repository = task_repository
        self.email_repository = EmailRepository()
        self.rule_applier = RuleApplier()
        self._stop_event = threading.Event()
        self._last_checked_uids = set()  # Pour suivre les emails déjà vus

    def run(self, task: Task):
        poll_interval = task.params.get("poll_interval", 30)
        folder = task.params.get("folder", "INBOX")
        bot_id = task.params.get("bot_id")  # NOUVEAU: récupérer bot_id
        
        logger.info(f"[WATCH] Started task {task.task_id} on folder={folder}, poll_interval={poll_interval}s, bot_id={bot_id}")

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            if not self.imap_service.connect():
                logger.error(f"[WATCH] Failed to connect to IMAP for task {task.task_id}")
                self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
                return

            if not self.imap_service.select_folder(folder):
                logger.error(f"[WATCH] Failed to select folder {folder} for task {task.task_id}")
                self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
                return

            self._update_last_checked_uids()

            while not self._stop_event.is_set():
                try:
                    new_uids = self._check_new_emails(folder)
                    
                    if new_uids:
                        logger.info(f"[WATCH] Found {len(new_uids)} new emails for task {task.task_id}")
                        # Exécuter le traitement async correctement
                        loop.run_until_complete(self._process_new_emails(new_uids, folder, bot_id))

                    self.task_repository.update_status(task.task_id, TaskStatus.RUNNING)
                    
                except Exception as e:
                    logger.error(f"[WATCH] Error during polling: {e}")
                    if not self._reconnect():
                        break

                self._stop_event.wait(poll_interval)

        except Exception as exc:
            logger.exception(f"[WATCH] Task {task.task_id} failed: {exc}")
            self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
        finally:
            self.imap_service.disconnect()
            self.email_repository.close()
            loop.close()

            if not self._stop_event.is_set():
                self.task_repository.update_status(task.task_id, TaskStatus.COMPLETED)
                
    def _reconnect(self) -> bool:
        """Réessaie de se reconnecter à IMAP"""
        try:
            self.imap_service.disconnect()
            time.sleep(2)  # Pause avant reconnexion
            return self.imap_service.connect()
        except Exception as e:
            logger.error(f"[WATCH] Reconnection failed: {e}")
            return False

    def _update_last_checked_uids(self):
        """Met à jour la liste des UIDs déjà vus"""
        try:
            current_uids = self.imap_service.search_emails("ALL")
            self._last_checked_uids = set(current_uids)
            logger.debug(f"[WATCH] Tracking {len(self._last_checked_uids)} existing emails")
        except Exception as e:
            logger.error(f"[WATCH] Failed to get current UIDs: {e}")

    def _check_new_emails(self, folder: str = None) -> List[str]:
        """
        Vérifie les nouveaux emails depuis la dernière vérification.
        
        Args:
            folder: Dossier IMAP à vérifier
            
        Returns:
            Liste des UIDs des nouveaux emails
        """
        try:
            # S'assurer qu'on est dans le bon dossier
            if folder and not self.imap_service.select_folder(folder):
                logger.error(f"[WATCH] Failed to select folder {folder}")
                return []

            # Récupérer tous les UIDs actuels
            current_uids = self.imap_service.search_emails("ALL")
            current_set = set(current_uids)

            # Identifier les nouveaux UIDs
            new_uids = list(current_set - self._last_checked_uids)

            # Mettre à jour pour la prochaine vérification
            self._last_checked_uids = current_set

            return new_uids

        except Exception as e:
            logger.error(f"[WATCH] Error checking new emails: {e}")
            return []

    async def _process_new_emails(self, uids: List[str], folder: str, bot_id: Optional[str] = None):
        """
        Traite les nouveaux emails et les sauvegarde.
        
        Args:
            uids: Liste des UIDs des nouveaux emails
            folder: Dossier source
            bot_id: ID du bot pour filtrer les règles
        """
        if not uids:
            return

        processed_count = 0
        failed_count = 0
        matched_count = 0
        filtered_count = 0

        for uid in uids:
            try:
                # Récupérer l'email brut
                success, raw_data = self.imap_service.fetch_email_raw(uid)
                
                if not success or not raw_data:
                    logger.warning(f"[WATCH] Failed to fetch email {uid}")
                    failed_count += 1
                    continue

                # Traiter l'email
                email_obj = EmailProcessor.process_raw_email(raw_data, uid)
                
                if not email_obj:
                    logger.warning(f"[WATCH] Failed to process email {uid}")
                    failed_count += 1
                    continue

                # Définir le dossier
                email_obj.folder = folder

                # Vérifier si l'email doit être stocké (selon les règles)
                should_store, applied_actions = await self.rule_applier.should_store_email(email_obj, bot_id)
                
                if should_store:
                    # Sauvegarder dans la base de données
                    existing = self.email_repository.get_email(uid)
                    if existing:
                        # Mettre à jour si nécessaire
                        if email_obj.synced_at > existing.synced_at:
                            self.email_repository.update_email(
                                uid, 
                                email_obj.model_dump(by_alias=True)
                            )
                            logger.debug(f"[WATCH] Updated email {uid}")
                    else:
                        # Nouvel email
                        self.email_repository.save_email(email_obj)
                        logger.info(f"[WATCH] Saved new email {uid}: {email_obj.subject}")
                        matched_count += 1 if applied_actions else 0

                    processed_count += 1

                    # Marquer comme lu si configuré
                    self.imap_service.mark_as_read(uid)

                else:
                    filtered_count += 1
                    logger.debug(f"[WATCH] Email {uid} filtered out (no rule match)")

            except Exception as e:
                logger.error(f"[WATCH] Error processing email {uid}: {e}")
                failed_count += 1

        logger.info(f"[WATCH] Processed {processed_count} new emails, {failed_count} failed, {matched_count} matched rules, {filtered_count} filtered out")

    def stop(self):
        """
        Stoppe proprement la boucle WATCH.
        """
        logger.info(f"[WATCH] Stopping runner...")
        self._stop_event.set()