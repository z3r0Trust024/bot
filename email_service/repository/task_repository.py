"""
Task Repository – Phase 2 (stable)

Responsable de la persistance des Tasks dans MongoDB.
Autonome : gère sa propre connexion Mongo.
Aucune logique d'exécution, aucune logique IMAP.
"""
from datetime import datetime
from typing import Optional, List
from pymongo import MongoClient, ASCENDING
import logging

from email_service.config.settings import settings
from email_service.models.task import Task, TaskStatus

logger = logging.getLogger(__name__)

class TaskRepository:
    def __init__(self):
        self.client = MongoClient(settings.MONGO_URI)
        self.db = self.client[settings.MONGO_DB]
        self.collection = self.db["tasks"]
        self._ensure_indexes()
        self._cleanup_old_tasks()

    def _ensure_indexes(self):
        """Crée les index MongoDB nécessaires"""
        try:
            self.collection.create_index([("task_id", ASCENDING)], unique=True)
            self.collection.create_index([("status", ASCENDING)])
            self.collection.create_index([("type", ASCENDING)])
            logger.debug("Task collection indexes created")
        except Exception as e:
            logger.warning(f"Failed to create task indexes: {e}")

    def _cleanup_old_tasks(self):
        """
        Nettoie les anciennes tâches avec le statut 'error'
        en les convertissant en 'failed' pour la compatibilité.
        """
        try:
            # Mettre à jour les tâches avec statut 'error' vers 'failed'
            result = self.collection.update_many(
                {"status": "error"},
                {"$set": {"status": "failed"}}
            )
            if result.modified_count > 0:
                logger.info(f"Converted {result.modified_count} tasks from 'error' to 'failed'")
        except Exception as e:
            logger.warning(f"Error cleaning up old tasks: {e}")

    def create(self, task: Task) -> Task:
        """Crée une nouvelle tâche"""
        self.collection.insert_one(task.dict())
        return task

    def get_by_id(self, task_id: str) -> Optional[Task]:
        """Récupère une tâche par son ID"""
        data = self.collection.find_one({"task_id": task_id})
        return Task(**data) if data else None

    def list(self) -> List[Task]:
        """Liste toutes les tâches"""
        tasks = []
        for doc in self.collection.find():
            try:
                # Convertir 'error' en 'failed' avant création de l'objet
                if doc.get('status') == 'error':
                    doc['status'] = 'failed'
                tasks.append(Task(**doc))
            except Exception as e:
                logger.error(f"Error loading task {doc.get('task_id', 'N/A')}: {e}")
                continue
        return tasks

    def update_status(self, task_id: str, status: TaskStatus) -> None:
        """Met à jour le statut d'une tâche"""
        update = {
            "status": status.value if isinstance(status, TaskStatus) else status,
            "last_activity_at": datetime.utcnow(),
        }

        if status == TaskStatus.RUNNING:
            update["started_at"] = datetime.utcnow()

        if status in (TaskStatus.STOPPED, TaskStatus.COMPLETED, TaskStatus.FAILED):
            update["stopped_at"] = datetime.utcnow()

        self.collection.update_one(
            {"task_id": task_id},
            {"$set": update},
        )

    def close(self):
        """Ferme la connexion MongoDB"""
        if self.client:
            self.client.close()
            logger.debug("TaskRepository MongoDB connection closed")