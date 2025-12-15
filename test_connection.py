"""
Script de test pour vérifier la connexion aux services
"""
import sys
import os

# Ajouter le chemin du projet
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def test_mongodb():
    """Teste la connexion MongoDB"""
    try:
        from pymongo import MongoClient
        from email_service.config.settings import settings
        
        print("🔍 Test de connexion MongoDB...")
        client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
        client.server_info()
        print("✅ MongoDB connecté avec succès")
        
        # Lister les bases de données
        dbs = client.list_database_names()
        print(f"   Bases de données disponibles: {dbs}")
        
        # Vérifier la base email_intelligence
        db = client[settings.MONGO_DB]
        collections = db.list_collection_names()
        print(f"   Collections dans {settings.MONGO_DB}: {collections}")
        
        # Vérifier les tâches
        if "tasks" in collections:
            tasks_count = db.tasks.count_documents({})
            print(f"   Nombre de tâches: {tasks_count}")
            
            # Afficher les 5 dernières tâches avec leurs statuts
            print("   Dernières tâches:")
            tasks = db.tasks.find().sort("created_at", -1).limit(5)
            for task in tasks:
                print(f"     - {task.get('task_id', 'N/A')}: {task.get('type', 'N/A')} - {task.get('status', 'N/A')}")
        
        client.close()
        return True
        
    except Exception as e:
        print(f"❌ Erreur MongoDB: {e}")
        return False

def test_imap_settings():
    """Teste la configuration IMAP"""
    try:
        from email_service.config.settings import settings
        
        print("\n🔍 Test de configuration IMAP...")
        print(f"   Email: {settings.EMAIL_ADDRESS}")
        print(f"   Serveur: {settings.IMAP_SERVER}:{settings.IMAP_PORT}")
        print(f"   SSL: {settings.IMAP_USE_SSL}")
        
        if settings.EMAIL_ADDRESS and settings.EMAIL_PASSWORD:
            print("✅ Configuration IMAP valide")
            # Masquer le mot de passe pour la sécurité
            password_preview = settings.EMAIL_PASSWORD[:3] + "..." if len(settings.EMAIL_PASSWORD) > 3 else "***"
            print(f"   Mot de passe: {password_preview}")
            return True
        else:
            print("⚠️  Email ou mot de passe manquant")
            return False
            
    except Exception as e:
        print(f"❌ Erreur configuration IMAP: {e}")
        return False

def test_task_repository():
    """Teste le repository des tâches"""
    try:
        from email_service.repository.task_repository import TaskRepository
        
        print("\n🔍 Test TaskRepository...")
        repo = TaskRepository()
        
        # Compter les tâches
        tasks = repo.list()
        print(f"   Tâches trouvées: {len(tasks)}")
        
        # Afficher les tâches
        if tasks:
            print("   Dernières tâches:")
            for task in tasks[:5]:  # Limiter à 5
                print(f"     - {task.task_id[:8]}...: {task.type} - {task.status}")
        
        # Tester la méthode close
        repo.close()
        print("✅ TaskRepository fonctionnel")
        return True
        
    except Exception as e:
        print(f"❌ Erreur TaskRepository: {e}")
        return False

def test_rules_service_connection():
    """Teste la connexion au Rules Service"""
    try:
        import httpx
        from email_service.config.settings import settings
        
        print("\n🔍 Test connexion Rules Service...")
        print(f"   URL: {settings.RULES_SERVICE_URL}")
        
        # Tester la connexion
        try:
            response = httpx.get(f"{settings.RULES_SERVICE_URL}/health", timeout=5.0)
            if response.status_code == 200:
                print("✅ Rules Service connecté")
                return True
            else:
                print(f"⚠️  Rules Service erreur: {response.status_code}")
                return False
        except httpx.ConnectError:
            print("⚠️  Rules Service non disponible")
            return False
            
    except Exception as e:
        print(f"❌ Erreur test Rules Service: {e}")
        return False

def main():
    """Fonction principale"""
    print("=" * 50)
    print("🧪 Test de connexion des services")
    print("=" * 50)
    
    results = []
    
    # Tester MongoDB
    results.append(("MongoDB", test_mongodb()))
    
    # Tester configuration IMAP
    results.append(("Configuration IMAP", test_imap_settings()))
    
    # Tester TaskRepository
    results.append(("TaskRepository", test_task_repository()))
    
    # Tester Rules Service
    results.append(("Rules Service", test_rules_service_connection()))
    
    print("\n" + "=" * 50)
    print("📊 Résumé des tests:")
    print("=" * 50)
    
    all_ok = True
    for service, success in results:
        status = "✅ OK" if success else "❌ ÉCHEC"
        print(f"   {service}: {status}")
        if not success:
            all_ok = False
    
    if all_ok:
        print("\n🎉 Tous les tests sont passés! Vous pouvez démarrer le service.")
        print("   Commande: python -m email_service.api.server")
    else:
        print("\n⚠️  Certains tests ont échoué. Veuillez vérifier la configuration.")
    
    return all_ok

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)