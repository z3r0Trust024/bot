# email_service/services/email_processor.py
"""Service pour traiter les emails bruts en objets structurés"""
import email
from email import policy
import email.utils
from datetime import datetime
from typing import Tuple, Optional, List
import logging

from shared.models.email import EmailAddress
from email_service.models.email import Email, EmailMetadata
from email_service.utils import clean_html

logger = logging.getLogger(__name__)


class EmailProcessor:
    """
    Traite les emails bruts du serveur IMAP
    en objets Email structurés
    """
    
    @staticmethod
    def _sanitize_email(addr: str) -> Optional[str]:
        """Nettoie une adresse email avant validation."""
        if not addr:
            return None
        addr = addr.strip()
        if ".@" in addr:
            addr = addr.replace(".@", "@", 1)
        if "@" not in addr:
            return None
        return addr

    @staticmethod
    def parse_email_address(address_string: str) -> Optional[EmailAddress]:
        """
        Parse une adresse email avec le nom
        """
        try:
            if not address_string:
                return None

            name, addr = email.utils.parseaddr(address_string)
            addr = EmailProcessor._sanitize_email(addr)
            if not addr:
                return None

            return EmailAddress(
                email=addr,
                name=name if name else None
            )
        except Exception as e:
            logger.debug(f"Failed to parse address '{address_string}': {e}")
            return None
    
    @staticmethod
    def parse_email_addresses(addresses_string: str) -> List[EmailAddress]:
        """
        Parse une liste d'adresses email
        """
        try:
            if not addresses_string:
                return []
            
            addresses = email.utils.getaddresses([addresses_string])
            cleaned = []
            for name, addr in addresses:
                addr = EmailProcessor._sanitize_email(addr)
                if not addr:
                    continue
                try:
                    cleaned.append(EmailAddress(email=addr, name=name if name else None))
                except Exception:
                    continue
            return cleaned
        except Exception as e:
            logger.debug(f"Failed to parse addresses: {e}")
            return []
    
    @staticmethod
    def extract_body(msg) -> Tuple[str, Optional[str]]:
        """
        Extrait le corps du message
        """
        text_body = ""
        html_body = None
        
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    cdisp = part.get('Content-Disposition')
                    
                    # Ignore les pièces jointes
                    if cdisp or ctype.startswith('image/') or ctype == 'application/octet-stream':
                        continue
                    
                    # Préférer le texte brut
                    if ctype == 'text/plain' and not text_body:
                        payload = part.get_payload(decode=True)
                        if payload:
                            text_body = payload.decode(errors='ignore')
                            break
                    
                    # Sinon utiliser HTML
                    if ctype == 'text/html' and not text_body and not html_body:
                        payload = part.get_payload(decode=True)
                        if payload:
                            html_body = payload.decode(errors='ignore')
                            text_body = clean_html(html_body)
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    text = payload.decode(errors='ignore')
                    if 'html' in msg.get_content_type():
                        html_body = text
                        text_body = clean_html(text)
                    else:
                        text_body = text
        except Exception as e:
            logger.warning(f"Error extracting body: {e}")
        
        return text_body.strip(), html_body
    
    @staticmethod
    def extract_attachments(msg) -> List[dict]:
        """Extrait les informations des pièces jointes"""
        attachments = []
        
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    cdisp = part.get('Content-Disposition')
                    if cdisp and 'attachment' in cdisp:
                        filename = part.get_filename()
                        if filename:
                            attachments.append({
                                'filename': filename,
                                'content_type': part.get_content_type(),
                                'size': len(part.get_payload(decode=True)) if part.get_payload(decode=True) else 0
                            })
        except Exception as e:
            logger.warning(f"Error extracting attachments: {e}")
        
        return attachments
    
    @staticmethod
    def process_raw_email(raw_email: bytes, uid: str) -> Optional[Email]:
        """
        Traite un email brut en objet Email
        """
        try:
            msg = email.message_from_bytes(raw_email, policy=policy.default)
            
            # Extraire les headers
            message_id = msg.get('Message-ID', f"<generated-{uid}@unknown>")
            subject = msg.get('Subject', '(Sans sujet)')
            date_str = msg.get('Date', '')
            
            # Parser la date
            try:
                date = email.utils.parsedate_to_datetime(date_str) if date_str else datetime.utcnow()
            except:
                date = datetime.utcnow()
            
            # Parser les adresses
            from_addr = EmailProcessor.parse_email_address(msg.get('From', ''))
            if not from_addr:
                from_addr = EmailAddress(email="unknown@unknown.com")
            
            to_addrs = EmailProcessor.parse_email_addresses(msg.get('To', ''))
            cc_addrs = EmailProcessor.parse_email_addresses(msg.get('Cc', ''))
            bcc_addrs = EmailProcessor.parse_email_addresses(msg.get('Bcc', ''))
            
            # Extraire le corps
            text_body, html_body = EmailProcessor.extract_body(msg)
            body_preview = (text_body[:300] + "...") if len(text_body) > 300 else text_body
            
            # Extraire pièces jointes
            attachments = EmailProcessor.extract_attachments(msg)
            
            # Extraire domaine expéditeur
            sender_domain = from_addr.email.split('@')[-1] if from_addr.email else ""
            
            # Créer les métadonnées
            metadata = EmailMetadata(
                is_multipart=msg.is_multipart(),
                reply_to=EmailProcessor.parse_email_address(msg.get('Reply-To')),
                in_reply_to=msg.get('In-Reply-To'),
                references=msg.get('References', '').split() if msg.get('References') else None
            )
            
            # Créer l'objet Email
            email_obj = Email(
                id=uid,
                imap_uid=uid,
                message_id=message_id,
                subject=subject,
                from_address=from_addr,
                from_email=from_addr.email,
                from_name=from_addr.name,
                sender_domain=sender_domain,
                to_addresses=to_addrs,
                cc_addresses=cc_addrs,
                bcc_addresses=bcc_addrs,
                to_email=[addr.email for addr in to_addrs] if to_addrs else [],
                date=date,
                received_date=date,
                body_text=text_body,
                body_html=html_body,
                has_body_html=bool(html_body),
                body_preview=body_preview,
                has_attachment=len(attachments) > 0,
                attachments=attachments,
                folder="INBOX",
                is_unread=True,
                metadata=metadata,
                synced_at=datetime.utcnow()
            )
            
            logger.debug(f"Processed email: {subject}")
            return email_obj
        except Exception as e:
            logger.error(f"Error processing email {uid}: {e}")
            return None
    
    @staticmethod
    def process_batch(raw_emails: list) -> Tuple[List[Email], list]:
        """
        Traite un batch d'emails bruts
        """
        valid_emails = []
        errors = []
        
        for uid, raw_data in raw_emails:
            email_obj = EmailProcessor.process_raw_email(raw_data, uid)
            
            if email_obj:
                valid_emails.append(email_obj)
            else:
                errors.append({
                    'uid': uid,
                    'error': 'Failed to process email'
                })
        
        return valid_emails, errors