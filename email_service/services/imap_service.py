#email_service/services/imap_service.py
"""Service pour la connexion et interaction avec le serveur IMAP"""
import imaplib
import ssl
import logging
import time
from typing import List, Tuple, Optional, Set
from email_service.config.settings import settings

logger = logging.getLogger(__name__)


class IMAPService:
    """
    Service pour gérer les connexions et requêtes IMAP
    """
    
    def __init__(self, email: str, password: str):
        """
        Initialise le service IMAP
        
        Args:
            email: Adresse email
            password: Mot de passe
        """
        self.email = email
        self.password = password
        self.mail = None
        self.connected = False
        self._current_folder = None
    
    def connect(self) -> bool:
        """
        Se connecte au serveur IMAP
        
        Returns:
            True si succès
        """
        for attempt in range(1, 1 + settings.IMAP_MAX_RETRIES):
            try:
                context = ssl.create_default_context() if settings.IMAP_USE_SSL else None
                
                if settings.IMAP_USE_SSL:
                    self.mail = imaplib.IMAP4_SSL(
                        settings.IMAP_SERVER,
                        settings.IMAP_PORT,
                        ssl_context=context,
                        timeout=settings.IMAP_TIMEOUT
                    )
                else:
                    self.mail = imaplib.IMAP4(
                        settings.IMAP_SERVER,
                        settings.IMAP_PORT,
                        timeout=settings.IMAP_TIMEOUT
                    )
                
                self.mail.login(self.email, self.password)
                self.connected = True
                logger.info(f"Connected to IMAP server: {settings.IMAP_SERVER}")
                return True
            except Exception as e:
                self.connected = False
                logger.warning(f"IMAP connect attempt {attempt} failed: {e}")
                time.sleep(settings.IMAP_RETRY_DELAY)
        logger.error("Failed to connect to IMAP server after retries")
        return False
    
    def disconnect(self) -> None:
        """Déconnecte du serveur IMAP"""
        try:
            if self.mail and self.connected:
                self.mail.close()
                self.mail.logout()
                self.connected = False
                self._current_folder = None
                logger.info("Disconnected from IMAP server")
        except Exception as e:
            logger.error(f"Error disconnecting from IMAP: {e}")
    
    def select_folder(self, folder: str = 'INBOX') -> bool:
        """
        Sélectionne un dossier IMAP
        
        Args:
            folder: Nom du dossier
            
        Returns:
            True si succès
        """
        try:
            status, response = self.mail.select(folder)
            if status == 'OK':
                self._current_folder = folder
                logger.info(f"Selected folder: {folder}")
                return True
            else:
                logger.error(f"Failed to select folder {folder}: {response}")
                return False
        except Exception as e:
            logger.error(f"Error selecting folder {folder}: {e}")
            return False
    
    def search_emails(self, criteria: str = 'ALL') -> List[str]:
        """
        Recherche les UIDs des emails
        
        Args:
            criteria: Critères de recherche IMAP
            
        Returns:
            Liste des UIDs
        """
        for attempt in range(1, 1 + settings.IMAP_MAX_RETRIES):
            try:
                status, data = self.mail.uid('search', None, criteria)
                if status == 'OK':
                    uids = [uid.decode() for uid in data[0].split()]
                    logger.debug(f"Found {len(uids)} emails matching criteria: {criteria}")
                    return uids
                else:
                    logger.warning(f"Failed to search emails (attempt {attempt}): {data}")
            except Exception as e:
                logger.warning(f"Error searching emails (attempt {attempt}): {e}")
                time.sleep(settings.IMAP_RETRY_DELAY)
        return []
    
    def fetch_email_raw(self, uid: str) -> Tuple[bool, bytes]:
        """
        Récupère le contenu brut d'un email
        
        Args:
            uid: UID de l'email
            
        Returns:
            Tuple (succès, contenu brut)
        """
        for attempt in range(1, 1 + settings.IMAP_MAX_RETRIES):
            try:
                status, data = self.mail.uid('fetch', uid, '(RFC822)')
                if status == 'OK' and data:
                    return True, data[0][1]
                else:
                    logger.warning(f"Failed to fetch email {uid} (attempt {attempt})")
            except Exception as e:
                logger.warning(f"Error fetching email {uid} (attempt {attempt}): {e}")
                time.sleep(settings.IMAP_RETRY_DELAY)
        return False, b""
    
    def fetch_batch(self, uids: List[str]) -> Tuple[bool, list]:
        """
        Récupère un batch d'emails
        
        Args:
            uids: Liste des UIDs
            
        Returns:
            Tuple (succès, données)
        """
        uid_list = ','.join(uids)
        for attempt in range(1, 1 + settings.IMAP_MAX_RETRIES):
            try:
                status, data = self.mail.uid('fetch', uid_list, '(RFC822)')
                
                if status == 'OK':
                    logger.info(f"Fetched batch of {len(uids)} emails")
                    return True, data
                else:
                    logger.warning(f"Failed to fetch batch (attempt {attempt}): {data}")
            except Exception as e:
                logger.warning(f"Error fetching batch (attempt {attempt}): {e}")
                time.sleep(settings.IMAP_RETRY_DELAY)
        return False, []
    
    def mark_as_read(self, uid: str) -> bool:
        """
        Marque un email comme lu
        
        Args:
            uid: UID de l'email
            
        Returns:
            True si succès
        """
        try:
            status, response = self.mail.uid('STORE', uid, '+FLAGS', r'\Seen')
            return status == 'OK'
        except Exception as e:
            logger.error(f"Error marking email {uid} as read: {e}")
            return False
    
    def mark_as_spam(self, uid: str) -> bool:
        """
        Marque un email comme spam
        
        Args:
            uid: UID de l'email
            
        Returns:
            True si succès
        """
        try:
            status, response = self.mail.uid('STORE', uid, '+FLAGS', r'\Junk')
            return status == 'OK'
        except Exception as e:
            logger.error(f"Error marking email {uid} as spam: {e}")
            return False
    
    def move_to_trash(self, uid: str) -> bool:
        """
        Déplace un email à la poubelle
        
        Args:
            uid: UID de l'email
            
        Returns:
            True si succès
        """
        try:
            status, response = self.mail.uid('STORE', uid, '+FLAGS', r'\Trash')
            return status == 'OK'
        except Exception as e:
            logger.error(f"Error moving email {uid} to trash: {e}")
            return False
    
    # NOUVELLE MÉTHODE AJOUTÉE
    def check_new_emails(self, folder: str = None, last_checked_uids: Set[str] = None) -> List[str]:
        """
        Vérifie les nouveaux emails depuis la dernière vérification.
        
        Args:
            folder: Dossier IMAP à vérifier (optionnel, utilise le dossier courant si None)
            last_checked_uids: Ensemble des UIDs déjà vérifiés
            
        Returns:
            Liste des UIDs des nouveaux emails
        """
        try:
            # S'assurer qu'on est connecté
            if not self.connected:
                if not self.connect():
                    logger.error("Cannot check new emails: not connected")
                    return []
            
            # Sélectionner le dossier si spécifié
            if folder and folder != self._current_folder:
                if not self.select_folder(folder):
                    logger.error(f"Failed to select folder {folder}")
                    return []
            
            # Récupérer tous les UIDs actuels
            current_uids = self.search_emails("ALL")
            
            if last_checked_uids is None:
                # Si pas d'UIDs précédents, tous sont considérés comme "nouveaux"
                new_uids = current_uids
            else:
                # Identifier les nouveaux UIDs
                current_set = set(current_uids)
                last_set = set(last_checked_uids)
                new_uids = list(current_set - last_set)
            
            logger.debug(f"Found {len(new_uids)} new emails in folder {self._current_folder or folder}")
            return new_uids
            
        except Exception as e:
            logger.error(f"Error checking new emails: {e}")
            return []
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()