import requests
import json
import logging
import time
from typing import Dict, List, Optional, Any, Union
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings
from datetime import datetime, timedelta
import hashlib
import hmac

from .models import (
    IntegrationProvider, PaymentTransaction, IntegrationRequest
)

logger = logging.getLogger(__name__)


class BaseIntegrationService:
    """Base class for all integration services"""
    
    def __init__(self, provider: IntegrationProvider):
        self.provider = provider
        self.base_url = provider.base_url
        self.api_key = provider.api_key
        self.api_secret = provider.api_secret
        self.is_test_mode = provider.is_test_mode
        
    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Dict = None,
        headers: Dict = None,
        timeout: int = 30,
        user = None,
        related_object_type: str = None,
        related_object_id: int = None
    ) -> Dict[str, Any]:
        """Make HTTP request to external API with logging and error handling"""
        
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        
        # Prepare headers
        request_headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'JMS-Integration/1.0',
        }
        
        if headers:
            request_headers.update(headers)
        
        # Add authentication
        if self.provider.auth_type == 'api_key':
            request_headers['Authorization'] = f'Bearer {self.api_key}'
        elif self.provider.auth_type == 'basic':
            import base64
            credentials = f"{self.api_key}:{self.api_secret}"
            encoded_credentials = base64.b64encode(credentials.encode()).decode()
            request_headers['Authorization'] = f'Basic {encoded_credentials}'
        
        # Prepare request data
        request_data = json.dumps(data) if data else None
        
        # Create integration request log
        integration_request = IntegrationRequest.objects.create(
            provider=self.provider,
            method=method,
            url=url,
            headers=request_headers,
            request_data=data or {},
            user=user,
            related_object_type=related_object_type,
            related_object_id=related_object_id,
            status='processing'
        )
        
        start_time = time.time()
        
        try:
            # Make the request
            response = requests.request(
                method=method,
                url=url,
                headers=request_headers,
                data=request_data,
                timeout=timeout
            )
            
            processing_time_ms = int((time.time() - start_time) * 1000)
            
            # Parse response
            try:
                response_data = response.json() if response.content else {}
            except json.JSONDecodeError:
                response_data = {'raw_content': response.text}
            
            # Update integration request
            integration_request.response_status_code = response.status_code
            integration_request.response_data = response_data
            integration_request.response_headers = dict(response.headers)
            integration_request.response_timestamp = timezone.now()
            integration_request.processing_time_ms = processing_time_ms
            
            if response.status_code < 400:
                integration_request.status = 'completed'
                result = {
                    'success': True,
                    'status_code': response.status_code,
                    'data': response_data,
                    'processing_time_ms': processing_time_ms
                }
            else:
                integration_request.status = 'failed'
                integration_request.error_message = f"HTTP {response.status_code}: {response.text}"
                result = {
                    'success': False,
                    'status_code': response.status_code,
                    'error': response.text,
                    'data': response_data
                }
            
            integration_request.save()
            return result
            
        except requests.exceptions.Timeout:
            processing_time_ms = int((time.time() - start_time) * 1000)
            integration_request.status = 'timeout'
            integration_request.processing_time_ms = processing_time_ms
            integration_request.error_message = 'Request timeout'
            integration_request.save()
            
            return {
                'success': False,
                'error': 'Request timeout',
                'processing_time_ms': processing_time_ms
            }
            
        except Exception as e:
            processing_time_ms = int((time.time() - start_time) * 1000)
            integration_request.status = 'failed'
            integration_request.processing_time_ms = processing_time_ms
            integration_request.error_message = str(e)
            integration_request.save()
            
            logger.error(f"Integration request failed: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'processing_time_ms': processing_time_ms
            }
    
    def _check_rate_limit(self) -> bool:
        """Check if rate limit allows making a request"""
        cache_key = f"rate_limit:{self.provider.id}:{int(time.time() // 60)}"
        current_count = cache.get(cache_key, 0)
        
        if current_count >= self.provider.rate_limit_per_minute:
            return False
        
        cache.set(cache_key, current_count + 1, 60)
        return True


