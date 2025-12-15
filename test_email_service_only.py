"""
Test de l'Email Service sans Rules Service
"""
import requests
import time
import sys
import os

# Configuration
EMAIL_SERVICE_URL = "http://localhost:8000"

def test_basic_functionality():
    """Teste les fonctionnalités de base sans Rules Service"""
    print("🔍 Test Email Service sans Rules Service")
    print("=" * 60)
    
    # 1. Test santé
    print("\n1️⃣  Test santé du service...")
    try:
        response = requests.get(f"{EMAIL_SERVICE_URL}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Service: {data['status']}")
            print(f"   Version: {data.get('version', 'N/A')}")
            
            # Vérifier le composant rules_service
            if 'components' in data and 'rules_service' in data['components']:
                rules_status = data['components']['rules_service']
                print(f"   Rules Service: {'✅ Connecté' if rules_status.get('connected') else '❌ Non disponible'}")
        else:
            print(f"❌ Service non disponible: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False
    
    # 2. Test statut règles
    print("\n2️⃣  Test statut règles...")
    try:
        response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/rules/status", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Rules Service URL: {data['rules_service']['url']}")
            print(f"   Disponible: {'✅ Oui' if data['rules_service']['available'] else '❌ Non'}")
            print(f"   Règles en cache: {data['cache']['rules_count']}")
        else:
            print(f"⚠️  Endpoint rules/status non disponible: {response.status_code}")
    except Exception as e:
        print(f"⚠️  Erreur règles statut: {e}")
    
    # 3. Tester une tâche SEARCH (sans règles)
    print("\n3️⃣  Test tâche SEARCH...")
    try:
        params = {
            "folder": "INBOX",
            "from_domain": "gmail.com"
        }
        response = requests.post(f"{EMAIL_SERVICE_URL}/api/v1/sync", params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Tâche créée:")
            print(f"   Task ID: {data['task_id']}")
            print(f"   Type: {data['type']}")
            print(f"   Status: {data['status']}")
        else:
            print(f"❌ Erreur création tâche: {response.status_code}")
            print(f"   Message: {response.text}")
    except Exception as e:
        print(f"❌ Erreur: {e}")
    
    # 4. Vérifier les emails existants
    print("\n4️⃣  Vérification emails stockés...")
    try:
        response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/emails", params={"limit": 5}, timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Emails stockés: {data['total']}")
            if data['emails']:
                print("   Derniers emails:")
                for i, email in enumerate(data['emails'][:3]):
                    print(f"     {i+1}. {email.get('subject', 'Sans sujet')[:50]}...")
        else:
            print(f"⚠️  Erreur récupération emails: {response.status_code}")
    except Exception as e:
        print(f"⚠️  Erreur: {e}")
    
    # 5. Vérifier les tâches en cours
    print("\n5️⃣  Vérification tâches en cours...")
    try:
        response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/system/running-tasks", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Tâches en cours: {data['count']}")
            for task in data['tasks']:
                print(f"   - {task['task_id'][:8]}...: {task['type']} - {task['status']}")
        else:
            print(f"⚠️  Erreur: {response.status_code}")
    except Exception as e:
        print(f"⚠️  Erreur: {e}")
    
    return True

def test_watch_task():
    """Teste la création d'une tâche WATCH"""
    print("\n🎯 Test création tâche WATCH...")
    
    params = {
        "folder": "INBOX",
        "poll_interval": 30
    }
    
    try:
        response = requests.post(f"{EMAIL_SERVICE_URL}/api/v1/tasks/watch", params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            task_id = data['task_id']
            print(f"✅ Tâche WATCH créée: {task_id}")
            
            # Attendre et vérifier qu'elle est en cours
            time.sleep(3)
            
            # Vérifier les tâches en cours
            response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/system/running-tasks", timeout=5)
            if response.status_code == 200:
                tasks_data = response.json()
                task_running = any(t['task_id'] == task_id for t in tasks_data['tasks'])
                if task_running:
                    print(f"✅ Tâche {task_id[:8]}... en cours d'exécution")
                else:
                    print(f"⚠️  Tâche créée mais pas en cours d'exécution")
            
            return task_id
        else:
            print(f"❌ Erreur création tâche: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return None

def main():
    """Fonction principale"""
    print("📧 Test Email Service (Mode autonome)")
    print("=" * 60)
    print("Note: Ce test fonctionne même sans Rules Service")
    print("=" * 60)
    
    # Test de base
    if not test_basic_functionality():
        print("\n❌ Tests de base échoués")
        return
    
    # Demander à l'utilisateur
    print("\n" + "=" * 60)
    print("Options de test:")
    print("1. Tester l'interception d'emails (créer tâche WATCH)")
    print("2. Arrêter ici")
    
    choice = input("\nVotre choix (1-2): ")
    
    if choice == "1":
        task_id = test_watch_task()
        if task_id:
            print(f"\n👀 Tâche WATCH active: {task_id}")
            print("   Envoyez des emails à bjandrianantenaina@gmail.com")
            print("   Les emails devraient être interceptés dans 30 secondes")
            
            # Vérifier les emails périodiquement
            print("\n📊 Surveillance emails (Ctrl+C pour arrêter):")
            last_count = 0
            try:
                for i in range(12):  # 2 minutes
                    response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/emails", params={"limit": 1}, timeout=5)
                    if response.status_code == 200:
                        data = response.json()
                        current_count = data['total']
                        
                        if current_count > last_count:
                            new_emails = current_count - last_count
                            print(f"   🎉 {new_emails} nouveau(x) email(s) intercepté(s)! Total: {current_count}")
                            last_count = current_count
                    
                    print(f"   ⏱️  Attente... ({i*10}s/120s)", end="\r")
                    time.sleep(10)
                    
            except KeyboardInterrupt:
                print("\n\n⏹️  Surveillance arrêtée")
            
            # Arrêter la tâche
            print(f"\n🛑 Arrêt de la tâche {task_id[:8]}...")
            try:
                response = requests.post(f"{EMAIL_SERVICE_URL}/api/v1/tasks/{task_id}/stop", timeout=5)
                if response.status_code == 200:
                    print("✅ Tâche arrêtée")
            except:
                print("⚠️  Erreur lors de l'arrêt")
    
    print("\n" + "=" * 60)
    print("✅ Test terminé!")

if __name__ == "__main__":
    main()