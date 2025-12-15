# email_service/services/imap_idle_client.py
"""Client IMAP avec support IDLE pour la surveillance en temps réel"""
import asyncio
import imaplib
import email
import logging
import socket
import ssl
from typing import Callable, Optional, List, Union

logger = logging.getLogger(__name__)

class IMAPIdleClient:
    """Client IMAP avec support IDLE pour la surveillance en temps réel"""
    
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        mailbox: str = 'INBOX',
        idle_timeout: int = 29 * 60,  # 29 minutes (serveurs IMAP timeout à 30 min)
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.mailbox = mailbox
        self.idle_timeout = idle_timeout
        self.imap = None
        self.running = False
        self.callback = None
        self._idle_event = asyncio.Event()

    async def connect(self) -> bool:
        """Établit la connexion IMAP"""
        try:
            logger.debug(f"Tentative de connexion à {self.host}:{self.port}...")
            self.imap = imaplib.IMAP4_SSL(self.host, self.port, timeout=30)
            logger.debug("Connexion TCP/SSL établie, authentification...")
            
            # Activer le mode debug si le niveau de log est DEBUG
            if logger.level <= logging.DEBUG:
                self.imap.debug = 4  # Niveau de détail maximal
                
            self.imap.login(self.username, self.password)
            logger.debug("Authentification réussie, sélection du dossier...")
            
            # Lister les dossiers disponibles (pour le débogage)
            if logger.level <= logging.DEBUG:
                status, folders = self.imap.list()
                if status == 'OK':
                    logger.debug("Dossiers disponibles:")
                    for folder in folders:
                        logger.debug(f"- {folder.decode()}")
            
            # Sélectionner le dossier
            status, data = self.imap.select(self.mailbox, readonly=True)
            if status != 'OK':
                logger.error(f"Impossible de sélectionner le dossier {self.mailbox}: {data}")
                return False
                
            logger.info(f"Connexion IMAP établie avec succès sur le dossier: {self.mailbox}")
            return True
            
        except imaplib.IMAP4.error as e:
            logger.error(f"Erreur IMAP: {e}")
        except socket.gaierror as e:
            logger.error(f"Erreur de résolution DNS: {e}")
        except socket.timeout as e:
            logger.error(f"Timeout de connexion: {e}")
        except ssl.SSLError as e:
            logger.error(f"Erreur SSL: {e}")
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la connexion IMAP: {e}", exc_info=True)
            
        return False

    async def disconnect(self):
        """Ferme la connexion IMAP"""
        try:
            if self.imap:
                if self.imap.state == 'SELECTED':
                    self.imap.close()
                self.imap.logout()
                logger.info("Déconnexion IMAP réussie")
        except Exception as e:
            logger.error(f"Erreur lors de la déconnexion IMAP: {e}")
        finally:
            self.imap = None

    # email_service/services/imap_idle_client.py

    # email_service/services/imap_idle_client.py

    async def idle(self, callback: Callable[[], None], poll_interval: int = 30):
        """Démarre le mode IDLE avec gestion des timeouts et reconnexion"""
        logger.info("Démarrage du mode IDLE...")
        
        while getattr(self, 'running', True):
            try:
                if not self.imap or self.imap.state != 'SELECTED':
                    logger.info("Connexion au serveur IMAP...")
                    if not await self.connect():
                        logger.warning("Échec de la connexion IMAP, nouvelle tentative dans 5 secondes...")
                        await asyncio.sleep(5)
                        continue

                logger.debug("Envoi de la commande IDLE...")
                tag = self.imap._new_tag()
                cmd = f"{tag} IDLE\r\n".encode('utf-8')
                logger.debug(f"Commande envoyée: {cmd!r}")
                
                # Envoyer la commande IDLE
                self.imap.send(cmd)
                
                # Lire la réponse initiale
                response = await asyncio.get_event_loop().run_in_executor(
                    None, 
                    lambda: self.imap.readline().decode('utf-8', errors='ignore').strip()
                )
                logger.debug(f"Réponse initiale IDLE: {response}")

                if not response.startswith('+'):
                    logger.error(f"Réponse inattendue du serveur: {response}")
                    await asyncio.sleep(5)
                    continue
                    
                logger.info("En attente de notifications... (mode IDLE actif)")
                
                # Boucle de lecture des notifications
                while getattr(self, 'running', True):
                    try:
                        # Lire avec un timeout plus court
                        response = await asyncio.wait_for(
                            asyncio.get_event_loop().run_in_executor(
                                None,
                                lambda: self.imap.readline().decode('utf-8', errors='ignore').strip()
                            ),
                            timeout=10  # Timeout plus court pour réagir plus vite
                        )
                        
                        if response:
                            logger.debug(f"Notification reçue: {response}")
                            if 'EXISTS' in response or 'EXPUNGE' in response:
                                logger.info("Nouvel email détecté, traitement...")
                                await callback()
                                
                    except asyncio.TimeoutError:
                        # Vérifier périodiquement si on doit s'arrêter
                        logger.debug("Aucune notification depuis 10s...")
                        continue
                        
                    except Exception as e:
                        logger.error(f"Erreur lors de la lecture: {e}")
                        break
                        
            except Exception as e:
                logger.error(f"Erreur dans la boucle IDLE: {e}")
                await asyncio.sleep(5)  # Attendre avant de réessayer
                
            finally:
                # Sortir du mode IDLE
                try:
                    if hasattr(self, 'imap') and self.imap:
                        logger.debug("Sortie du mode IDLE...")
                        self.imap.send(b"DONE\r\n")
                        # Lire la réponse
                        await asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda: self.imap.readline()
                        )
                except Exception as e:
                    logger.error(f"Erreur lors de la sortie du mode IDLE: {e}")
    
    async def _async_get_response(self) -> Optional[str]:
        """Lit de manière asynchrone la réponse du serveur"""
        loop = asyncio.get_event_loop()
        try:
            # Utiliser run_in_executor pour les opérations bloquantes
            response = await loop.run_in_executor(
                None,
                lambda: self.imap._get_line().decode('utf-8', errors='replace').strip()
            )
            return response
        except Exception as e:
            logger.error(f"Erreur de lecture de la réponse: {e}")
            return None

    async def fetch_email(self, uid: str) -> Optional[bytes]:
        """Récupère un email par son UID"""
        try:
            if not self.imap or self.imap.state != 'SELECTED':
                if not await self.connect():
                    return None
            
            status, data = self.imap.uid('FETCH', uid, '(RFC822)')
            if status == 'OK' and data and data[0] and len(data[0]) > 1:
                return data[0][1]
        except Exception as e:
            logger.error(f"Erreur lors de la récupération de l'email {uid}: {e}")
        return None

    async def get_unread_uids(self) -> list[str]:
        """Récupère les UIDs des emails non lus"""
        try:
            if not self.imap or self.imap.state != 'SELECTED':
                if not await self.connect():
                    logger.error("Impossible de se connecter pour récupérer les emails non lus")
                    return []
            
            logger.debug("Recherche d'emails non lus...")
            status, data = self.imap.uid('SEARCH', None, 'UNSEEN')
            
            if status != 'OK':
                logger.error(f"Échec de la recherche d'emails: {data}")
                return []
                
            if not data or not data[0]:
                logger.debug("Aucun email non lu trouvé")
                return []
                
            uids = data[0].split()
            logger.info(f"{len(uids)} email(s) non lu(s) trouvé(s)")
            return uids
            
        except imaplib.IMAP4.error as e:
            logger.error(f"Erreur IMAP lors de la recherche d'emails: {e}")
            # En cas d'erreur, forcer une reconnexion la prochaine fois
            if self.imap:
                try:
                    self.imap.logout()
                except:
                    pass
                self.imap = None
        except Exception as e:
            logger.error(f"Erreur inattendue lors de la recherche d'emails: {e}", exc_info=True)
            
        return []

    async def mark_as_read(self, uid: str) -> bool:
        """Marque un email comme lu"""
        try:
            if not self.imap or self.imap.state != 'SELECTED':
                if not await self.connect():
                    return False
            
            # Utilisation d'une raw string pour éviter l'avertiment d'échappement
            status, _ = self.imap.uid('STORE', uid, '+FLAGS', r'(\Seen)')
            return status == 'OK'
        except Exception as e:
            logger.error(f"Erreur lors du marquage comme lu de l'email {uid}: {e}")
            return False
