import base64
import hashlib
import os
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
import logging

logger = logging.getLogger(__name__)


class EncryptionManager:
    """
    Advanced encryption manager for sensitive data
    """
    
    def __init__(self):
        self.secret_key = self._get_secret_key()
        self.fernet = Fernet(self.secret_key)
    
    def _get_secret_key(self):
        """Get or generate encryption secret key"""
        secret_key = getattr(settings, 'ENCRYPTION_SECRET_KEY', None)
        
        if not secret_key:
            # Generate a new key if not provided
            secret_key = Fernet.generate_key()
            logger.warning("ENCRYPTION_SECRET_KEY not set. Generated new key. Set this in production!")
        
        return secret_key
    
    def encrypt_field(self, data):
        """Encrypt a single field value"""
        if not data:
            return data
        
        try:
            if isinstance(data, str):
                data_bytes = data.encode('utf-8')
            else:
                data_bytes = str(data).encode('utf-8')
            
            encrypted_data = self.fernet.encrypt(data_bytes)
            return base64.b64encode(encrypted_data).decode('utf-8')
        except Exception as e:
            logger.error(f"Field encryption failed: {str(e)}")
            raise
    
    def decrypt_field(self, encrypted_data):
        """Decrypt a single field value"""
        if not encrypted_data:
            return encrypted_data
        
        try:
            encrypted_bytes = base64.b64decode(encrypted_data.encode('utf-8'))
            decrypted_data = self.fernet.decrypt(encrypted_bytes)
            return decrypted_data.decode('utf-8')
        except Exception as e:
            logger.error(f"Field decryption failed: {str(e)}")
            raise
    
    def encrypt_document(self, file_path, output_path=None):
        """Encrypt an entire document file"""
        try:
            with open(file_path, 'rb') as file:
                file_data = file.read()
            
            encrypted_data = self.fernet.encrypt(file_data)
            
            if output_path:
                with open(output_path, 'wb') as output_file:
                    output_file.write(encrypted_data)
                return output_path
            else:
                return encrypted_data
        except Exception as e:
            logger.error(f"Document encryption failed: {str(e)}")
            raise
    
    def decrypt_document(self, encrypted_file_path, output_path=None):
        """Decrypt an entire document file"""
        try:
            with open(encrypted_file_path, 'rb') as file:
                encrypted_data = file.read()
            
            decrypted_data = self.fernet.decrypt(encrypted_data)
            
            if output_path:
                with open(output_path, 'wb') as output_file:
                    output_file.write(decrypted_data)
                return output_path
            else:
                return decrypted_data
        except Exception as e:
            logger.error(f"Document decryption failed: {str(e)}")
            raise
    
    def generate_hash(self, data, algorithm='sha256'):
        """Generate hash for data integrity verification"""
        if isinstance(data, str):
            data = data.encode('utf-8')
        
        if algorithm == 'sha256':
            return hashlib.sha256(data).hexdigest()
        elif algorithm == 'sha512':
            return hashlib.sha512(data).hexdigest()
        elif algorithm == 'md5':
            return hashlib.md5(data).hexdigest()
        else:
            raise ValueError(f"Unsupported hash algorithm: {algorithm}")
    
    def verify_hash(self, data, expected_hash, algorithm='sha256'):
        """Verify data integrity using hash"""
        actual_hash = self.generate_hash(data, algorithm)
        return actual_hash == expected_hash


class FieldEncryptionMixin:
    """
    Django model mixin for field encryption
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.encryption_manager = EncryptionManager()
    
    def save(self, *args, **kwargs):
        """Override save to encrypt sensitive fields"""
        self._encrypt_sensitive_fields()
        super().save(*args, **kwargs)
    
    def _encrypt_sensitive_fields(self):
        """Encrypt fields marked as sensitive"""
        sensitive_fields = getattr(self, 'ENCRYPTED_FIELDS', [])
        
        for field_name in sensitive_fields:
            if hasattr(self, field_name):
                field_value = getattr(self, field_name)
                if field_value and not self._is_encrypted(field_value):
                    encrypted_value = self.encryption_manager.encrypt_field(field_value)
                    setattr(self, field_name, encrypted_value)
    
    def _decrypt_sensitive_fields(self):
        """Decrypt fields marked as sensitive"""
        sensitive_fields = getattr(self, 'ENCRYPTED_FIELDS', [])
        
        for field_name in sensitive_fields:
            if hasattr(self, field_name):
                field_value = getattr(self, field_name)
                if field_value and self._is_encrypted(field_value):
                    try:
                        decrypted_value = self.encryption_manager.decrypt_field(field_value)
                        setattr(self, field_name, decrypted_value)
                    except Exception as e:
                        logger.error(f"Failed to decrypt field {field_name}: {str(e)}")
    
    def _is_encrypted(self, value):
        """Check if a value appears to be encrypted"""
        if not value or not isinstance(value, str):
            return False
        
        try:
            # Try to decode as base64
            base64.b64decode(value.encode('utf-8'))
            return True
        except Exception:
            return False
    
    def get_decrypted_field(self, field_name):
        """Get decrypted value of a specific field"""
        if field_name not in getattr(self, 'ENCRYPTED_FIELDS', []):
            return getattr(self, field_name)
        
        field_value = getattr(self, field_name)
        if field_value and self._is_encrypted(field_value):
            return self.encryption_manager.decrypt_field(field_value)
        return field_value


# Global encryption manager instance
encryption_manager = EncryptionManager()

