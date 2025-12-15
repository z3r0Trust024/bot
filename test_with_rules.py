"""
Test complet avec création et application de règles
"""
import requests
import time
import json

# Configuration
RULES_SERVICE_URL = "http://localhost:8100"
EMAIL_SERVICE_URL = "http://localhost:8000"

def create_test_rule():
    """Crée une règle de test"""
    print("\n📝 Création d'une règle de test...")
    
    rule_data = {
        "name": "Test - Emails de Gmail",
        "description": "Capture tous les emails de Gmail",
        "rule_type": "event_driven",
        "enabled": True,
        "bot_id": "default",
        "criteria": {
            "sender_domain": "gmail.com",
            "folder": "INBOX",
            "unread_only": True
        },
        "actions": {
            "mark_as_read": True,
            "add_labels": ["test-gmail"],
            "priority": "normal",
            "status": "read"
        }
    }
    
    try:
        response = requests.post(
            f"{RULES_SERVICE_URL}/api/v1/rules",
            json=rule_data,
            timeout=10
        )
        
        if response.status_code == 201:
            rule = response.json()
            print(f"✅ Règle créée:")
            print(f"   ID: {rule['id']}")
            print(f"   Nom: {rule['name']}")
            print(f"   Critères: {rule['criteria']}")
            return rule['id']
        else:
            print(f"❌ Erreur création règle: {response.status_code}")
            print(f"   Message: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return None

def create_test_rule_2():
    """Crée une deuxième règle de test"""
    print("\n📝 Création d'une deuxième règle de test...")
    
    rule_data = {
        "name": "Test - Emails importants",
        "description": "Capture les emails avec 'important' dans le sujet",
        "rule_type": "event_driven",
        "enabled": True,
        "bot_id": "default",
        "criteria": {
            "subject": "important",
            "folder": "INBOX"
        },
        "actions": {
            "add_labels": ["important", "priority"],
            "priority": "high"
        }
    }
    
    try:
        response = requests.post(
            f"{RULES_SERVICE_URL}/api/v1/rules",
            json=rule_data,
            timeout=10
        )
        
        if response.status_code == 201:
            rule = response.json()
            print(f"✅ Règle créée: {rule['name']}")
            return rule['id']
        else:
            print(f"❌ Erreur création règle: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return None

def list_rules():
    """Liste toutes les règles"""
    print("\n📋 Liste des règles disponibles...")
    
    try:
        response = requests.get(
            f"{RULES_SERVICE_URL}/api/v1/rules",
            timeout=5
        )
        
        if response.status_code == 200:
            rules = response.json()
            print(f"✅ Nombre de règles: {len(rules)}")
            for rule in rules[:5]:  # Afficher les 5 premières
                print(f"   - {rule['name']} (enabled: {rule['enabled']})")
            return len(rules)
        else:
            print(f"❌ Erreur: {response.status_code}")
            return 0
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return 0

def start_watch_task(bot_id="default"):
    """Démarre une tâche WATCH"""
    print(f"\n🎯 Démarrage d'une tâche WATCH (bot_id={bot_id})...")
    
    params = {
        "folder": "INBOX",
        "poll_interval": 15,  # Vérification toutes les 15 secondes
        "bot_id": bot_id
    }
    
    try:
        response = requests.post(
            f"{EMAIL_SERVICE_URL}/api/v1/tasks/watch",
            params=params,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Tâche WATCH démarrée:")
            print(f"   ID: {data['task_id']}")
            print(f"   Bot ID: {data.get('bot_id', 'None')}")
            return data['task_id']
        else:
            print(f"❌ Erreur: {response.status_code}")
            print(f"   Message: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return None

def get_emails_with_details():
    """Récupère les emails avec détails"""
    print("\n📬 Liste des emails stockés...")
    
    try:
        response = requests.get(
            f"{EMAIL_SERVICE_URL}/api/v1/emails",
            params={"limit": 10},
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Total emails: {data['total']}")
            
            if data['emails']:
                print("   Derniers emails:")
                for i, email in enumerate(data['emails']):
                    labels = email.get('labels', [])
                    rules = email.get('applied_by_rules', [])
                    print(f"   {i+1}. {email.get('subject', 'Sans sujet')[:40]}...")
                    print(f"      De: {email.get('from_email', 'N/A')}")
                    print(f"      Labels: {labels if labels else 'Aucun'}")
                    print(f"      Règles appliquées: {len(rules)}")
                    print()
            return data['total']
        else:
            print(f"❌ Erreur: {response.status_code}")
            return 0
            
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return 0

def monitor_interception(task_id, duration=180):
    """Surveille l'interception d'emails"""
    print(f"\n👀 Surveillance pendant {duration} secondes...")
    print("   Envoyez des emails à bjandrianantenaina@gmail.com")
    print("   Essayez différents expéditeurs et sujets")
    print("   Appuyez sur Ctrl+C pour arrêter plus tôt\n")
    
    initial_count = get_emails_with_details()
    start_time = time.time()
    
    try:
        while time.time() - start_time < duration:
            # Vérifier le statut des règles
            response = requests.get(f"{EMAIL_SERVICE_URL}/api/v1/rules/status", timeout=5)
            if response.status_code == 200:
                rules_status = response.json()
                cache_count = rules_status['cache']['rules_count']
                print(f"   Règles en cache: {cache_count}", end="")
            
            # Vérifier les emails
            response = requests.get(
                f"{EMAIL_SERVICE_URL}/api/v1/emails", 
                params={"limit": 1},
                timeout=5
            )
            
            if response.status_code == 200:
                data = response.json()
                current_count = data['total']
                elapsed = int(time.time() - start_time)
                print(f" | Emails: {current_count} | Temps: {elapsed}s/{duration}s", end="\r")
            
            time.sleep(5)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Surveillance interrompue")
    except Exception as e:
        print(f"\n⚠️  Erreur: {e}")
    
    final_count = get_emails_with_details()
    intercepted = final_count - initial_count
    
    print(f"\n📊 Résultat:")
    print(f"   Emails interceptés pendant le test: {intercepted}")
    
    return intercepted

def test_rules_filtering():
    """Teste le filtrage par règles"""
    print("\n🧪 Test de filtrage par règles...")
    
    # Créer une règle très spécifique
    rule_data = {
        "name": "TRES SPECIFIQUE - Ne doit pas matcher",
        "description": "Règle très spécifique pour tester le filtrage",
        "rule_type": "event_driven",
        "enabled": True,
        "bot_id": "test-filter",
        "criteria": {
            "from_email": "specific-test-only@example.com",
            "subject": "TEST SPECIFIQUE UNIQUE",
            "folder": "INBOX"
        },
        "actions": {
            "add_labels": ["specific-test"]
        }
    }
    
    try:
        response = requests.post(
            f"{RULES_SERVICE_URL}/api/v1/rules",
            json=rule_data,
            timeout=10
        )
        
        if response.status_code == 201:
            print("✅ Règle spécifique créée")
            print("   Cette règle NE DOIT PAS matcher les emails normaux")
            print("   Seuls les emails de 'specific-test-only@example.com' avec sujet 'TEST SPECIFIQUE UNIQUE' seront stockés")
        else:
            print(f"❌ Erreur création règle: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Erreur: {e}")

def main():
    """Fonction principale"""
    print("=" * 70)
    print("🧪 TEST COMPLET - Interception d'emails avec règles")
    print("=" * 70)
    
    # Vérifier les services
    print("\n1️⃣  Vérification des services...")
    try:
        # Rules Service
        response = requests.get(f"{RULES_SERVICE_URL}/health", timeout=5)
        print(f"✅ Rules Service: {response.status_code}")
        
        # Email Service
        response = requests.get(f"{EMAIL_SERVICE_URL}/health", timeout=5)
        print(f"✅ Email Service: {response.status_code}")
    except Exception as e:
        print(f"❌ Services non disponibles: {e}")
        return
    
    # Créer des règles de test
    print("\n2️⃣  Création de règles de test...")
    rule1_id = create_test_rule()
    rule2_id = create_test_rule_2()
    
    if not rule1_id and not rule2_id:
        print("⚠️  Aucune règle créée, continuation avec règles existantes")
    
    # Lister les règles
    rules_count = list_rules()
    
    if rules_count == 0:
        print("⚠️  Aucune règle disponible. Le système stockera TOUS les emails.")
        print("   Créez des règles dans Rules Service: http://localhost:8100/docs")
    
    # Démarrer une tâche WATCH
    print("\n3️⃣  Configuration de la tâche...")
    task_id = start_watch_task(bot_id="default")
    
    if not task_id:
        print("❌ Impossible de démarrer la tâche")
        return
    
    # Attendre que la tâche démarre
    time.sleep(3)
    
    # Tester le filtrage
    test_rules_filtering()
    
    # Surveiller l'interception
    print("\n4️⃣  Début de la surveillance...")
    intercepted = monitor_interception(task_id, duration=120)  # 2 minutes
    
    # Arrêter la tâche
    print(f"\n5️⃣  Arrêt de la tâche {task_id[:8]}...")
    try:
        response = requests.post(
            f"{EMAIL_SERVICE_URL}/api/v1/tasks/{task_id}/stop",
            timeout=5
        )
        if response.status_code == 200:
            print("✅ Tâche arrêtée")
    except:
        print("⚠️  Erreur lors de l'arrêt")
    
    # Résumé
    print("\n" + "=" * 70)
    print("📊 RÉSUMÉ DU TEST")
    print("=" * 70)
    print(f"   Règles disponibles: {rules_count}")
    print(f"   Emails interceptés: {intercepted}")
    print(f"   Tâche ID: {task_id}")
    print(f"   Bot ID: default")
    
    if intercepted > 0:
        print("\n🎉 TEST RÉUSSI! Les emails sont bien interceptés.")
        print("   Le système fonctionne correctement avec les règles.")
    else:
        print("\n⚠️  Aucun email intercepté pendant le test.")
        print("   Vérifiez:")
        print("   1. Que vous envoyez des emails")
        print("   2. Que les règles sont activées")
        print("   3. Les logs pour les erreurs IMAP")
    
    print("\n🔗 Liens utiles:")
    print(f"   Rules Service: {RULES_SERVICE_URL}/docs")
    print(f"   Email Service: {EMAIL_SERVICE_URL}/docs")

if __name__ == "__main__":
    main()