class PaymentGatewayService(BaseIntegrationService):
    """Service for payment gateway integrations"""
    
    def __init__(self, provider: IntegrationProvider):
        super().__init__(provider)
        self.provider_name = provider.name.lower()
    
    def create_payment(
        self,
        amount: float,
        currency: str,
        description: str,
        payer_name: str,
        payer_email: str,
        payer_phone: str = None,
        payer_id_number: str = None,
        payment_type: str = 'filing_fee',
        case = None,
        efiling = None,
        user = None
    ) -> Dict[str, Any]:
        """Create a payment transaction"""
        
        # Check rate limit
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        # Create payment transaction record
        transaction = PaymentTransaction.objects.create(
            payment_type=payment_type,
            amount=amount,
            currency=currency,
            description=description,
            payer_name=payer_name,
            payer_email=payer_email,
            payer_phone=payer_phone or '',
            payer_id_number=payer_id_number or '',
            provider=self.provider,
            case=case,
            efiling=efiling,
            created_by=user
        )
        
        # Prepare payment data based on provider
        if 'paystack' in self.provider_name:
            return self._create_paystack_payment(transaction)
        elif 'flutterwave' in self.provider_name:
            return self._create_flutterwave_payment(transaction)
        elif 'stripe' in self.provider_name:
            return self._create_stripe_payment(transaction)
        else:
            return self._create_generic_payment(transaction)
    
    def _create_paystack_payment(self, transaction: PaymentTransaction) -> Dict[str, Any]:
        """Create payment using Paystack"""
        endpoint = 'transaction/initialize'
        data = {
            'amount': int(transaction.amount * 100),  # Convert to kobo
            'currency': transaction.currency,
            'email': transaction.payer_email,
            'reference': str(transaction.transaction_id),
            'callback_url': f"{settings.SITE_URL}/api/integrations/payment/callback/",
            'metadata': {
                'transaction_id': str(transaction.transaction_id),
                'payment_type': transaction.payment_type,
                'payer_name': transaction.payer_name
            }
        }
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=transaction.created_by,
            related_object_type='PaymentTransaction',
            related_object_id=transaction.id
        )
        
        if result['success']:
            transaction.external_transaction_id = result['data'].get('reference')
            transaction.provider_response = result['data']
            transaction.save()
            
            return {
                'success': True,
                'transaction_id': str(transaction.transaction_id),
                'payment_url': result['data'].get('authorization_url'),
                'reference': result['data'].get('reference')
            }
        
        return result
    
    def _create_flutterwave_payment(self, transaction: PaymentTransaction) -> Dict[str, Any]:
        """Create payment using Flutterwave"""
        endpoint = 'payments'
        data = {
            'amount': transaction.amount,
            'currency': transaction.currency,
            'email': transaction.payer_email,
            'tx_ref': str(transaction.transaction_id),
            'redirect_url': f"{settings.SITE_URL}/api/integrations/payment/callback/",
            'customer': {
                'name': transaction.payer_name,
                'email': transaction.payer_email,
                'phone_number': transaction.payer_phone
            },
            'meta': {
                'transaction_id': str(transaction.transaction_id),
                'payment_type': transaction.payment_type
            }
        }
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=transaction.created_by,
            related_object_type='PaymentTransaction',
            related_object_id=transaction.id
        )
        
        if result['success']:
            transaction.external_transaction_id = result['data'].get('tx_ref')
            transaction.provider_response = result['data']
            transaction.save()
            
            return {
                'success': True,
                'transaction_id': str(transaction.transaction_id),
                'payment_url': result['data'].get('link'),
                'reference': result['data'].get('tx_ref')
            }
        
        return result
    
    def _create_stripe_payment(self, transaction: PaymentTransaction) -> Dict[str, Any]:
        """Create payment using Stripe"""
        endpoint = 'payment_intents'
        data = {
            'amount': int(transaction.amount * 100),  # Convert to cents
            'currency': transaction.currency.lower(),
            'metadata': {
                'transaction_id': str(transaction.transaction_id),
                'payment_type': transaction.payment_type,
                'payer_name': transaction.payer_name
            },
            'description': transaction.description
        }
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=transaction.created_by,
            related_object_type='PaymentTransaction',
            related_object_id=transaction.id
        )
        
        if result['success']:
            transaction.external_transaction_id = result['data'].get('id')
            transaction.provider_response = result['data']
            transaction.save()
            
            return {
                'success': True,
                'transaction_id': str(transaction.transaction_id),
                'client_secret': result['data'].get('client_secret'),
                'payment_intent_id': result['data'].get('id')
            }
        
        return result
    
    def _create_generic_payment(self, transaction: PaymentTransaction) -> Dict[str, Any]:
        """Create payment using generic payment gateway"""
        endpoint = 'payments'
        data = {
            'amount': transaction.amount,
            'currency': transaction.currency,
            'description': transaction.description,
            'payer': {
                'name': transaction.payer_name,
                'email': transaction.payer_email,
                'phone': transaction.payer_phone
            },
            'reference': str(transaction.transaction_id),
            'callback_url': f"{settings.SITE_URL}/api/integrations/payment/callback/"
        }
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=transaction.created_by,
            related_object_type='PaymentTransaction',
            related_object_id=transaction.id
        )
        
        if result['success']:
            transaction.external_transaction_id = result['data'].get('reference')
            transaction.provider_response = result['data']
            transaction.save()
            
            return {
                'success': True,
                'transaction_id': str(transaction.transaction_id),
                'payment_url': result['data'].get('payment_url'),
                'reference': result['data'].get('reference')
            }
        
        return result
    
    def verify_payment(self, transaction_id: str) -> Dict[str, Any]:
        """Verify payment status"""
        try:
            transaction = PaymentTransaction.objects.get(transaction_id=transaction_id)
        except PaymentTransaction.DoesNotExist:
            return {'success': False, 'error': 'Transaction not found'}
        
        if 'paystack' in self.provider_name:
            return self._verify_paystack_payment(transaction)
        elif 'flutterwave' in self.provider_name:
            return self._verify_flutterwave_payment(transaction)
        elif 'stripe' in self.provider_name:
            return self._verify_stripe_payment(transaction)
        else:
            return self._verify_generic_payment(transaction)
    
    def _verify_paystack_payment(self, transaction: PaymentTransaction) -> Dict[str, Any]:
        """Verify Paystack payment"""
        endpoint = f'transaction/verify/{transaction.external_transaction_id}'
        
        result = self._make_request(
            method='GET',
            endpoint=endpoint,
            user=transaction.created_by,
            related_object_type='PaymentTransaction',
            related_object_id=transaction.id
        )
        
        if result['success']:
            payment_data = result['data']
            if payment_data.get('status') == 'success':
                transaction.status = 'completed'
                transaction.processed_at = timezone.now()
                transaction.provider_response = payment_data
                transaction.save()
                
                return {
                    'success': True,
                    'status': 'completed',
                    'transaction_id': str(transaction.transaction_id)
                }
        
        return result


