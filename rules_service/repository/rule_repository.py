#rules_service/repository/rule_repository.py

"""
Repository pour la gestion des règles dans MongoDB.
Version mise à jour pour travailler avec les bots.
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
import logging

from rules_service.config.settings import settings
from shared.models.rule import Rule, RuleCreate, RuleUpdate

logger = logging.getLogger(__name__)


class RuleRepository:
    """Gestion des règles MongoDB avec modèles partagés"""
    
    def __init__(self):
        self.client = MongoClient(settings.MONGO_URI)
        self.db = self.client[settings.MONGO_DB]
        self.collection: Collection = self.db[settings.RULES_COLLECTION]
        
        # Créer les index
        self._create_indexes()
        
        logger.info(f"RuleRepository initialized for collection: {settings.RULES_COLLECTION}")
    
    def _create_indexes(self):
        """Crée les index MongoDB nécessaires"""
        try:
            # Index sur name (unique)
            self.collection.create_index("name", unique=True, background=True)
            
            # Index sur bot_id pour les recherches fréquentes
            self.collection.create_index("bot_id", background=True)
            
            # Index sur enabled
            self.collection.create_index("enabled", background=True)
            
            # Index sur rule_type
            self.collection.create_index("rule_type", background=True)
            
            # Index sur created_at pour le tri
            self.collection.create_index("created_at", background=True)
            
            # Index composé bot_id + enabled
            self.collection.create_index([("bot_id", 1), ("enabled", 1)], background=True)
            
            logger.debug("Rule collection indexes created")
        except Exception as e:
            logger.warning(f"Failed to create rule indexes: {e}")
    
    def list_rules(self, filters: Optional[Dict[str, Any]] = None) -> List[Rule]:
        """Liste toutes les règles avec filtres optionnels"""
        try:
            query = filters or {}
            cursor = self.collection.find(query).sort("created_at", -1)
            
            rules = []
            for doc in cursor:
                try:
                    rule = self._doc_to_rule(doc)
                    if rule:
                        rules.append(rule)
                except Exception as e:
                    logger.error(f"Error parsing rule document {doc.get('_id')}: {e}")
            
            return rules
        except Exception as e:
            logger.error(f"Error listing rules: {e}")
            return []
    
    def get_rule(self, rule_id: str) -> Optional[Rule]:
        """Récupère une règle par son ID"""
        try:
            if not ObjectId.is_valid(rule_id):
                # Essayer de trouver par name si ce n'est pas un ObjectId
                doc = self.collection.find_one({"name": rule_id})
            else:
                doc = self.collection.find_one({"_id": ObjectId(rule_id)})
            
            return self._doc_to_rule(doc) if doc else None
        except Exception as e:
            logger.error(f"Error getting rule {rule_id}: {e}")
            return None
    
    def create_rule(self, data: RuleCreate) -> Rule:
        """Crée une nouvelle règle"""
        try:
            # Vérifier si une règle avec le même nom existe déjà
            existing = self.collection.find_one({"name": data.name})
            if existing:
                raise ValueError(f"A rule with name '{data.name}' already exists")
            
            now = datetime.utcnow()
            
            # Préparer le document
            rule_dict = data.model_dump(exclude_none=True)
            rule_dict["_id"] = ObjectId()
            rule_dict["created_at"] = now
            rule_dict["updated_at"] = now
            
            # Assurer les valeurs par défaut
            rule_dict.setdefault("enabled", True)
            rule_dict.setdefault("execution_count", 0)
            rule_dict.setdefault("match_count", 0)
            rule_dict.setdefault("error_count", 0)
            rule_dict.setdefault("priority", 1)
            rule_dict.setdefault("tags", [])
            rule_dict.setdefault("config", {})
            
            # Assurer les sous-documents
            if "criteria" not in rule_dict or not rule_dict["criteria"]:
                rule_dict["criteria"] = {}
            if "actions" not in rule_dict or not rule_dict["actions"]:
                rule_dict["actions"] = {}
            
            # Insérer dans MongoDB
            self.collection.insert_one(rule_dict)
            
            # Retourner l'objet Rule
            return self._doc_to_rule(rule_dict)
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error creating rule: {e}")
            raise ValueError(f"Failed to create rule: {str(e)}")
    
    def update_rule(self, rule_id: str, data: RuleUpdate) -> Optional[Rule]:
        """Met à jour une règle existante"""
        try:
            # Récupérer la règle existante
            existing = self.get_rule(rule_id)
            if not existing:
                return None
            
            # Préparer les données de mise à jour
            update_data = data.model_dump(exclude_unset=True, exclude_none=True)
            
            # Ne pas permettre la modification directe de certains champs
            protected_fields = ["_id", "created_at", "execution_count", "match_count", "error_count"]
            for field in protected_fields:
                update_data.pop(field, None)
            
            # Mettre à jour le timestamp
            update_data["updated_at"] = datetime.utcnow()
            
            # Si le nom est modifié, vérifier qu'il n'existe pas déjà
            if "name" in update_data and update_data["name"] != existing.name:
                name_exists = self.collection.find_one({
                    "name": update_data["name"],
                    "_id": {"$ne": ObjectId(rule_id)}
                })
                if name_exists:
                    raise ValueError(f"A rule with name '{update_data['name']}' already exists")
            
            # Mettre à jour dans MongoDB
            query = {"_id": ObjectId(rule_id)} if ObjectId.is_valid(rule_id) else {"name": rule_id}
            result = self.collection.update_one(query, {"$set": update_data})
            
            if result.modified_count == 0:
                logger.warning(f"No changes made to rule {rule_id}")
            
            # Retourner la règle mise à jour
            return self.get_rule(rule_id)
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Error updating rule {rule_id}: {e}")
            return None
    
    def delete_rule(self, rule_id: str) -> bool:
        """Supprime une règle"""
        try:
            query = {"_id": ObjectId(rule_id)} if ObjectId.is_valid(rule_id) else {"name": rule_id}
            result = self.collection.delete_one(query)
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting rule {rule_id}: {e}")
            return False
    
    def increment_execution_count(self, rule_id: str, matched: bool = False, error: bool = False) -> bool:
        """Incrémente les compteurs d'exécution d'une règle"""
        try:
            query = {"_id": ObjectId(rule_id)} if ObjectId.is_valid(rule_id) else {"name": rule_id}
            
            update = {
                "$inc": {"execution_count": 1},
                "$set": {"last_executed": datetime.utcnow()}
            }
            
            if matched:
                update["$inc"]["match_count"] = 1
            
            if error:
                update["$inc"]["error_count"] = 1
            
            result = self.collection.update_one(query, update)
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Error incrementing execution count for rule {rule_id}: {e}")
            return False
    
    def get_rule_stats(self) -> Dict[str, Any]:
        """Récupère les statistiques globales des règles"""
        try:
            # Compter les règles par type
            pipeline = [
                {
                    "$group": {
                        "_id": "$rule_type",
                        "count": {"$sum": 1},
                        "total_executions": {"$sum": "$execution_count"},
                        "avg_executions": {"$avg": "$execution_count"}
                    }
                }
            ]
            
            results = list(self.collection.aggregate(pipeline))
            
            stats = {"total": 0, "by_type": {}}
            for result in results:
                rule_type = result["_id"] or "event_driven"
                stats["by_type"][rule_type] = {
                    "count": result["count"],
                    "total_executions": result["total_executions"],
                    "avg_executions": result["avg_executions"]
                }
                stats["total"] += result["count"]
            
            # Ajouter le compte des règles activées/désactivées
            enabled_count = self.collection.count_documents({"enabled": True})
            disabled_count = self.collection.count_documents({"enabled": False})
            
            stats["enabled"] = enabled_count
            stats["disabled"] = disabled_count
            
            # Ajouter le compte des règles avec/sans bot
            with_bot = self.collection.count_documents({"bot_id": {"$exists": True, "$ne": None}})
            without_bot = self.collection.count_documents({"bot_id": {"$exists": False}})
            
            stats["with_bot"] = with_bot
            stats["without_bot"] = without_bot
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting rule stats: {e}")
            return {"total": 0}
    
    def _doc_to_rule(self, doc: Dict[str, Any]) -> Optional[Rule]:
        """Convertit un document MongoDB en objet Rule"""
        try:
            # Convertir ObjectId en string
            doc_copy = doc.copy()
            doc_copy["id"] = str(doc_copy["_id"])
            doc_copy.pop("_id", None)
            
            # Assurer que les champs optionnels existent
            doc_copy.setdefault("bot_id", None)
            doc_copy.setdefault("description", None)
            doc_copy.setdefault("tags", [])
            doc_copy.setdefault("priority", 1)
            doc_copy.setdefault("execution_count", 0)
            doc_copy.setdefault("match_count", 0)
            doc_copy.setdefault("error_count", 0)
            doc_copy.setdefault("config", {})
            doc_copy.setdefault("criteria", {})
            doc_copy.setdefault("actions", {})
            
            return Rule(**doc_copy)
        except Exception as e:
            logger.error(f"Error converting document to Rule: {e}")
            return None
    
    def close(self):
        """Ferme la connexion MongoDB"""
        if self.client:
            self.client.close()
            logger.debug("RuleRepository MongoDB connection closed")