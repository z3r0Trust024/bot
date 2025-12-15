"""
Script de test pour vérifier l'interception d'emails
"""
import requests
import time
import json
import sys
import os

# Configuration
BASE_URL = "http://localhost:8000"
API_KEY = ""  # Laissez vide si pas d'API key configurée
HEADERS = {"X-API-Key": API_KEY} if API_KEY else {}

def test_health():
    """Teste la santé du service"""
    print("🔍 Test santé du service...")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Service en bonne santé: {data['status']}")
            print(f"   Version: {data.get('version', 'N/A')}")
            return True
        else:
            print(f"❌ Service non disponible: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erreur connexion: {e}")
        return False

def create_watch_task(folder="INBOX", poll_interval=15):
    """Crée une tâche WATCH"""
    print(f"\n🎯 Création tâche WATCH (folder={folder}, interval={poll_interval}s)...")
    
    url = f"{BASE_URL}/api/v1/tasks/watch"
    params = {
        "folder": folder,
        "poll_interval": poll_interval
    }
    
    try:
        response = requests.post(url, headers=HEADERS, params=params)
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Tâche créée:")
            print(f"   ID: {data['task_id']}")
            print(f"   Type: {data['type']}")
            print(f"   Status: {data['status']}")
            return data['task_id']
        else:
            print(f"❌ Erreur création tâche: {response.status_code}")
            print(f"   Message: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return None

def get_running_tasks():
    """Récupère les tâches en cours"""
    print("\n📋 Liste des tâches en cours...")
    try:
        url = f"{BASE_URL}/api/v1/system/running-tasks"
        response = requests.get(url, headers=HEADERS)
        
        if response.status_code == 200:
            data = response.json()
            print(f"   Nombre de tâches en cours: {data['count']}")
            for task in data['tasks']:
                print(f"   - {task['task_id'][:8]}...: {task['type']} - {task['status']}")
            return data['count']
        else:
            print(f"❌ Erreur: {response.status_code}")
            return 0
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return 0

def get_emails_count():
    """Compte les emails dans la base"""
    print("\n📬 Comptage des emails...")
    try:
        url = f"{BASE_URL}/api/v1/emails"
        params = {"limit": 1}
        response = requests.get(url, headers=HEADERS, params=params)
        
        if response.status_code == 200:
            data = response.json()
            print(f"   Total emails stockés: {data['total']}")
            return data['total']
        else:
            print(f"❌ Erreur: {response.status_code}")
            return 0
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return 0

def stop_task(task_id):
    """Arrête une tâche"""
    print(f"\n🛑 Arrêt de la tâche {task_id[:8]}...")
    try:
        url = f"{BASE_URL}/api/v1/tasks/{task_id}/stop"
        response = requests.post(url, headers=HEADERS)
        
        if response.status_code == 200:
            print("✅ Tâche arrêtée")
            return True
        else:
            print(f"❌ Erreur: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def monitor_emails(task_id, duration=60):
    """
    Surveille les emails pendant une durée spécifiée
    """
    print(f"\n👀 Surveillance des emails pendant {duration} secondes...")
    print("   Envoyez des emails à bjandrianantenaina@gmail.com pour tester")
    print("   Appuyez sur Ctrl+C pour arrêter plus tôt\n")
    
    initial_count = get_emails_count()
    start_time = time.time()
    last_count = initial_count
    
    try:
        while time.time() - start_time < duration:
            current_count = get_emails_count()
            
            if current_count > last_count:
                new_emails = current_count - last_count
                print(f"   🎉 {new_emails} nouveau(x) email(s) intercepté(s)!")
                last_count = current_count
            
            # Afficher le temps restant
            elapsed = int(time.time() - start_time)
            remaining = duration - elapsed
            print(f"   ⏱️  Temps écoulé: {elapsed}s / {duration}s", end="\r")
            
            time.sleep(5)  # Vérifier toutes les 5 secondes
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Surveillance interrompue par l'utilisateur")
    
    final_count = get_emails_count()
    intercepted = final_count - initial_count
    
    print(f"\n📊 Résultat surveillance:")
    print(f"   Emails au début: {initial_count}")
    print(f"   Emails à la fin: {final_count}")
    print(f"   Emails interceptés: {intercepted}")
    
    return intercepted

def main():
    """Fonction principale"""
    print("=" * 60)
    print("📧 Test d'interception d'emails - Email Service")
    print("=" * 60)
    
    # Test de santé
    if not test_health():
        print("\n❌ Le service n'est pas disponible. Démarrez-le d'abord.")
        return
    
    # Créer une tâche WATCH
    task_id = create_watch_task(folder="INBOX", poll_interval=15)
    if not task_id:
        return
    
    # Attendre que la tâche démarre
    time.sleep(2)
    
    # Vérifier les tâches en cours
    get_running_tasks()
    
    # Surveiller les emails
    try:
        intercepted = monitor_emails(task_id, duration=120)  # 2 minutes
        
        if intercepted > 0:
            print(f"\n🎊 Test réussi! {intercepted} email(s) intercepté(s)!")
        else:
            print(f"\n⚠️  Aucun email intercepté. Vérifiez:")
            print("   - Que vous envoyez des emails à bjandrianantenaina@gmail.com")
            print("   - Que les logs du service montrent l'interception")
            print("   - Que la configuration IMAP est correcte")
            
    except Exception as e:
        print(f"\n❌ Erreur pendant la surveillance: {e}")
    finally:
        # Arrêter la tâche
        stop_task(task_id)
        
        # Vérifier les emails stockés
        get_emails_count()
    
    print("\n" + "=" * 60)
    print("✅ Test terminé")

if __name__ == "__main__":
    main()