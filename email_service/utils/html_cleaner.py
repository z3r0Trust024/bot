# email_service/utils/html_cleaner.py
"""Utilitaire pour nettoyer le HTML des emails"""
from bs4 import BeautifulSoup
from typing import Optional


def clean_html(text: Optional[str]) -> str:
    """
    Nettoie le contenu HTML d'un email
    
    Args:
        text: Contenu HTML à nettoyer
        
    Returns:
        Texte nettoyé
    """
    if not text:
        return ""
    
    soup = BeautifulSoup(text, "html.parser")
    
    # Supprime scripts, styles, etc.
    for script in soup(["script", "style", "head", "meta", "link", "noscript"]):
        script.decompose()
    
    # Récupère le texte propre
    text = soup.get_text(separator='\n')
    
    # Nettoie les espaces
    lines = (line.strip() for line in text.splitlines())
    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
    text = '\n'.join(chunk for chunk in chunks if chunk)
    
    return text
