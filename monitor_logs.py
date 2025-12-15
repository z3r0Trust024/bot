"""
Script pour surveiller les logs en temps réel
"""
import time
import subprocess
import sys
import os
from datetime import datetime

def tail_logs(log_file="email_service.log", lines=50):
    """Affiche les dernières lignes du fichier de log"""
    if os.path.exists(log_file):
        print(f"\n📄 Dernières {lines} lignes de {log_file}:")
        print("-" * 80)
        try:
            result = subprocess.run(
                ["tail", "-n", str(lines), log_file],
                capture_output=True,
                text=True,
                shell=False
            )
            print(result.stdout)
        except:
            # Fallback pour Windows
            with open(log_file, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                for line in all_lines[-lines:]:
                    print(line.rstrip())
    else:
        print(f"⚠️  Fichier de log non trouvé: {log_file}")

def monitor_live_logs(log_file="email_service.log", duration=300):
    """Surveille les logs en temps réel"""
    print(f"\n👁️  Surveillance des logs en temps réel ({duration} secondes)")
    print("   Appuyez sur Ctrl+C pour arrêter\n")
    
    if not os.path.exists(log_file):
        print(f"❌ Fichier de log non trouvé: {log_file}")
        return
    
    start_time = time.time()
    last_position = os.path.getsize(log_file)
    
    try:
        while time.time() - start_time < duration:
            current_size = os.path.getsize(log_file)
            
            if current_size > last_position:
                # Lire les nouvelles lignes
                with open(log_file, 'r', encoding='utf-8') as f:
                    f.seek(last_position)
                    new_lines = f.read()
                    
                    if new_lines.strip():
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] Nouvelles lignes:")
                        print(new_lines.rstrip())
                    
                    last_position = f.tell()
            
            time.sleep(1)  # Vérifier toutes les secondes
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Surveillance interrompue")

def check_service_status():
    """Vérifie l'état du service"""
    print("🔍 Vérification de l'état du service...")
    
    try:
        import requests
        response = requests.get("http://localhost:8000/health", timeout=3)
        
        if response.status_code == 200:
            print("✅ Service en cours d'exécution")
            return True
        else:
            print(f"⚠️  Service retourne code: {response.status_code}")
            return False
    except:
        print("❌ Service non disponible")
        return False

def main():
    """Fonction principale"""
    print("=" * 80)
    print("📊 Moniteur de logs - Email Service")
    print("=" * 80)
    
    # Vérifier le service
    if not check_service_status():
        print("\n⚠️  Le service n'est pas en cours d'exécution.")
        print("   Démarrez-le avec: python -m email_service.api.server")
        return
    
    # Options
    print("\nOptions:")
    print("1. Voir les derniers logs")
    print("2. Surveiller les logs en temps réel (5 minutes)")
    print("3. Quitter")
    
    choice = input("\nChoisissez une option (1-3): ")
    
    if choice == "1":
        tail_logs("email_service.log", 100)
    elif choice == "2":
        monitor_live_logs("email_service.log", 300)
    elif choice == "3":
        print("👋 Au revoir!")
    else:
        print("❌ Option invalide")

if __name__ == "__main__":
    main()