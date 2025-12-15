# 📧 Email Intelligence & Automation System

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104%2B-green)](https://fastapi.tiangolo.com)
[![MongoDB](https://img.shields.io/badge/MongoDB-7.0%2B-green)](https://mongodb.com)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

**Un système complet d'intelligence et d'automatisation email avec gestion de règles en temps réel.**  
Ce projet permet d'intercepter, traiter et automatiser les actions sur les emails entrants via un système de règles configurables.

## 🌟 Fonctionnalités principales

### 📬 **Interception d'Emails**
- Surveillance en temps réel des boîtes mail (IMAP)
- Pool de connexions pour performances optimales
- Traitement par lots pour efficacité
- Support Gmail, Outlook, et autres fournisseurs IMAP

### ⚡ **Moteur de Règles**
- Création/gestion de règles via API REST
- Filtrage basé sur expéditeur, sujet, contenu, etc.
- Actions configurables : labels, déplacement, marquage, etc.
- Priorisation et ordonnancement des règles

### 🔄 **Système de Tâches**
- Tâches ponctuelles (SEARCH) pour traitement par lots
- Tâches continues (WATCH) pour surveillance en temps réel
- Gestion du cycle de vie des tâches
- Journalisation complète

### 🏗️ **Architecture Microservices**
- Service Email dédié à l'interception
- Service Rules dédié à la gestion des règles
- Communication HTTP asynchrone
- Base de données MongoDB partagée

## 📁 Structure du Projet

```
bot/
├── email_service/          # Service d'interception d'emails
│   ├── api/               # API FastAPI
│   ├── config/            # Configuration
│   ├── models/            # Modèles de données
│   ├── repository/        # Accès aux données
│   ├── services/          # Logique métier
│   └── utils/             # Utilitaires
├── rules_service/         # Service de gestion des règles
│   ├── api/               # API FastAPI
│   ├── config/            # Configuration
│   ├── models/            # Modèles de données
│   ├── repository/        # Accès aux données
│   └── static/            # Interface web
├── shared/                # Modèles partagés
│   └── models/            # Modèles communs
└── requirements/          # Dépendances par service
```

## 🚀 Installation rapide

### Prérequis
- Python 3.11+
- MongoDB 7.0+
- Compte email avec accès IMAP activé

### Installation 

```bash
# 1. Cloner le dépôt
git clone https://github.com/z3r0Trust024/bot.git
cd bot

# 2. Créer un environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows

# 3. Installer les dépendances
pip install -r requirements/email_service.txt
pip install -r requirements/rules_service.txt

# 4. Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos valeurs
```

## ⚙️ Configuration

### Variables d'environnement principales

**Email Service (.env)**
```bash
# IMAP Configuration
EMAIL_ADDRESS=votre_email@gmail.com
EMAIL_PASSWORD=votre_mot_de_passe_app  # Mot de passe d'application pour Gmail
IMAP_SERVER=imap.gmail.com
IMAP_PORT=993

# MongoDB
MONGO_URI=mongodb://localhost:27017
MONGO_DB=email_intelligence

# Rules Service
RULES_SERVICE_URL=http://localhost:8100

# Sécurité
API_KEY=votre_clé_secrète
```

**Rules Service (.env)**
```bash
# MongoDB
MONGO_URI=mongodb://localhost:27017
MONGO_DB=email_intelligence

# Serveur
RULES_HOST=0.0.0.0
RULES_PORT=8100
```

### Configuration Gmail spécifique
1. Activer IMAP dans les paramètres Gmail
2. Créer un mot de passe d'application :
   - Aller à [Compte Google → Sécurité](https://myaccount.google.com/security)
   - "Mots de passe des applications" → Créer
   - Sélectionner "Autre" et nommer "Email Service"
   - Utiliser ce mot de passe dans `EMAIL_PASSWORD`

## 🎯 Utilisation

### Démarrage des services

```bash
# Terminal 1 - Rules Service
cd rules_service
python -m rules_service.api.server

# Terminal 2 - Email Service
cd email_service
python -m email_service.api.server

# Les APIs seront disponibles sur :
# Email Service: http://localhost:8000/docs
# Rules Service: http://localhost:8100/docs
```

### Exemples d'utilisation via API

#### 1. Créer une règle

```bash
curl -X POST "http://localhost:8100/api/v1/rules" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Capture emails importants",
    "description": "Intercepte les emails avec 'important' dans le sujet",
    "rule_type": "event_driven",
    "bot_id": "default",
    "criteria": {
      "subject": "important",
      "folder": "INBOX",
      "unread_only": true
    },
    "actions": {
      "mark_as_read": true,
      "add_labels": ["important", "priority"],
      "priority": "high"
    },
    "enabled": true
  }'
```

#### 2. Démarrer une surveillance en temps réel

```bash
curl -X POST "http://localhost:8000/api/v1/tasks/watch" \
  -H "X-API-Key: votre_clé_api" \
  -d '{
    "folder": "INBOX",
    "poll_interval": 30,
    "bot_id": "default"
  }'
```

#### 3. Vérifier les emails interceptés

```bash
curl -X GET "http://localhost:8000/api/v1/emails?limit=10" \
  -H "X-API-Key: votre_clé_api"
```

#### 4. Obtenir des statistiques

```bash
curl -X GET "http://localhost:8000/health"
```

### Interface Web

Le Rules Service inclut une interface web accessible à :
- http://localhost:8100/ - Interface d'administration
- http://localhost:8100/docs - Documentation API interactive
- http://localhost:8000/docs - Documentation Email Service

## 📖 Guide détaillé

### Modèle de Règles

Les règles se composent de deux parties :

#### **Critères** (criteria)
```json
{
  "from_email": "client@entreprise.com",
  "subject": "facture",
  "body_contains": "paiement",
  "folder": "INBOX",
  "has_attachment": true,
  "date_after": "2024-01-01"
}
```

#### **Actions** (actions)
```json
{
  "mark_as_read": true,
  "add_labels": ["factures", "urgent"],
  "move_to_folder": "Factures",
  "priority": "high",
  "status": "read",
  "send_notification": true
}
```

### Types de Tâches

| Type | Description | Utilisation |
|------|-------------|-------------|
| **SEARCH** | Traitement ponctuel d'emails existants | Synchronisation initiale |
| **WATCH** | Surveillance continue | Monitoring en temps réel |

### Architecture du flux de données

```
┌─────────────┐    HTTP    ┌─────────────┐
│  Email      │───────────>│  Rules      │
│  Service    │<───────────│  Service    │
│  (Port 8000)│   Règles   │  (Port 8100)│
└─────────────┘            └─────────────┘
       │                           │
       ▼                           ▼
┌─────────────┐            ┌─────────────┐
│   MongoDB   │            │   MongoDB   │
│  (emails)   │            │   (rules)   │
└─────────────┘            └─────────────┘
```

## 🔧 Développement

### Structure des tests

```bash
# Tests de connexion
python test_connection.py

# Test d'interception
python test_email_service_only.py

# Test complet avec règles
python test_with_rules.py

# Visualisation des données
python view_intercepted_emails.py
```

### Ajouter une nouvelle action de règle

1. Modifier `shared/models/rule.py` :
```python
class RuleActions(BaseModel):
    # Ajouter votre nouvelle action
    votre_nouvelle_action: Optional[str] = None
```

2. Implémenter l'action dans `email_service/services/rule_applier.py` :
```python
def _apply_rule_actions(self, email: Email, actions: Any):
    # Ajouter la logique
    if actions.votre_nouvelle_action:
        # Implémenter l'action
        pass
```

### Journalisation

Les services utilisent un système de journalisation configurable :

```python
import logging
logger = logging.getLogger(__name__)
logger.info("Message informatif")
logger.warning("Avertissement")
logger.error("Erreur")
```

Niveaux disponibles : DEBUG, INFO, WARNING, ERROR, CRITICAL

## 🐛 Dépannage

### Problèmes courants

#### **Connexion IMAP échouée**
```
❌ Erreur: [AUTHENTICATIONFAILED] Invalid credentials
```
**Solution :**
- Vérifier que IMAP est activé dans les paramètres email
- Utiliser un mot de passe d'application pour Gmail
- Vérifier les paramètres de sécurité du compte

#### **Service Rules non disponible**
```
⚠️ Rules Service non disponible
```
**Solution :**
- Vérifier que le Rules Service est démarré
- Vérifier la variable `RULES_SERVICE_URL`
- Consulter les logs : `python -m rules_service.api.server`

#### **Aucun email intercepté**
```
⚠️ Aucun email intercepté pendant le test
```
**Solution :**
- Vérifier que des emails sont envoyés
- Vérifier les logs pour les erreurs IMAP
- Tester la connexion IMAP directement


## 📊 Monitoring et Maintenance

### Métriques importantes

- Nombre d'emails interceptés par heure
- Temps de traitement moyen par email
- Taux de correspondance des règles
- État des connexions IMAP

### Tâches de maintenance

1. **Nettoyage régulier** :
   ```bash
   # Script de nettoyage des anciennes tâches
   python cleanup_tasks.py
   ```







*[Voir le changelog](CHANGELOG.md) | [Contribuer](CONTRIBUTING.md)*
