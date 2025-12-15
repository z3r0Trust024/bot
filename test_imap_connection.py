"""
Test spécifique de connexion IMAP
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import imaplib
import ssl
import time

def test_imap_connection():
    """Teste directement la connexion IMAP"""
    from email_service.config.settings import settings
    
    print("🔍 Test direct de connexion IMAP...")
    print(f"   Serveur: {settings.IMAP_SERVER}:{settings.IMAP_PORT}")
    print(f"   Email: {settings.EMAIL_ADDRESS}")
    
    try:
        # Créer le contexte SSL
        context = ssl.create_default_context()
        
        # Se connecter
        print("   Connexion au serveur...")
        mail = imaplib.IMAP4_SSL(
            settings.IMAP_SERVER,
            settings.IMAP_PORT,
            ssl_context=context,
            timeout=30
        )
        
        # Authentification
        print("   Authentification...")
        mail.login(settings.EMAIL_ADDRESS, settings.EMAIL_PASSWORD)
        print("✅ Connexion IMAP réussie!")
        
        # Lister les dossiers
        print("\n📁 Dossiers disponibles:")
        status, folders = mail.list()
        if status == 'OK':
            for folder in folders[:10]:  # Limiter à 10
                print(f"   - {folder.decode()}")
        
        # Sélectionner INBOX
        print("\n📬 Sélection INBOX...")
        status, data = mail.select('INBOX', readonly=True)
        if status == 'OK':
            print(f"   INBOX sélectionné, {data[0].decode()} messages")
            
            # Chercher les emails non lus
            status, data = mail.search(None, 'UNSEEN')
            if status == 'OK':
                unread_count = len(data[0].split())
                print(f"   Emails non lus: {unread_count}")
        
        # Déconnexion
        mail.logout()
        print("\n✅ Test IMAP complété avec succès!")
        return True
        
    except imaplib.IMAP4.error as e:
        print(f"❌ Erreur IMAP: {e}")
        print("   Vérifiez:")
        print("   1. Les identifiants sont corrects")
        print("   2. L'accès IMAP est activé dans Gmail")
        print("   3. Vous utilisez un mot de passe d'application")
        return False
    except Exception as e:
        print(f"❌ Erreur: {e}")
        return False

def check_gmail_requirements():
    """Vérifie les prérequis Gmail"""
    print("\n📋 Vérification prérequis Gmail:")
    
    from email_service.config.settings import settings
    
    # Vérifier le format email
    if "@gmail.com" in settings.EMAIL_ADDRESS:
        print("   ✅ Email Gmail détecté")
        
        # Conseils pour Gmail
        print("\n   🔧 Pour Gmail, assurez-vous que:")
        print("   1. L'accès IMAP est activé:")
        print("      Paramètres Gmail → Tous les paramètres → Transfert et POP/IMAP → Activer IMAP")
        print("   2. Utilisez un mot de passe d'application:")
        print("      Compte Google → Sécurité → Mots de passe des applications")
        print("      Créez un mot de passe pour 'Email Service'")
        print("   3. Autorisez les applications moins sécurisées (si nécessaire):")
        print("      Compte Google → Sécurité → Applications moins sécurisées → Activer")
        
        return True
    else:
        print("   ℹ️  Email non-Gmail détecté")
        return True

if __name__ == "__main__":
    print("=" * 60)
    print("🔐 Test de connexion IMAP")
    print("=" * 60)
    
    # Vérifier les prérequis
    check_gmail_requirements()
    
    # Tester la connexion
    success = test_imap_connection()
    
    if success:
        print("\n🎉 Connexion IMAP OK! Vous pouvez maintenant tester l'interception.")
    else:
        print("\n⚠️  Correction nécessaire avant de continuer.")