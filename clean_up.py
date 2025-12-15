"""
Nettoyage des tâches corrompues dans MongoDB
"""
import sys
import os
from pymongo import MongoClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from email_service.config.settings import settings

def cleanup_tasks():
    """Nettoie les tâches avec des statuts invalides"""
    client = None
    try:
        print("🧹 Nettoyage des tâches MongoDB...")
        
        # Connexion à MongoDB
        client = MongoClient(settings.MONGO_URI)
        db = client[settings.MONGO_DB]
        
        if "tasks" not in db.list_collection_names():
            print("⚠️  Collection 'tasks' non trouvée")
            return
        
        # 1. Convertir 'error' en 'failed'
        result = db.tasks.update_many(
            {"status": "error"},
            {"$set": {"status": "failed"}}
        )
        print(f"✅ {result.modified_count} tâches 'error' converties en 'failed'")
        
        # 2. Supprimer les tâches avec des statuts invalides
        valid_statuses = ["created", "running", "paused", "stopped", "completed", "failed"]
        result = db.tasks.delete_many(
            {"status": {"$nin": valid_statuses}}
        )
        print(f"✅ {result.deleted_count} tâches avec statuts invalides supprimées")
        
        # 3. Compter les tâches restantes
        total = db.tasks.count_documents({})
        print(f"📊 Total tâches après nettoyage: {total}")
        
        # 4. Afficher le résumé par statut
        pipeline = [
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]
        
        stats = list(db.tasks.aggregate(pipeline))
        print("\n📈 Répartition par statut:")
        for stat in stats:
            print(f"   {stat['_id']}: {stat['count']}")
        
    except Exception as e:
        print(f"❌ Erreur lors du nettoyage: {e}")
    finally:
        if client:
            client.close()

if __name__ == "__main__":
    cleanup_tasks()