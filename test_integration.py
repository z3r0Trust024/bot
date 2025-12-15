"""
Script de test d'intégration entre email_service et rule_engine.
"""
import asyncio
import httpx
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_integration():
    """Teste l'intégration complète entre les services."""
    
    base_urls = {
        "email_service": "http://localhost:8000",
        "rules_service": "http://localhost:8100", 
        "rule_engine": "http://localhost:8200"
    }
    
    # Headers communs
    headers = {
        "X-API-Key": "test-api-key",  # À adapter
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient() as client:
        logger.info("=== TEST D'INTÉGRATION COMPLET ===")
        
        # 1. Vérifier la santé des services
        logger.info("\n1. Vérification de la santé des services...")
        
        for service_name, url in base_urls.items():
            try:
                response = await client.get(f"{url}/health")
                if response.status_code == 200:
                    logger.info(f"✅ {service_name}: {response.json().get('status', 'unknown')}")
                else:
                    logger.error(f"❌ {service_name}: HTTP {response.status_code}")
            except Exception as e:
                logger.error(f"❌ {service_name}: {e}")
        
        # 2. Tester les webhooks
        logger.info("\n2. Test des webhooks...")
        
        try:
            # Tester la connexion au Rule Engine depuis email_service
            response = await client.post(
                f"{base_urls['email_service']}/api/v1/webhooks/test",
                headers=headers
            )
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Test webhook: {result.get('message', 'Success')}")
            else:
                logger.error(f"❌ Test webhook failed: {response.text}")
        except Exception as e:
            logger.error(f"❌ Test webhook error: {e}")
        
        # 3. Créer un bot de test
        logger.info("\n3. Création d'un bot de test...")
        
        test_bot = {
            "name": f"Test Bot {datetime.now().strftime('%H:%M:%S')}",
            "description": "Bot de test pour l'intégration",
            "owner_id": "test_user",
            "bot_type": "email_monitor",
            "tags": ["test", "integration"]
        }
        
        try:
            response = await client.post(
                f"{base_urls['rules_service']}/api/v1/bots",
                json=test_bot,
                headers=headers
            )
            
            if response.status_code == 201:
                bot_data = response.json()
                bot_id = bot_data.get("id")
                logger.info(f"✅ Bot créé: {bot_data.get('name')} (ID: {bot_id})")
                
                # 4. Créer une règle de test pour ce bot
                logger.info("\n4. Création d'une règle de test...")
                
                test_rule = {
                    "name": "Test Rule - Important Emails",
                    "bot_id": bot_id,
                    "description": "Règle de test pour les emails importants",
                    "rule_type": "event_driven",
                    "criteria": {
                        "subject": "important",
                        "priority": "high"
                    },
                    "actions": {
                        "priority": "urgent",
                        "add_labels": ["important", "test"],
                        "send_notification": True,
                        "notification_message": "Email important détecté!"
                    },
                    "enabled": True,
                    "priority": 1