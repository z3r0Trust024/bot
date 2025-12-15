#email_service/services/imap_pool.py

"""
Connection Pool pour IMAP.
Permet de réutiliser les connexions IMAP pour améliorer les performances.
"""
import threading
import time
import logging
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime, timedelta

from email_service.config.settings import settings
from email_service.services.imap_service import IMAPService

logger = logging.getLogger(__name__)


@dataclass
class PooledIMAPConnection:
    """Représente une connexion IMAP dans le pool"""
    connection: IMAPService
    last_used: datetime
    in_use: bool = False
    use_count: int = 0


class IMAPConnectionPool:
    """
    Pool de connexions IMAP.
    
    Caractéristiques :
    - Taille maximale configurable
    - Éviction des connexions inactives
    - Rotation des connexions pour éviter les timeouts
    - Reconnect automatique en cas d'échec
    """
    
    def __init__(
        self,
        max_size: int = 5,
        max_idle_time: int = 300,  # 5 minutes
        max_lifetime: int = 3600,   # 1 heure
        email: Optional[str] = None,
        password: Optional[str] = None
    ):
        """
        Initialise le pool de connexions.
        
        Args:
            max_size: Nombre maximum de connexions dans le pool
            max_idle_time: Temps maximum d'inactivité avant éviction (secondes)
            max_lifetime: Durée de vie maximum d'une connexion (secondes)
            email: Email pour les connexions (optionnel, utilise settings sinon)
            password: Mot de passe (optionnel, utilise settings sinon)
        """
        self.max_size = max_size
        self.max_idle_time = max_idle_time
        self.max_lifetime = max_lifetime
        self.email = email or settings.EMAIL_ADDRESS
        self.password = password or settings.EMAIL_PASSWORD
        
        self._pool: List[PooledIMAPConnection] = []
        self._lock = threading.RLock()
        self._cleanup_thread = None
        self._running = False
        
        logger.info(f"IMAP Connection Pool initialized (max_size={max_size})")
    
    def start(self):
        """Démarre le thread de nettoyage"""
        if not self._running:
            self._running = True
            self._cleanup_thread = threading.Thread(
                target=self._cleanup_loop,
                daemon=True,
                name="IMAPPoolCleanup"
            )
            self._cleanup_thread.start()
            logger.debug("IMAP Connection Pool cleanup thread started")
    
    def stop(self):
        """Arrête le pool et nettoie toutes les connexions"""
        self._running = False
        if self._cleanup_thread:
            self._cleanup_thread.join(timeout=5)
        
        with self._lock:
            for pooled_conn in self._pool:
                try:
                    pooled_conn.connection.disconnect()
                except Exception as e:
                    logger.warning(f"Error disconnecting from pool: {e}")
            self._pool.clear()
        
        logger.info("IMAP Connection Pool stopped")
    
    def get_connection(self) -> Optional[IMAPService]:
        """
        Obtient une connexion IMAP depuis le pool.
        
        Returns:
            Une connexion IMAP utilisable, ou None en cas d'erreur
        """
        with self._lock:
            # Essayer de réutiliser une connexion inactive
            for pooled_conn in self._pool:
                if not pooled_conn.in_use:
                    # Vérifier si la connexion est toujours valide
                    if self._is_connection_valid(pooled_conn):
                        pooled_conn.in_use = True
                        pooled_conn.last_used = datetime.now()
                        pooled_conn.use_count += 1
                        logger.debug(f"Reusing IMAP connection (use_count={pooled_conn.use_count})")
                        return pooled_conn.connection
            
            # Créer une nouvelle connexion si la limite n'est pas atteinte
            if len(self._pool) < self.max_size:
                connection = self._create_new_connection()
                if connection:
                    pooled_conn = PooledIMAPConnection(
                        connection=connection,
                        last_used=datetime.now(),
                        in_use=True,
                        use_count=1
                    )
                    self._pool.append(pooled_conn)
                    logger.debug(f"Created new IMAP connection (pool size={len(self._pool)})")
                    return connection
            
            # Pool plein, attendre qu'une connexion se libère
            logger.warning(f"IMAP pool full ({len(self._pool)}/{self.max_size}), waiting...")
        
        # Attendre un peu et réessayer
        time.sleep(0.5)
        return self.get_connection()
    
    def release_connection(self, connection: IMAPService):
        """
        Libère une connexion dans le pool.
        
        Args:
            connection: La connexion à libérer
        """
        with self._lock:
            for pooled_conn in self._pool:
                if pooled_conn.connection == connection:
                    pooled_conn.in_use = False
                    pooled_conn.last_used = datetime.now()
                    logger.debug("IMAP connection released back to pool")
                    return
        
        # Si la connexion n'est pas dans le pool, la fermer
        logger.warning("Released connection not found in pool, closing it")
        try:
            connection.disconnect()
        except Exception as e:
            logger.debug(f"Error closing orphaned connection: {e}")
    
    def _create_new_connection(self) -> Optional[IMAPService]:
        """Crée une nouvelle connexion IMAP"""
        try:
            connection = IMAPService(self.email, self.password)
            if connection.connect():
                return connection
        except Exception as e:
            logger.error(f"Failed to create IMAP connection: {e}")
        return None
    
    def _is_connection_valid(self, pooled_conn: PooledIMAPConnection) -> bool:
        """
        Vérifie si une connexion du pool est toujours valide.
        
        Args:
            pooled_conn: La connexion à vérifier
            
        Returns:
            True si la connexion est valide
        """
        try:
            # Vérifier la durée de vie
            age = datetime.now() - pooled_conn.last_used
            if age.total_seconds() > self.max_lifetime:
                logger.debug(f"Connection expired (age={age.total_seconds():.0f}s)")
                return False
            
            # Vérifier si la connexion IMAP est toujours active
            if not pooled_conn.connection.connected:
                logger.debug("Connection not connected")
                return False
            
            # Tester la connexion avec une commande simple
            # (cette partie dépend de l'implémentation de IMAPService)
            # Pour l'instant, on suppose qu'elle est valide si connectée
            
            return True
            
        except Exception as e:
            logger.debug(f"Connection validation failed: {e}")
            return False
    
    def _cleanup_loop(self):
        """Boucle de nettoyage des connexions inactives"""
        while self._running:
            time.sleep(60)  # Nettoyer toutes les minutes
            self._cleanup_idle_connections()
    
    def _cleanup_idle_connections(self):
        """Nettoie les connexions inactives ou expirées"""
        with self._lock:
            to_remove = []
            
            for i, pooled_conn in enumerate(self._pool):
                if pooled_conn.in_use:
                    continue  # Ne pas nettoyer les connexions en cours d'utilisation
                
                idle_time = datetime.now() - pooled_conn.last_used
                
                # Supprimer les connexions trop inactives
                if idle_time.total_seconds() > self.max_idle_time:
                    logger.debug(f"Removing idle connection (idle for {idle_time.total_seconds():.0f}s)")
                    to_remove.append(i)
            
            # Supprimer dans l'ordre inverse pour éviter les problèmes d'index
            for i in reversed(to_remove):
                try:
                    self._pool[i].connection.disconnect()
                except Exception as e:
                    logger.debug(f"Error disconnecting during cleanup: {e}")
                del self._pool[i]
            
            if to_remove:
                logger.debug(f"Cleaned up {len(to_remove)} idle connections")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du pool.
        
        Returns:
            Dictionnaire avec les statistiques
        """
        with self._lock:
            total = len(self._pool)
            in_use = sum(1 for conn in self._pool if conn.in_use)
            idle = total - in_use
            
            avg_use_count = 0
            if total > 0:
                avg_use_count = sum(conn.use_count for conn in self._pool) / total
            
            return {
                "total_connections": total,
                "in_use": in_use,
                "idle": idle,
                "max_size": self.max_size,
                "average_use_count": avg_use_count,
                "pool_size": len(self._pool)
            }
    
    def __enter__(self):
        """Context manager entry"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.stop()