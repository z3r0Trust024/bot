#email_service/services/task_manager.py
"""
Task Manager - Gestionnaire central des tâches SEARCH et WATCH.
Version mise à jour avec support du pool de connexions.
"""
import threading
import logging
from typing import Dict, Optional
from datetime import datetime

from email_service.models.task import Task, TaskStatus, TaskType
from email_service.repository.task_repository import TaskRepository
from email_service.services.search_task_runner import SearchTaskRunner
from email_service.services.watch_task_runner import WatchTaskRunner
from email_service.services.imap_pool import IMAPConnectionPool

logger = logging.getLogger(__name__)


class TaskManager:
    """
    Gestionnaire central des tâches email.
    
    Responsabilités :
    - Création et démarrage des tâches
    - Gestion du cycle de vie des tâches
    - Coordination entre les différents runners
    - Gestion du pool de connexions IMAP
    """
    
    def __init__(
        self, 
        task_repository: TaskRepository, 
        email_api=None, 
        imap_service=None,
        use_connection_pool: bool = True
    ):
        """
        Initialise le TaskManager.
        
        Args:
            task_repository: Repository pour la persistance des tâches
            email_api: API email pour les tâches SEARCH
            imap_service: Service IMAP (optionnel, peut être créé automatiquement)
            use_connection_pool: Utiliser un pool de connexions IMAP
        """
        self.task_repository = task_repository
        self.email_api = email_api
        
        # Initialiser le pool de connexions si demandé
        self.use_connection_pool = use_connection_pool
        self.connection_pool = None
        
        if use_connection_pool:
            self.connection_pool = IMAPConnectionPool(
                max_size=3,  # Taille raisonnable pour éviter la surcharge
                max_idle_time=180,  # 3 minutes
                max_lifetime=1800   # 30 minutes
            )
            self.connection_pool.start()
            logger.info("IMAP connection pool initialized")
        
        # Services IMAP (pour compatibilité descendante)
        self.imap_service = imap_service
        
        # Runners
        self._running_tasks: Dict[str, Task] = {}
        self._watch_runners: Dict[str, WatchTaskRunner] = {}
        self._watch_threads: Dict[str, threading.Thread] = {}
        self._search_runners: Dict[str, SearchTaskRunner] = {}
        
        # Initialiser les runners
        self._runners = {}
        if email_api:
            self._runners[TaskType.SEARCH] = SearchTaskRunner(
                email_api=email_api,
                task_repository=task_repository,
            )
        
        logger.info("TaskManager initialized")
    
    def load_tasks(self) -> None:
        """
        Nettoyage des tâches RUNNING au redémarrage.
        Met à jour leur statut en STOPPED.
        """
        logger.info("Loading tasks from repository...")
        
        for task in self.task_repository.list():
            if task.status == TaskStatus.RUNNING:
                logger.warning(f"Task {task.task_id} was RUNNING, marking as STOPPED")
                self.task_repository.update_status(task.task_id, TaskStatus.STOPPED)
            
            # Nettoyer les références aux anciennes tâches WATCH
            if task.type == TaskType.WATCH and task.status == TaskStatus.RUNNING:
                self._cleanup_watch_task(task.task_id)
        
        logger.info("Tasks loaded and cleaned up")
    
    def start_task(self, task_id: str) -> None:
        """
        Démarre une tâche.
        
        Args:
            task_id: ID de la tâche à démarrer
            
        Raises:
            ValueError: Si la tâche n'est pas trouvée
            RuntimeError: Si les prérequis ne sont pas satisfaits
        """
        task = self.task_repository.get_by_id(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        logger.info(f"Starting task {task_id} (type={task.type}, mode={task.mode})")
        
        # Vérifier les prérequis selon le type de tâche
        if task.type == TaskType.WATCH:
            self._start_watch_task(task)
        elif task.type == TaskType.SEARCH:
            self._start_search_task(task)
        else:
            raise ValueError(f"Unknown task type: {task.type}")
    
    def _start_search_task(self, task: Task):
        """Démarre une tâche SEARCH."""
        runner = self._runners.get(TaskType.SEARCH)
        if not runner:
            raise ValueError(f"No runner for {TaskType.SEARCH}")
        
        # Mettre à jour le statut
        self.task_repository.update_status(task.task_id, TaskStatus.RUNNING)
        self._running_tasks[task.task_id] = task
        
        try:
            # Exécuter la tâche
            runner.run(task)
            
            # Mettre à jour le statut après succès
            self.task_repository.update_status(task.task_id, TaskStatus.COMPLETED)
            logger.info(f"Task {task.task_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Task {task.task_id} failed: {e}")
            self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
            raise
        
        finally:
            # Nettoyer
            self._running_tasks.pop(task.task_id, None)
    
    def _start_watch_task(self, task: Task):
        """Démarre une tâche WATCH."""
        # Vérifier qu'on a un service IMAP
        if not self.imap_service and not self.use_connection_pool:
            raise RuntimeError("IMAP service not configured and connection pool disabled")
        
        # Créer le runner WATCH
        if self.use_connection_pool and self.connection_pool:
            # Utiliser une connexion du pool
            imap_connection = self.connection_pool.get_connection()
            if not imap_connection:
                raise RuntimeError("Failed to get IMAP connection from pool")
            
            runner = WatchTaskRunner(
                imap_service=imap_connection,
                task_repository=self.task_repository,
            )
            
            # Stocker la connexion pour la libérer plus tard
            runner._pooled_connection = imap_connection
            runner._connection_pool = self.connection_pool
            
        else:
            # Utiliser le service IMAP direct
            runner = WatchTaskRunner(
                imap_service=self.imap_service,
                task_repository=self.task_repository,
            )
        
        # Créer et démarrer le thread
        thread = threading.Thread(
            target=self._run_watch_task,
            args=(runner, task),
            daemon=True,
            name=f"WatchTask-{task.task_id[:8]}"
        )
        
        # Stocker les références
        self._watch_runners[task.task_id] = runner
        self._watch_threads[task.task_id] = thread
        self._running_tasks[task.task_id] = task
        
        # Mettre à jour le statut et démarrer
        self.task_repository.update_status(task.task_id, TaskStatus.RUNNING)
        thread.start()
        
        logger.info(f"Watch task {task.task_id} started in thread {thread.name}")
    
    def _run_watch_task(self, runner: WatchTaskRunner, task: Task):
        """
        Exécute une tâche WATCH dans un thread.
        Gère les erreurs et le nettoyage.
        """
        try:
            runner.run(task)
            
            # Si on arrive ici, la tâche s'est terminée normalement
            if not runner._stop_event.is_set():
                self.task_repository.update_status(task.task_id, TaskStatus.COMPLETED)
                logger.info(f"Watch task {task.task_id} completed normally")
            
        except Exception as e:
            logger.exception(f"Watch task {task.task_id} crashed: {e}")
            self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
        
        finally:
            # Nettoyage
            self._cleanup_watch_task(task.task_id, runner)
    
    def _cleanup_watch_task(self, task_id: str, runner: Optional[WatchTaskRunner] = None):
        """Nettoie les ressources d'une tâche WATCH."""
        runner = runner or self._watch_runners.pop(task_id, None)
        
        if runner:
            # Arrêter le runner
            runner.stop()
            
            # Libérer la connexion du pool si elle existe
            if hasattr(runner, '_pooled_connection') and hasattr(runner, '_connection_pool'):
                try:
                    runner._connection_pool.release_connection(runner._pooled_connection)
                    logger.debug(f"Released IMAP connection for task {task_id}")
                except Exception as e:
                    logger.warning(f"Error releasing connection for task {task_id}: {e}")
        
        # Nettoyer le thread (sauf si c'est le thread courant)
        thread = self._watch_threads.pop(task_id, None)
        if thread and thread.is_alive() and thread != threading.current_thread():
            thread.join(timeout=5)
            if thread.is_alive():
                logger.warning(f"Watch thread for task {task_id} did not stop cleanly")
        
        # Nettoyer la référence à la tâche
        self._running_tasks.pop(task_id, None)
        
        logger.debug(f"Cleaned up watch task {task_id}")

    def stop_task(self, task_id: str) -> None:
        """
        Arrête une tâche en cours d'exécution.
        
        Args:
            task_id: ID de la tâche à arrêter
            
        Raises:
            ValueError: Si la tâche n'est pas trouvée
        """
        task = self.task_repository.get_by_id(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        logger.info(f"Stopping task {task_id} (type={task.type})")
        
        if task.type == TaskType.WATCH:
            # Arrêter une tâche WATCH
            runner = self._watch_runners.get(task_id)
            if runner:
                runner.stop()
            
            thread = self._watch_threads.get(task_id)
            if thread and thread.is_alive():
                thread.join(timeout=10)
            
            # Nettoyer les ressources
            self._cleanup_watch_task(task_id)
        
        elif task.type == TaskType.SEARCH:
            # Les tâches SEARCH ne peuvent pas être arrêtées une fois démarrées
            # (elles sont exécutées de manière synchrone)
            logger.warning(f"Cannot stop SEARCH task {task_id} once started")
        
        # Mettre à jour le statut dans la base
        self.task_repository.update_status(task_id, TaskStatus.STOPPED)
        
        logger.info(f"Task {task_id} stopped")
    
    def get_task_status(self, task_id: str) -> Optional[TaskStatus]:
        """
        Récupère le statut d'une tâche.
        
        Args:
            task_id: ID de la tâche
            
        Returns:
            Le statut de la tâche, ou None si non trouvée
        """
        task = self.task_repository.get_by_id(task_id)
        return task.status if task else None
    
    def get_running_tasks(self) -> Dict[str, Task]:
        """
        Récupère les tâches en cours d'exécution.
        
        Returns:
            Dictionnaire des tâches en cours
        """
        return self._running_tasks.copy()
    
    def get_pool_stats(self) -> Optional[dict]:
        """
        Récupère les statistiques du pool de connexions.
        
        Returns:
            Statistiques du pool, ou None si le pool n'est pas utilisé
        """
        if self.connection_pool:
            return self.connection_pool.get_stats()
        return None
    
    def shutdown(self):
        """Arrête proprement le TaskManager."""
        logger.info("Shutting down TaskManager...")
        
        # Arrêter toutes les tâches WATCH
        for task_id in list(self._watch_runners.keys()):
            self.stop_task(task_id)
        
        # Arrêter le pool de connexions
        if self.connection_pool:
            self.connection_pool.stop()
        
        logger.info("TaskManager shutdown complete")