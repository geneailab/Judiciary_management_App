"""
Field-level encryption utilities for sensitive data
Provides encryption/decryption for sensitive fields in the judiciary system
"""

import base64
import json
import logging
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.utils.functional import cached_property

logger = logging.getLogger(__name__)

class EncryptionManager:
    """
    Manages encryption/decryption operations for sensitive data
    """
    
    def __init__(self, key_name: str = 'default'):
        self.key_name = key_name
        self._fernet = None
    
    @cached_property
    def fernet(self):
        """Get Fernet cipher instance"""
        if not hasattr(settings, 'ENCRYPTION_KEYS'):
            raise ImproperlyConfigured("ENCRYPTION_KEYS not configured in settings")
        
        if self.key_name not in settings.ENCRYPTION_KEYS:
            raise ImproperlyConfigured(f"Encryption key '{self.key_name}' not found")
        
        key = settings.ENCRYPTION_KEYS[self.key_name]
        return Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """Encrypt string data"""
        try:
            if not data:
                return data
            
            encrypted_data = self.fernet.encrypt(data.encode('utf-8'))
            return base64.urlsafe_b64encode(encrypted_data).decode('utf-8')
            
        except Exception as e:
            logger.error(f"Encryption error: {str(e)}")
            raise
    
    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt string data"""
        try:
            if not encrypted_data:
                return encrypted_data
            
            # Decode from base64
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_data.encode('utf-8'))
            decrypted_data = self.fernet.decrypt(encrypted_bytes)
            return decrypted_data.decode('utf-8')
            
        except Exception as e:
            logger.error(f"Decryption error: {str(e)}")
            raise
    
    def encrypt_json(self, data: dict) -> str:
        """Encrypt JSON data"""
        try:
            json_str = json.dumps(data, sort_keys=True)
            return self.encrypt(json_str)
        except Exception as e:
            logger.error(f"JSON encryption error: {str(e)}")
            raise
    
    def decrypt_json(self, encrypted_data: str) -> dict:
        """Decrypt JSON data"""
        try:
            json_str = self.decrypt(encrypted_data)
            return json.loads(json_str)
        except Exception as e:
            logger.error(f"JSON decryption error: {str(e)}")
            raise

class EncryptedField(models.TextField):
    """
    Django model field that automatically encrypts/decrypts data
    """
    
    def __init__(self, key_name: str = 'default', *args, **kwargs):
        self.key_name = key_name
        super().__init__(*args, **kwargs)
    
    def from_db_value(self, value, expression, connection):
        """Decrypt value when loading from database"""
        if value is None:
            return value
        
        try:
            encryption_manager = EncryptionManager(self.key_name)
            return encryption_manager.decrypt(value)
        except Exception as e:
            logger.error(f"Error decrypting field value: {str(e)}")
            return None
    
    def to_python(self, value):
        """Convert value to Python object"""
        if value is None:
            return value
        
        if isinstance(value, str):
            return value
        
        return str(value)
    
    def get_prep_value(self, value):
        """Encrypt value before saving to database"""
        if value is None:
            return value
        
        try:
            encryption_manager = EncryptionManager(self.key_name)
            return encryption_manager.encrypt(str(value))
        except Exception as e:
            logger.error(f"Error encrypting field value: {str(e)}")
            raise

class EncryptedJSONField(models.TextField):
    """
    Django model field for encrypted JSON data
    """
    
    def __init__(self, key_name: str = 'default', *args, **kwargs):
        self.key_name = key_name
        super().__init__(*args, **kwargs)
    
    def from_db_value(self, value, expression, connection):
        """Decrypt JSON value when loading from database"""
        if value is None:
            return value
        
        try:
            encryption_manager = EncryptionManager(self.key_name)
            return encryption_manager.decrypt_json(value)
        except Exception as e:
            logger.error(f"Error decrypting JSON field value: {str(e)}")
            return {}
    
    def to_python(self, value):
        """Convert value to Python object"""
        if value is None:
            return value
        
        if isinstance(value, dict):
            return value
        
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return {}
        
        return {}
    
    def get_prep_value(self, value):
        """Encrypt JSON value before saving to database"""
        if value is None:
            return value
        
        try:
            encryption_manager = EncryptionManager(self.key_name)
            return encryption_manager.encrypt_json(value)
        except Exception as e:
            logger.error(f"Error encrypting JSON field value: {str(e)}")
            raise

def generate_encryption_key() -> str:
    """Generate a new encryption key"""
    return Fernet.generate_key().decode('utf-8')

def derive_key_from_password(password: str, salt: bytes = None) -> bytes:
    """Derive encryption key from password using PBKDF2"""
    if salt is None:
        import os
        salt = os.urandom(16)
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    return key

# Utility functions for common encryption operations
def encrypt_sensitive_data(data: str, key_name: str = 'default') -> str:
    """Encrypt sensitive data"""
    encryption_manager = EncryptionManager(key_name)
    return encryption_manager.encrypt(data)

def decrypt_sensitive_data(encrypted_data: str, key_name: str = 'default') -> str:
    """Decrypt sensitive data"""
    encryption_manager = EncryptionManager(key_name)
    return encryption_manager.decrypt(encrypted_data)

def encrypt_json_data(data: dict, key_name: str = 'default') -> str:
    """Encrypt JSON data"""
    encryption_manager = EncryptionManager(key_name)
    return encryption_manager.encrypt_json(data)

def decrypt_json_data(encrypted_data: str, key_name: str = 'default') -> dict:
    """Decrypt JSON data"""
    encryption_manager = EncryptionManager(key_name)
    return encryption_manager.decrypt_json(encrypted_data)
