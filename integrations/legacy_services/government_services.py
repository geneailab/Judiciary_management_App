"""
Government E-Services Integration
Integrates with various government services for identity verification, document validation, etc.
"""

import requests
import json
import logging
from typing import Dict, List, Optional, Any
from django.conf import settings
from django.core.cache import cache
from ..models import ExternalSystem, APIConfiguration, IntegrationLog
import time

logger = logging.getLogger(__name__)

class GovernmentServicesService:
    """
    Service for integrating with government e-services
    """
    
    def __init__(self, system_name: str = 'government_services'):
        self.system = ExternalSystem.objects.get(name=system_name)
        self.base_url = self.system.base_url
        self.config = self.system.config
    
    def verify_identity(self, national_id: str, full_name: str, 
                       date_of_birth: str = None) -> Dict[str, Any]:
        """
        Verify identity using government identity verification service
        """
        try:
            api_config = self.system.api_configs.get(name='verify_identity')
            
            request_data = {
                'national_id': national_id,
                'full_name': full_name,
                'date_of_birth': date_of_birth
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'verified': response.get('verified', False),
                'identity_data': response.get('identity_data', {}),
                'verification_date': response.get('verification_date'),
                'confidence_score': response.get('confidence_score', 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error verifying identity: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'verified': False,
                'identity_data': {}
            }
    
    def validate_document(self, document_type: str, document_number: str,
                         document_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Validate official documents (passport, driver's license, etc.)
        """
        try:
            api_config = self.system.api_configs.get(name='validate_document')
            
            request_data = {
                'document_type': document_type,
                'document_number': document_number,
                'document_data': document_data or {}
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'valid': response.get('valid', False),
                'document_info': response.get('document_info', {}),
                'validation_date': response.get('validation_date'),
                'expiry_date': response.get('expiry_date'),
                'status': response.get('status', 'unknown')
            }
            
        except Exception as e:
            logger.error(f"Error validating document: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'valid': False,
                'document_info': {}
            }
    
    def get_corporate_registry_info(self, company_name: str = None,
                                  registration_number: str = None) -> Dict[str, Any]:
        """
        Get corporate registry information
        """
        try:
            api_config = self.system.api_configs.get(name='corporate_registry')
            
            request_data = {}
            if company_name:
                request_data['company_name'] = company_name
            if registration_number:
                request_data['registration_number'] = registration_number
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'company_info': response.get('company_info', {}),
                'registration_status': response.get('registration_status'),
                'directors': response.get('directors', []),
                'shareholders': response.get('shareholders', []),
                'filing_history': response.get('filing_history', [])
            }
            
        except Exception as e:
            logger.error(f"Error getting corporate registry info: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'company_info': {},
                'registration_status': 'unknown'
            }
    
    def get_land_registry_info(self, property_address: str = None,
                             title_deed_number: str = None) -> Dict[str, Any]:
        """
        Get land registry information
        """
        try:
            api_config = self.system.api_configs.get(name='land_registry')
            
            request_data = {}
            if property_address:
                request_data['property_address'] = property_address
            if title_deed_number:
                request_data['title_deed_number'] = title_deed_number
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'property_info': response.get('property_info', {}),
                'ownership_history': response.get('ownership_history', []),
                'encumbrances': response.get('encumbrances', []),
                'title_status': response.get('title_status'),
                'last_updated': response.get('last_updated')
            }
            
        except Exception as e:
            logger.error(f"Error getting land registry info: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'property_info': {},
                'title_status': 'unknown'
            }
    
    def check_criminal_record(self, national_id: str, 
                            full_name: str, date_of_birth: str) -> Dict[str, Any]:
        """
        Check criminal record (with proper authorization)
        """
        try:
            api_config = self.system.api_configs.get(name='criminal_record_check')
            
            request_data = {
                'national_id': national_id,
                'full_name': full_name,
                'date_of_birth': date_of_birth,
                'purpose': 'court_case_verification'
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'has_criminal_record': response.get('has_criminal_record', False),
                'record_summary': response.get('record_summary', {}),
                'check_date': response.get('check_date'),
                'authorization_level': response.get('authorization_level')
            }
            
        except Exception as e:
            logger.error(f"Error checking criminal record: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'has_criminal_record': False,
                'record_summary': {}
            }
    
    def get_tax_clearance(self, tax_id: str, entity_type: str = 'individual') -> Dict[str, Any]:
        """
        Get tax clearance certificate
        """
        try:
            api_config = self.system.api_configs.get(name='tax_clearance')
            
            request_data = {
                'tax_id': tax_id,
                'entity_type': entity_type
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'tax_clearance_status': response.get('tax_clearance_status'),
                'clearance_date': response.get('clearance_date'),
                'expiry_date': response.get('expiry_date'),
                'outstanding_obligations': response.get('outstanding_obligations', []),
                'certificate_url': response.get('certificate_url')
            }
            
        except Exception as e:
            logger.error(f"Error getting tax clearance: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'tax_clearance_status': 'unknown'
            }
    
    def verify_legal_practitioner(self, bar_number: str, 
                                 practitioner_name: str = None) -> Dict[str, Any]:
        """
        Verify legal practitioner credentials
        """
        try:
            api_config = self.system.api_configs.get(name='legal_practitioner_verification')
            
            request_data = {
                'bar_number': bar_number,
                'practitioner_name': practitioner_name
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'verified': response.get('verified', False),
                'practitioner_info': response.get('practitioner_info', {}),
                'license_status': response.get('license_status'),
                'specializations': response.get('specializations', []),
                'disciplinary_history': response.get('disciplinary_history', [])
            }
            
        except Exception as e:
            logger.error(f"Error verifying legal practitioner: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'verified': False,
                'practitioner_info': {}
            }
    
    def _make_request(self, api_config: APIConfiguration, 
                     data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Make HTTP request to government API
        """
        url = f"{self.base_url}{api_config.endpoint}"
        headers = self._get_headers(api_config)
        
        # Check cache first
        if api_config.cache_enabled:
            cache_key = self._generate_cache_key(api_config.name, data)
            cached_response = cache.get(cache_key)
            if cached_response:
                return cached_response
        
        # Make request
        start_time = time.time()
        try:
            if api_config.method == 'GET':
                response = requests.get(
                    url, 
                    headers=headers, 
                    params=data,
                    timeout=api_config.timeout_seconds
                )
            else:
                response = requests.post(
                    url, 
                    headers=headers, 
                    json=data,
                    timeout=api_config.timeout_seconds
                )
            
            duration_ms = int((time.time() - start_time) * 1000)
            
            # Log the request
            self._log_request(api_config, url, data, response, duration_ms)
            
            # Handle response
            if response.status_code in api_config.expected_status_codes:
                response_data = response.json()
                
                # Cache response if enabled
                if api_config.cache_enabled:
                    cache_key = self._generate_cache_key(api_config.name, data)
                    cache.set(cache_key, response_data, api_config.cache_ttl_seconds)
                
                return response_data
            else:
                raise Exception(f"Government API request failed with status {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            duration_ms = int((time.time() - start_time) * 1000)
            self._log_request(api_config, url, data, None, duration_ms, error=str(e))
            raise
    
    def _get_headers(self, api_config: APIConfiguration) -> Dict[str, str]:
        """Get headers for government API request"""
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'JMS-Government-Services/1.0',
            'X-Request-ID': self._generate_request_id()
        }
        
        # Add authentication headers
        if self.system.authentication_type == 'api_key':
            headers['Authorization'] = f"Bearer {self.config.get('api_key')}"
        elif self.system.authentication_type == 'certificate':
            # Certificate-based authentication
            headers['X-Certificate'] = self.config.get('certificate_id')
        
        # Add custom headers from configuration
        headers.update(api_config.headers)
        
        return headers
    
    def _generate_request_id(self) -> str:
        """Generate unique request ID for tracking"""
        import uuid
        return str(uuid.uuid4())
    
    def _generate_cache_key(self, api_name: str, data: Dict[str, Any]) -> str:
        """Generate cache key for API response"""
        import hashlib
        data_str = json.dumps(data, sort_keys=True)
        return f"gov_services:{api_name}:{hashlib.md5(data_str.encode()).hexdigest()}"
    
    def _log_request(self, api_config: APIConfiguration, url: str, 
                    request_data: Dict[str, Any], response: requests.Response,
                    duration_ms: int, error: str = None):
        """Log government API request and response"""
        try:
            log_data = {
                'external_system': self.system,
                'api_config': api_config,
                'request_method': api_config.method,
                'request_url': url,
                'request_headers': self._get_headers(api_config),
                'request_body': json.dumps(request_data) if request_data else '',
                'response_status_code': response.status_code if response else None,
                'response_headers': dict(response.headers) if response else {},
                'response_body': response.text if response else '',
                'duration_ms': duration_ms,
                'success': response is not None and response.status_code < 400,
                'error_message': error or '',
                'log_level': 'error' if error else 'info'
            }
            
            IntegrationLog.objects.create(**log_data)
            
        except Exception as e:
            logger.error(f"Error logging government API request: {str(e)}")

# Convenience functions for common operations
def verify_party_identity(case_id: int, party_type: str = 'plaintiff') -> Dict[str, Any]:
    """Verify identity for a case party"""
    from cases.models import Case
    
    try:
        case = Case.objects.get(id=case_id)
        service = GovernmentServicesService()
        
        # Get party information based on type
        if party_type == 'plaintiff':
            party_name = case.plaintiff
        elif party_type == 'defendant':
            party_name = case.defendant
        else:
            return {'success': False, 'error': 'Invalid party type'}
        
        # Extract national ID from party name (simplified)
        # In real implementation, this would come from party details
        national_id = party_name.split()[0] if party_name else ''
        
        return service.verify_identity(
            national_id=national_id,
            full_name=party_name
        )
        
    except Case.DoesNotExist:
        return {'success': False, 'error': 'Case not found'}

def verify_lawyer_credentials(lawyer_id: int) -> Dict[str, Any]:
    """Verify lawyer credentials"""
    from accounts.models import User
    
    try:
        lawyer = User.objects.get(id=lawyer_id, user_type='lawyer')
        service = GovernmentServicesService()
        
        return service.verify_legal_practitioner(
            bar_number=lawyer.bar_number,
            practitioner_name=lawyer.get_full_name()
        )
        
    except User.DoesNotExist:
        return {'success': False, 'error': 'Lawyer not found'}