class DocumentManagementService(BaseIntegrationService):
    """Service for document management system integrations"""
    
    def upload_document(
        self,
        document,
        user = None
    ) -> Dict[str, Any]:
        """Upload document to external DMS"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        # Prepare file data
        files = {
            'file': (document.file.name, document.file, 'application/octet-stream')
        }
        
        data = {
            'title': document.title,
            'description': document.description,
            'document_type': document.document_type.name,
            'metadata': {
                'case_number': document.case.case_number if document.case else None,
                'uploaded_by': user.get_full_name() if user else 'System',
                'file_size': document.file_size,
                'file_hash': document.file_hash
            }
        }
        
        endpoint = 'documents/upload'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user,
            related_object_type='Document',
            related_object_id=document.id
        )
        
        return result
    
    def download_document(self, external_document_id: str, user = None) -> Dict[str, Any]:
        """Download document from external DMS"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        endpoint = f'documents/{external_document_id}/download'
        
        result = self._make_request(
            method='GET',
            endpoint=endpoint,
            user=user
        )
        
        return result
    
    def search_documents(
        self,
        query: str,
        filters: Dict = None,
        user = None
    ) -> Dict[str, Any]:
        """Search documents in external DMS"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'query': query,
            'filters': filters or {}
        }
        
        endpoint = 'documents/search'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result


class CommunicationService(BaseIntegrationService):
    """Service for email and SMS integrations"""
    
    def send_email(
        self,
        to_email: str,
        subject: str,
        message: str,
        html_content: str = None,
        from_email: str = None,
        user = None
    ) -> Dict[str, Any]:
        """Send email through external service"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'to': to_email,
            'subject': subject,
            'text': message,
            'html': html_content,
            'from': from_email or settings.DEFAULT_FROM_EMAIL
        }
        
        endpoint = 'emails/send'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result
    
    def send_sms(
        self,
        to_phone: str,
        message: str,
        user = None
    ) -> Dict[str, Any]:
        """Send SMS through external service"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'to': to_phone,
            'message': message
        }
        
        endpoint = 'sms/send'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result


class GovernmentAPIService(BaseIntegrationService):
    """Service for government API integrations"""
    
    def verify_identity(
        self,
        id_number: str,
        full_name: str,
        date_of_birth: str = None,
        user = None
    ) -> Dict[str, Any]:
        """Verify identity with government database"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'id_number': id_number,
            'full_name': full_name,
            'date_of_birth': date_of_birth
        }
        
        endpoint = 'identity/verify'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result
    
    def get_criminal_record(
        self,
        id_number: str,
        user = None
    ) -> Dict[str, Any]:
        """Get criminal record from government database"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'id_number': id_number
        }
        
        endpoint = 'criminal-record/search'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result
    
    def verify_business_registration(
        self,
        business_number: str,
        user = None
    ) -> Dict[str, Any]:
        """Verify business registration"""
        
        if not self._check_rate_limit():
            return {'success': False, 'error': 'Rate limit exceeded'}
        
        data = {
            'business_number': business_number
        }
        
        endpoint = 'business/verify'
        
        result = self._make_request(
            method='POST',
            endpoint=endpoint,
            data=data,
            user=user
        )
        
        return result


class IntegrationManager:
    """Manager class for handling all integrations"""
    
    def __init__(self):
        self.providers = {}
        self._load_providers()
    
    def _load_providers(self):
        """Load all active integration providers"""
        providers = IntegrationProvider.objects.filter(status='active')
        
        for provider in providers:
            if provider.provider_type == 'payment_gateway':
                self.providers[provider.name] = PaymentGatewayService(provider)
            elif provider.provider_type == 'document_management':
                self.providers[provider.name] = DocumentManagementService(provider)
            elif provider.provider_type in ['email_service', 'sms_service']:
                self.providers[provider.name] = CommunicationService(provider)
            elif provider.provider_type == 'government_api':
                self.providers[provider.name] = GovernmentAPIService(provider)
    
    def get_payment_service(self, provider_name: str = None) -> PaymentGatewayService:
        """Get payment gateway service"""
        if provider_name:
            return self.providers.get(provider_name)
        
        # Get first available payment gateway
        for name, service in self.providers.items():
            if isinstance(service, PaymentGatewayService):
                return service
        
        return None
    
    def get_document_service(self, provider_name: str = None) -> DocumentManagementService:
        """Get document management service"""
        if provider_name:
            return self.providers.get(provider_name)
        
        # Get first available document management service
        for name, service in self.providers.items():
            if isinstance(service, DocumentManagementService):
                return service
        
        return None
    
    def get_communication_service(self, provider_name: str = None) -> CommunicationService:
        """Get communication service"""
        if provider_name:
            return self.providers.get(provider_name)
        
        # Get first available communication service
        for name, service in self.providers.items():
            if isinstance(service, CommunicationService):
                return service
        
        return None
    
    def get_government_service(self, provider_name: str = None) -> GovernmentAPIService:
        """Get government API service"""
        if provider_name:
            return self.providers.get(provider_name)
        
        # Get first available government API service
        for name, service in self.providers.items():
            if isinstance(service, GovernmentAPIService):
                return service
        
        return None
    
    def health_check_all(self) -> Dict[str, Any]:
        """Perform health check on all providers"""
        results = {}
        
        for name, service in self.providers.items():
            try:
                # Simple health check - try to make a basic request
                result = service._make_request('GET', 'health')
                results[name] = {
                    'status': 'healthy' if result['success'] else 'unhealthy',
                    'response_time': result.get('processing_time_ms', 0),
                    'error': result.get('error')
                }
            except Exception as e:
                results[name] = {
                    'status': 'error',
                    'error': str(e)
                }
        
        return results


# Global integration manager instance
integration_manager = IntegrationManager()
