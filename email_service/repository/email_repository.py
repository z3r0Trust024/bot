# email_service/repository/email_repository.py
"""Repository pour gérer les emails dans MongoDB"""
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
import pymongo
from pymongo import MongoClient
from pymongo.collection import Collection
import time

from email_service.config.settings import settings
from email_service.models import Email

logger = logging.getLogger(__name__)


class EmailRepository:
    """Repository pour les opérations CRUD sur les emails"""
    
    def __init__(self):
        """Initialise la connexion MongoDB"""
        self.client = None
        self.db = None
        self.collection: Optional[Collection] = None
        
        # Tentatives de connexion
        max_retries = 3
        last_error = None
        
        for attempt in range(1, max_retries + 1):
            try:
                self.client = MongoClient(
                    settings.MONGO_URI,
                    serverSelectionTimeoutMS=settings.MONGO_CONNECT_TIMEOUT_MS,
                )
                # Tester la connexion
                self.client.server_info()
                self.db = self.client[settings.MONGO_DB]
                self.collection = self.db[settings.MONGO_COLLECTION]
                
                # Créer les index
                self._create_indexes()
                
                logger.info(f"Connected to MongoDB: {settings.MONGO_URI}")
                return
                
            except Exception as e:
                last_error = e
                logger.warning(f"Mongo connection attempt {attempt} failed: {e}")
                if attempt < max_retries:
                    time.sleep(1)
        
        logger.error("Failed to connect to MongoDB after retries")
        raise last_error
    
    def _create_indexes(self):
        """Crée les index MongoDB nécessaires"""
        if self.collection is None:
            return
        
        try:
            # Index sur imap_uid (unique)
            self.collection.create_index("imap_uid", unique=True, background=True)
            
            # Index sur from_email pour les recherches
            self.collection.create_index("from_email", background=True)
            
            # Index sur folder
            self.collection.create_index("folder", background=True)
            
            # Index sur date pour le tri
            self.collection.create_index("date", background=True)
            
            # Index sur status
            self.collection.create_index("status", background=True)
            
            # Index texte pour la recherche full-text
            # Note: Cela nécessite un index text spécifique
            # self.collection.create_index([("subject", "text"), ("body_text", "text")])
            
            logger.info("MongoDB indexes created")
        except Exception as e:
            logger.warning(f"Failed to create indexes: {e}")
    
    def save_email(self, email: Email) -> bool:
        """
        Sauvegarde un email dans MongoDB
        
        Args:
            email: Objet Email à sauvegarder
            
        Returns:
            True si succès
        """
        try:
            if self.collection is None:
                return False
            
            # Convertir en dictionnaire
            email_dict = email.model_dump(by_alias=True)
            
            # Utiliser imap_uid comme _id si présent
            if email.imap_uid:
                email_dict["_id"] = email.imap_uid
            
            # Upsert: insère ou met à jour
            result = self.collection.update_one(
                {"_id": email_dict.get("_id", email.id)},
                {"$set": email_dict},
                upsert=True
            )
            
            return result.acknowledged
        except Exception as e:
            logger.error(f"Error saving email {email.id}: {e}")
            return False
    
    def get_email(self, email_id: str) -> Optional[Email]:
        """
        Récupère un email par ID
        
        Args:
            email_id: ID de l'email (imap_uid ou _id)
            
        Returns:
            L'email ou None
        """
        try:
            if self.collection is None:
                return None
            
            # Essayer d'abord par _id
            doc = self.collection.find_one({"_id": email_id})
            
            # Sinon essayer par imap_uid
            if not doc:
                doc = self.collection.find_one({"imap_uid": email_id})
            
            if doc:
                # Convertir ObjectId en string
                if "_id" in doc:
                    doc["id"] = str(doc["_id"])
                return Email(**doc)
            
            return None
        except Exception as e:
            logger.error(f"Error getting email {email_id}: {e}")
            return None
    
    def update_email(self, email_id: str, update_data: Dict[str, Any]) -> bool:
        """
        Met à jour un email
        
        Args:
            email_id: ID de l'email
            update_data: Données à mettre à jour
            
        Returns:
            True si succès
        """
        try:
            if self.collection is None:
                return False
            
            result = self.collection.update_one(
                {"_id": email_id},
                {"$set": update_data}
            )
            
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating email {email_id}: {e}")
            return False
    
    def search(self, filters: Dict[str, Any], limit: int = 50, skip: int = 0) -> List[Email]:
        """
        Recherche des emails avec filtres
        
        Args:
            filters: Filtres MongoDB
            limit: Nombre maximum de résultats
            skip: Nombre de résultats à sauter
            
        Returns:
            Liste d'emails
        """
        try:
            if self.collection is None:
                return []
            
            cursor = self.collection.find(filters).sort("date", pymongo.DESCENDING).skip(skip).limit(limit)
            emails = []
            
            for doc in cursor:
                try:
                    # Convertir ObjectId en string
                    if "_id" in doc:
                        doc["id"] = str(doc["_id"])
                    emails.append(Email(**doc))
                except Exception as e:
                    logger.warning(f"Error parsing document: {e}")
                    continue
            
            return emails
        except Exception as e:
            logger.error(f"Error searching emails: {e}")
            return []
    
    def count(self, filters: Dict[str, Any]) -> int:
        """
        Compte le nombre d'emails correspondant aux filtres
        
        Args:
            filters: Filtres MongoDB
            
        Returns:
            Nombre d'emails
        """
        try:
            if self.collection is None:
                return 0
            
            return self.collection.count_documents(filters)
        except Exception as e:
            logger.error(f"Error counting emails: {e}")
            return 0
    
    def inbox_stats(self) -> Dict[str, Any]:
        """
        Récupère les statistiques de la boîte mail
        
        Returns:
            Dictionnaire avec les statistiques
        """
        try:
            if self.collection is None:
                return {}
            
            pipeline = [
                {
                    "$facet": {
                        "total": [{"$count": "count"}],
                        "unread": [{"$match": {"is_unread": True}}, {"$count": "count"}],
                        "by_folder": [
                            {"$group": {"_id": "$folder", "count": {"$sum": 1}}}
                        ],
                        "by_sender": [
                            {"$group": {"_id": "$from_email", "count": {"$sum": 1}}},
                            {"$sort": {"count": -1}},
                            {"$limit": 10}
                        ],
                        "by_status": [
                            {"$group": {"_id": "$status", "count": {"$sum": 1}}}
                        ],
                        "by_priority": [
                            {"$group": {"_id": "$priority", "count": {"$sum": 1}}}
                        ]
                    }
                }
            ]
            
            result = list(self.collection.aggregate(pipeline))
            if not result:
                return {}
            
            stats = result[0]
            
            return {
                "total": stats["total"][0]["count"] if stats["total"] else 0,
                "unread": stats["unread"][0]["count"] if stats["unread"] else 0,
                "by_folder": {item["_id"]: item["count"] for item in stats["by_folder"]},
                "by_sender": [{"sender": item["_id"], "count": item["count"]} for item in stats["by_sender"]],
                "by_status": {item["_id"]: item["count"] for item in stats["by_status"]},
                "by_priority": {item["_id"]: item["count"] for item in stats["by_priority"]}
            }
        except Exception as e:
            logger.error(f"Error getting inbox stats: {e}")
            return {}
    
    def close(self):
        """Ferme la connexion MongoDB"""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")