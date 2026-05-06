"""
Legal Research AI Integration Service
Integrates with external legal research AI tools for case law analysis and legal insights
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

class LegalResearchService:
    """
    Service for integrating with legal research AI tools
    """
    
    def __init__(self, system_name: str = 'legal_research_ai'):
        self.system = ExternalSystem.objects.get(name=system_name)
        self.base_url = self.system.base_url
        self.config = self.system.config
        
    def search_case_law(self, query: str, jurisdiction: str = None, 
                       date_from: str = None, date_to: str = None,
                       limit: int = 20) -> Dict[str, Any]:
        """
        Search for relevant case law based on query
        """
        try:
            api_config = self.system.api_configs.get(name='search_case_law')
            
            # Prepare request data
            request_data = {
                'query': query,
                'jurisdiction': jurisdiction,
                'date_from': date_from,
                'date_to': date_to,
                'limit': limit
            }
            
            # Make API request
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'results': response.get('results', []),
                'total_count': response.get('total_count', 0),
                'query': query
            }
            
        except Exception as e:
            logger.error(f"Error searching case law: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'results': [],
                'total_count': 0
            }
    
    def analyze_case_similarity(self, case_text: str, 
                               reference_cases: List[str] = None) -> Dict[str, Any]:
        """
        Analyze similarity between current case and reference cases
        """
        try:
            api_config = self.system.api_configs.get(name='analyze_similarity')
            
            request_data = {
                'case_text': case_text,
                'reference_cases': reference_cases or []
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'similarity_scores': response.get('similarity_scores', {}),
                'recommendations': response.get('recommendations', []),
                'confidence_score': response.get('confidence_score', 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing case similarity: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'similarity_scores': {},
                'recommendations': []
            }
    
    def get_legal_precedents(self, case_type: str, legal_issue: str,
                           jurisdiction: str = None) -> Dict[str, Any]:
        """
        Get relevant legal precedents for a specific case type and legal issue
        """
        try:
            api_config = self.system.api_configs.get(name='get_precedents')
            
            request_data = {
                'case_type': case_type,
                'legal_issue': legal_issue,
                'jurisdiction': jurisdiction
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'precedents': response.get('precedents', []),
                'summary': response.get('summary', ''),
                'key_points': response.get('key_points', [])
            }
            
        except Exception as e:
            logger.error(f"Error getting legal precedents: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'precedents': [],
                'summary': '',
                'key_points': []
            }
    
    def generate_legal_summary(self, case_documents: List[str],
                             case_type: str = None) -> Dict[str, Any]:
        """
        Generate legal summary from case documents using AI
        """
        try:
            api_config = self.system.api_configs.get(name='generate_summary')
            
            request_data = {
                'case_documents': case_documents,
                'case_type': case_type
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'summary': response.get('summary', ''),
                'key_findings': response.get('key_findings', []),
                'legal_issues': response.get('legal_issues', []),
                'recommendations': response.get('recommendations', [])
            }
            
        except Exception as e:
            logger.error(f"Error generating legal summary: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'summary': '',
                'key_findings': [],
                'legal_issues': [],
                'recommendations': []
            }
    
    def predict_case_outcome(self, case_data: Dict[str, Any],
                           historical_data: List[Dict] = None) -> Dict[str, Any]:
        """
        Predict case outcome based on case data and historical patterns
        """
        try:
            api_config = self.system.api_configs.get(name='predict_outcome')
            
            request_data = {
                'case_data': case_data,
                'historical_data': historical_data or []
            }
            
            response = self._make_request(
                api_config=api_config,
                data=request_data
            )
            
            return {
                'success': True,
                'predicted_outcome': response.get('predicted_outcome', ''),
                'confidence_score': response.get('confidence_score', 0.0),
                'factors': response.get('factors', []),
                'similar_cases': response.get('similar_cases', [])
            }
            
        except Exception as e:
            logger.error(f"Error predicting case outcome: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'predicted_outcome': '',
                'confidence_score': 0.0,
                'factors': [],
                'similar_cases': []
            }
    
    def _make_request(self, api_config: APIConfiguration, 
                     data: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Make HTTP request to external API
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
                raise Exception(f"API request failed with status {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            duration_ms = int((time.time() - start_time) * 1000)
            self._log_request(api_config, url, data, None, duration_ms, error=str(e))
            raise
    
    def _get_headers(self, api_config: APIConfiguration) -> Dict[str, str]:
        """Get headers for API request"""
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'JMS-Legal-Research/1.0'
        }
        
        # Add authentication headers
        if self.system.authentication_type == 'api_key':
            headers['Authorization'] = f"Bearer {self.config.get('api_key')}"
        elif self.system.authentication_type == 'basic_auth':
            import base64
            credentials = f"{self.config.get('username')}:{self.config.get('password')}"
            encoded_credentials = base64.b64encode(credentials.encode()).decode()
            headers['Authorization'] = f"Basic {encoded_credentials}"
        
        # Add custom headers from configuration
        headers.update(api_config.headers)
        
        return headers
    
    def _generate_cache_key(self, api_name: str, data: Dict[str, Any]) -> str:
        """Generate cache key for API response"""
        import hashlib
        data_str = json.dumps(data, sort_keys=True)
        return f"legal_research:{api_name}:{hashlib.md5(data_str.encode()).hexdigest()}"
    
    def _log_request(self, api_config: APIConfiguration, url: str, 
                    request_data: Dict[str, Any], response: requests.Response,
                    duration_ms: int, error: str = None):
        """Log API request and response"""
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
            logger.error(f"Error logging integration request: {str(e)}")

# Convenience functions for common operations
def search_case_law_for_case(case_id: int, query: str = None) -> Dict[str, Any]:
    """Search case law relevant to a specific case"""
    from cases.models import Case
    
    try:
        case = Case.objects.get(id=case_id)
        service = LegalResearchService()
        
        # Generate query if not provided
        if not query:
            query = f"{case.case_type.name} {case.title}"
        
        return service.search_case_law(
            query=query,
            jurisdiction=case.court.location if case.court else None
        )
        
    except Case.DoesNotExist:
        return {'success': False, 'error': 'Case not found'}

def analyze_case_similarity_for_case(case_id: int) -> Dict[str, Any]:
    """Analyze similarity for a specific case"""
    from cases.models import Case
    
    try:
        case = Case.objects.get(id=case_id)
        service = LegalResearchService()
        
        # Get case text from documents
        case_documents = []
        for doc in case.documents.filter(status='approved'):
            # Extract text from document (simplified)
            case_documents.append(f"Document: {doc.title}")
        
        return service.analyze_case_similarity(
            case_text=f"{case.title} {case.description}",
            reference_cases=case_documents
        )
        
    except Case.DoesNotExist:
        return {'success': False, 'error': 'Case not found'}
