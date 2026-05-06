import logging
import hashlib
import hmac
import base64
import json
import html
import re
from typing import Dict, Any, Optional
from django.utils import timezone
from django.conf import settings
from django.core.cache import cache
from .models import Notification, NotificationLog

logger = logging.getLogger(__name__)

class NotificationSecurityService:
    """Simple security service for notifications"""
    
    def sanitize_content(self, content: str) -> str:
        """Sanitize notification content to prevent XSS attacks"""
        # HTML escape to prevent XSS
        sanitized = html.escape(content)
        
        # Remove dangerous patterns
        dangerous_patterns = [
            r'<script.*?</script>',
            r'javascript:',
            r'on\w+\s*=',
            r'<iframe.*?</iframe>'
        ]
        
        for pattern in dangerous_patterns:
            sanitized = re.sub(pattern, '', sanitized, flags=re.IGNORECASE)
        
        return sanitized
    
    def generate_secure_token(self, notification: Notification, purpose: str = 'unsubscribe') -> str:
        """Generate secure token for notification actions"""
        payload = {
            'notification_id': notification.id,
            'recipient_id': notification.recipient.id,
            'purpose': purpose,
            'timestamp': timezone.now().isoformat(),
            'expires': (timezone.now() + timezone.timedelta(days=7)).isoformat()
        }
        
        # Sign the payload
        secret = getattr(settings, 'SECRET_KEY', 'default-secret')
        message = json.dumps(payload, sort_keys=True)
        signature = hmac.new(
            secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        token_data = {
            'payload': payload,
            'signature': signature
        }
        
        return base64.b64encode(json.dumps(token_data).encode()).decode()
    
    def verify_secure_token(self, token: str, purpose: str = 'unsubscribe') -> Optional[Dict[str, Any]]:
        """Verify secure token and return payload if valid"""
        try:
            token_data = json.loads(base64.b64decode(token.encode()).decode())
            payload = token_data['payload']
            signature = token_data['signature']
            
            # Verify signature
            secret = getattr(settings, 'SECRET_KEY', 'default-secret')
            message = json.dumps(payload, sort_keys=True)
            expected_signature = hmac.new(
                secret.encode(),
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(signature, expected_signature):
                return None
            
            # Check expiration
            expires = timezone.datetime.fromisoformat(payload['expires'])
            if timezone.now() > expires:
                return None
            
            # Check purpose
            if payload['purpose'] != purpose:
                return None
            
            return payload
            
        except Exception as e:
            logger.error(f"Error verifying token: {str(e)}")
            return None
    
    def check_rate_limiting(self, user: Any, action: str, limit: int = 100, window: int = 3600) -> bool:
        """Check rate limiting for notification actions"""
        cache_key = f"rate_limit:{action}:{user.id}"
        current_count = cache.get(cache_key, 0)
        
        if current_count >= limit:
            return False
        
        cache.set(cache_key, current_count + 1, window)
        return True
    
    def validate_permissions(self, notification: Notification, user: Any) -> bool:
        """Validate if user has permission to access/modify notification"""
        if notification.recipient == user:
            return True
        
        if user.is_staff or user.is_superuser:
            return True
        
        if user.has_perm('notifications.view_notification'):
            return True
        
        return False
    
    def create_audit_log(self, notification: Notification, action: str, user: Any = None) -> Dict[str, Any]:
        """Create audit log for notification actions"""
        audit_data = {
            'notification_id': notification.id,
            'action': action,
            'timestamp': timezone.now().isoformat(),
            'user_id': user.id if user else None,
            'user_email': user.email if user else None
        }
        
        NotificationLog.objects.create(
            notification=notification,
            event_type=f'audit_{action}',
            details=audit_data
        )
        
        return audit_data
