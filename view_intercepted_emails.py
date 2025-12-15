"""
Visualise les emails interceptés dans MongoDB
"""
import sys
import os
from pymongo import MongoClient
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from email_service.config.settings import settings

def view_intercepted_emails(limit=20):
    """Affiche les emails interceptés"""
    print("📧 EMAILS INTERCEPTÉS - Email Service")
    print("=" * 80)
    
    client = None
    try:
        # Connexion MongoDB
        client = MongoClient(settings.MONGO_URI)
        db = client[settings.MONGO_DB]
        
        if "emails" not in db.list_collection_names():
            print("❌ Collection 'emails' non trouvée")
            return
        
        # Compter les emails
        total = db.emails.count_documents({})
        print(f"📊 Total emails stockés: {total}")
        
        if total == 0:
            print("ℹ️  Aucun email intercepté pour le moment")
            return
        
        # Récupérer les derniers emails
        emails = db.emails.find().sort("synced_at", -1).limit(limit)
        
        print(f"\n📨 Derniers {limit} emails interceptés:")
        print("-" * 80)
        
        for i, email in enumerate(emails, 1):
            print(f"\n{i}. ID: {email.get('id', 'N/A')}")
            print(f"   Sujet: {email.get('subject', 'Sans sujet')}")
            print(f"   De: {email.get('from_email', 'N/A')} ({email.get('from_name', 'N/A')})")
            print(f"   À: {', '.join(email.get('to_email', []))}")
            
            # Date
            synced = email.get('synced_at')
            if synced:
                if isinstance(synced, datetime):
                    synced_str = synced.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    synced_str = synced
                print(f"   Intercepté: {synced_str}")
            
            # Métadonnées
            print(f"   Dossier: {email.get('folder', 'INBOX')}")
            print(f"   Non lu: {email.get('is_unread', True)}")
            print(f"   Statut: {email.get('status', 'unread')}")
            
            # Labels et règles
            labels = email.get('labels', [])
            if labels:
                print(f"   Labels: {', '.join(labels)}")
            
            rules = email.get('applied_by_rules', [])
            if rules:
                print(f"   Règles appliquées: {len(rules)}")
                for rule_id in rules[:3]:  # Afficher max 3 règles
                    print(f"     - {rule_id[:8]}...")
            
            # Aperçu du contenu
            body_preview = email.get('body_preview', '')
            if body_preview and len(body_preview) > 100:
                print(f"   Aperçu: {body_preview[:100]}...")
            
            print("-" * 80)
        
        # Statistiques
        print(f"\n📈 STATISTIQUES:")
        print("-" * 80)
        
        # Par statut
        pipeline_status = [
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]
        stats_status = list(db.emails.aggregate(pipeline_status))
        print("   Par statut:")
        for stat in stats_status:
            print(f"     {stat['_id']}: {stat['count']}")
        
        # Par expéditeur (top 5)
        pipeline_sender = [
            {"$group": {"_id": "$from_email", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 5}
        ]
        stats_sender = list(db.emails.aggregate(pipeline_sender))
        print("\n   Top 5 expéditeurs:")
        for sender in stats_sender:
            print(f"     {sender['_id']}: {sender['count']}")
        
        # Par dossier
        pipeline_folder = [
            {"$group": {"_id": "$folder", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]
        stats_folder = list(db.emails.aggregate(pipeline_folder))
        print("\n   Par dossier:")
        for folder in stats_folder:
            print(f"     {folder['_id']}: {folder['count']}")
        
        # Emails avec pièces jointes
        with_attachments = db.emails.count_documents({"has_attachment": True})
        print(f"\n   Avec pièces jointes: {with_attachments}")
        
        # Emails traités par règles
        with_rules = db.emails.count_documents({"applied_by_rules": {"$exists": True, "$ne": []}})
        print(f"   Traités par règles: {with_rules}")
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
    finally:
        if client:
            client.close()

def view_tasks():
    """Affiche les tâches"""
    print("\n\n🎯 TÂCHES - Email Service")
    print("=" * 80)
    
    client = None
    try:
        client = MongoClient(settings.MONGO_URI)
        db = client[settings.MONGO_DB]
        
        if "tasks" not in db.list_collection_names():
            print("❌ Collection 'tasks' non trouvée")
            return
        
        # Compter les tâches
        total = db.tasks.count_documents({})
        print(f"📊 Total tâches: {total}")
        
        if total == 0:
            print("ℹ️  Aucune tâche")
            return
        
        # Récupérer les dernières tâches
        tasks = db.tasks.find().sort("created_at", -1).limit(10)
        
        print(f"\n📋 Dernières {min(10, total)} tâches:")
        print("-" * 80)
        
        for i, task in enumerate(tasks, 1):
            print(f"\n{i}. ID: {task.get('task_id', 'N/A')}")
            print(f"   Type: {task.get('type', 'N/A')}")
            print(f"   Statut: {task.get('status', 'N/A')}")
            print(f"   Mode: {task.get('mode', 'N/A')}")
            
            # Dates
            created = task.get('created_at')
            if created:
                if isinstance(created, datetime):
                    created_str = created.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    created_str = created
                print(f"   Créée: {created_str}")
            
            started = task.get('started_at')
            if started:
                if isinstance(started, datetime):
                    started_str = started.strftime("%Y-%m-%d %H:%M:%S")
                else:
                    started_str = started
                print(f"   Début: {started_str}")
            
            # Paramètres
            params = task.get('params', {})
            if params:
                print(f"   Paramètres:")
                for key, value in params.items():
                    if value:
                        print(f"     {key}: {value}")
            
            print("-" * 80)
        
    except Exception as e:
        print(f"❌ Erreur: {e}")
    finally:
        if client:
            client.close()

def view_rules():
    """Affiche les règles depuis Rules Service"""
    print("\n\n⚙️  RÈGLES - Rules Service")
    print("=" * 80)
    
    try:
        import requests
        
        response = requests.get("http://localhost:8100/api/v1/rules", timeout=5)
        
        if response.status_code == 200:
            rules = response.json()
            print(f"📊 Total règles: {len(rules)}")
            
            if rules:
                # Filtrer règles activées
                enabled_rules = [r for r in rules if r.get('enabled', False)]
                disabled_rules = [r for r in rules if not r.get('enabled', True)]
                
                print(f"   Activées: {len(enabled_rules)}")
                print(f"   Désactivées: {len(disabled_rules)}")
                
                if enabled_rules:
                    print(f"\n📋 Règles activées:")
                    print("-" * 80)
                    
                    for i, rule in enumerate(enabled_rules[:5], 1):  # Afficher max 5
                        print(f"\n{i}. {rule.get('name', 'Sans nom')}")
                        print(f"   ID: {rule.get('id', 'N/A')}")
                        print(f"   Bot ID: {rule.get('bot_id', 'Aucun')}")
                        
                        # Critères
                        criteria = rule.get('criteria', {})
                        if criteria:
                            print(f"   Critères:")
                            for key, value in criteria.items():
                                if value:
                                    print(f"     {key}: {value}")
                        
                        print("-" * 80)
        else:
            print(f"❌ Erreur: {response.status_code}")
            
    except Exception as e:
        print(f"⚠️  Rules Service non disponible: {e}")

def main():
    """Fonction principale"""
    print("🔍 TABLEAU DE BORD - Email Intelligence")
    print("=" * 80)
    
    # Options
    print("\nOptions:")
    print("1. Voir les emails interceptés")
    print("2. Voir les tâches")
    print("3. Voir les règles")
    print("4. Tout afficher")
    print("5. Quitter")
    
    choice = input("\nVotre choix (1-5): ")
    
    if choice == "1":
        view_intercepted_emails()
    elif choice == "2":
        view_tasks()
    elif choice == "3":
        view_rules()
    elif choice == "4":
        view_intercepted_emails()
        view_tasks()
        view_rules()
    elif choice == "5":
        print("👋 Au revoir!")
    else:
        print("❌ Choix invalide")
    
    print("\n" + "=" * 80)
    print("✅ Affichage terminé")

if __name__ == "__main__":
    main()