import json
import time
import uuid
from datetime import datetime, timedelta
from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.conf import settings
from django.utils import timezone
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class AuditLogManager:
    """
    Manager for creating and managing audit logs
    """
    
    @staticmethod
    def log_event(event_type, description, user=None, severity=None, **kwargs):
        """Create a new audit log entry"""
        try:
            from .models import SecurityAuditLog
            audit_log = SecurityAuditLog.objects.create(
                event_type=event_type,
                description=description,
                user=user,
                severity=severity,
                **kwargs
            )
            return audit_log
        except Exception as e:
            logger.error(f"Failed to create audit log: {str(e)}")
            return None
    
    @staticmethod
    def log_login_success(user, ip_address, user_agent, session_id):
        """Log successful login"""
        return AuditLogManager.log_event(
            event_type='login_success',
            description=f'User {user.username} logged in successfully',
            user=user,
            severity='low',
            ip_address=ip_address,
            user_agent=user_agent,
            session_id=session_id
        )
    
    @staticmethod
    def log_login_failed(username, ip_address, user_agent, reason):
        """Log failed login attempt"""
        return AuditLogManager.log_event(
            event_type='login_failed',
            description=f'Failed login attempt for user {username}: {reason}',
            severity='high',
            ip_address=ip_address,
            user_agent=user_agent,
            details={'username': username, 'reason': reason}
        )
    
    @staticmethod
    def log_data_access(user, action, object_type, object_id, ip_address):
        """Log data access events"""
        return AuditLogManager.log_event(
            event_type=f'data_{action}',
            description=f'User {user.username} {action} {object_type} {object_id}',
            user=user,
            severity='medium',
            ip_address=ip_address,
            details={'object_type': object_type, 'object_id': object_id}
        )
    
    @staticmethod
    def log_security_alert(alert_type, description, severity='high', **kwargs):
        """Log security alert"""
        return AuditLogManager.log_event(
            event_type='security_alert',
            description=description,
            severity=severity,
            details={'alert_type': alert_type, **kwargs}
        )


# Global audit log manager instance
audit_logger = AuditLogManager()
