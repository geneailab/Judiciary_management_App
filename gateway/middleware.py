import time
import json
import logging
from django.core.cache import cache
from django.http import JsonResponse
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin
from rest_framework import status
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

logger = logging.getLogger(__name__)

# Performance optimization: Check if features are enabled
GATEWAY_CONFIG = getattr(settings, 'GATEWAY_MONITORING', {})
ENABLE_RATE_LIMITING = GATEWAY_CONFIG.get('enable_rate_limiting', False)
ENABLE_LOGGING = GATEWAY_CONFIG.get('enable_logging', False)
ENABLE_CIRCUIT_BREAKER = GATEWAY_CONFIG.get('enable_circuit_breaker', False)

# Cache connection status to avoid repeated connection attempts
_cache_available = None
_cache_check_time = 0

def is_cache_available():
    """Check if cache is available with timeout"""
    global _cache_available, _cache_check_time
    current_time = time.time()
    
    # Check cache status every 30 seconds
    if _cache_available is None or (current_time - _cache_check_time) > 30:
        try:
            cache.set('health_check', 'ok', 1)
            _cache_available = True
        except Exception:
            _cache_available = False
        _cache_check_time = current_time
    
    return _cache_available


class RateLimitMiddleware(MiddlewareMixin):
    """
    Optimized rate limiting middleware for API Gateway
    """
    
    def process_request(self, request):
        # Skip if rate limiting is disabled
        if not ENABLE_RATE_LIMITING:
            return None
            
        # Skip rate limiting for admin and public endpoints
        if self._should_skip_rate_limit(request):
            return None
        
        # Skip if cache is not available
        if not is_cache_available():
            return None
        
        # Get client identifier
        client_id = self._get_client_id(request)
        
        # Check rate limit
        if not self._check_rate_limit(client_id, request):
            return JsonResponse({
                'error': 'Rate limit exceeded',
                'message': 'Too many requests. Please try again later.',
                'retry_after': self._get_retry_after(client_id)
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)
        
        return None
    
    def _should_skip_rate_limit(self, request):
        """Check if rate limiting should be skipped for this request"""
        skip_paths = [
            '/admin/',
            '/api/public/',
            '/swagger/',
            '/redoc/',
            '/api/schema/',
        ]
        
        return any(request.path.startswith(path) for path in skip_paths)
    
    def _get_client_id(self, request):
        """Get unique client identifier for rate limiting"""
        # Use IP address as primary identifier
        client_id = self._get_client_ip(request)
        
        # If authenticated, include user ID for more granular control
        if hasattr(request, 'user') and request.user.is_authenticated:
            client_id = f"{client_id}:{request.user.id}"
        
        return client_id
    
    def _get_client_ip(self, request):
        """Extract client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def _check_rate_limit(self, client_id, request):
        """Check if request is within rate limits"""
        try:
            # Get rate limit configuration
            rate_limit = getattr(settings, 'GATEWAY_RATE_LIMIT', {
                'requests': 100,
                'window': 60  # seconds
            })
            
            max_requests = rate_limit['requests']
            window = rate_limit['window']
            
            # Create cache key
            cache_key = f"rate_limit:{client_id}"
            
            # Get current request count
            current_count = cache.get(cache_key, 0)
            
            if current_count >= max_requests:
                return False
            
            # Increment counter
            cache.set(cache_key, current_count + 1, window)
            
            return True
        except Exception as e:
            # If cache is not available, allow the request
            if ENABLE_LOGGING:
                logger.warning(f"Rate limiting disabled due to cache error: {str(e)}")
            return True
    
    def _get_retry_after(self, client_id):
        """Get retry after time in seconds"""
        try:
            cache_key = f"rate_limit:{client_id}"
            ttl = cache.ttl(cache_key)
            return max(ttl, 60)  # Minimum 60 seconds
        except Exception:
            return 60  # Default 60 seconds if cache is unavailable


class GatewayAuthenticationMiddleware(MiddlewareMixin):
    """
    Enhanced authentication middleware for API Gateway
    """
    
    def process_request(self, request):
        # Skip authentication for public endpoints
        if self._is_public_endpoint(request):
            return None
        
        # Extract and validate JWT token
        token = self._extract_token(request)
        
        if not token:
            return JsonResponse({
                'error': 'Authentication required',
                'message': 'Valid JWT token is required for this endpoint'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        # Validate token
        try:
            validated_token = AccessToken(token)
            request.user_id = validated_token['user_id']
            request.token = validated_token
        except (InvalidToken, TokenError) as e:
            return JsonResponse({
                'error': 'Invalid token',
                'message': 'The provided JWT token is invalid or expired'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        return None
    
    def _is_public_endpoint(self, request):
        """Check if endpoint is public (no authentication required)"""
        public_paths = [
            '/api/auth/login/',
            '/api/auth/register/',
            '/api/public/',
            '/api/gateway/health/',  # Health check should be public
            '/swagger/',
            '/redoc/',
            '/api/schema/',
        ]
        
        return any(request.path.startswith(path) for path in public_paths)
    
    def _extract_token(self, request):
        """Extract JWT token from request"""
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        
        if auth_header.startswith('Bearer '):
            return auth_header.split(' ')[1]
        
        return None


class GatewayLoggingMiddleware(MiddlewareMixin):
    """
    Optimized logging middleware for API Gateway
    """
    
    def process_request(self, request):
        # Skip if logging is disabled
        if not ENABLE_LOGGING:
            return None
            
        # Add request start time
        request.start_time = time.time()
        
        # Only log significant requests (not static files, admin assets, etc.)
        if self._should_log_request(request):
            self._log_request(request)
        
        return None
    
    def process_response(self, request, response):
        # Skip if logging is disabled
        if not ENABLE_LOGGING:
            return response
            
        # Calculate response time
        if hasattr(request, 'start_time'):
            response_time = time.time() - request.start_time
            response['X-Response-Time'] = f"{response_time:.3f}s"
        
        # Only log significant responses
        if self._should_log_request(request):
            self._log_response(request, response)
        
        return response
    
    def process_exception(self, request, exception):
        # Always log exceptions regardless of settings
        self._log_exception(request, exception)
        
        return None
    
    def _should_log_request(self, request):
        """Check if request should be logged"""
        # Skip logging for static files, admin assets, and health checks
        skip_paths = [
            '/static/',
            '/media/',
            '/admin/jsi18n/',
            '/admin/static/',
            '/favicon.ico',
            '/robots.txt',
        ]
        
        return not any(request.path.startswith(path) for path in skip_paths)
    
    def _log_request(self, request):
        """Log incoming request details - optimized version"""
        if not ENABLE_LOGGING:
            return
            
        log_data = {
            'method': request.method,
            'path': request.path,
            'client_ip': self._get_client_ip(request),
            'user_id': getattr(request, 'user_id', None),
        }
        
        logger.info(f"API Request: {request.method} {request.path}")
    
    def _log_response(self, request, response):
        """Log response details - optimized version"""
        if not ENABLE_LOGGING:
            return
            
        response_time = getattr(response, 'X-Response-Time', 'N/A')
        logger.info(f"API Response: {request.method} {request.path} - {response.status_code} ({response_time})")

    def _log_exception(self, request, exception):
        """Log exception details"""
        log_data = {
            'method': request.method,
            'path': request.path,
            'exception_type': type(exception).__name__,
            'exception_message': str(exception),
            'user_id': getattr(request, 'user_id', None),
        }
        
        logger.error(f"API Exception: {request.method} {request.path} - {type(exception).__name__}: {str(exception)}")
    
    def _get_client_ip(self, request):
        """Extract client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class CircuitBreakerMiddleware(MiddlewareMixin):
    """
    Optimized circuit breaker middleware for fault tolerance
    """
    
    def process_request(self, request):
        # Skip if circuit breaker is disabled
        if not ENABLE_CIRCUIT_BREAKER:
            return None
            
        # Skip if cache is not available
        if not is_cache_available():
            return None
            
        # Check if circuit breaker is open for this endpoint
        endpoint = self._get_endpoint_key(request)
        
        if self._is_circuit_open(endpoint):
            return JsonResponse({
                'error': 'Service temporarily unavailable',
                'message': 'The service is experiencing high load. Please try again later.'
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        
        return None
    
    def process_response(self, request, response):
        # Skip if circuit breaker is disabled
        if not ENABLE_CIRCUIT_BREAKER:
            return response
            
        # Skip if cache is not available
        if not is_cache_available():
            return response
            
        # Track response for circuit breaker
        endpoint = self._get_endpoint_key(request)
        self._record_response(endpoint, response.status_code < 500)
        
        return response
    
    def process_exception(self, request, exception):
        # Skip if circuit breaker is disabled
        if not ENABLE_CIRCUIT_BREAKER:
            return None
            
        # Skip if cache is not available
        if not is_cache_available():
            return None
            
        # Record exception for circuit breaker
        endpoint = self._get_endpoint_key(request)
        self._record_response(endpoint, False)
        
        return None
    
    def _get_endpoint_key(self, request):
        """Get endpoint key for circuit breaker"""
        return f"circuit_breaker:{request.method}:{request.path}"
    
    def _is_circuit_open(self, endpoint):
        """Check if circuit breaker is open"""
        try:
            circuit_state = cache.get(f"{endpoint}:state", "closed")
            return circuit_state == "open"
        except Exception:
            # If cache is unavailable, assume circuit is closed
            return False
    
    def _record_response(self, endpoint, success):
        """Record response for circuit breaker logic"""
        try:
            # Get current failure count
            failure_key = f"{endpoint}:failures"
            failure_count = cache.get(failure_key, 0)
            
            if not success:
                failure_count += 1
                cache.set(failure_key, failure_count, 300)  # 5 minutes window
                
                # Open circuit if too many failures
                if failure_count >= 5:  # Threshold
                    cache.set(f"{endpoint}:state", "open", 60)  # Open for 1 minute
            else:
                # Reset failure count on success
                cache.delete(failure_key)
                cache.set(f"{endpoint}:state", "closed", 300)
        except Exception as e:
            # If cache is unavailable, log but don't fail
            if ENABLE_LOGGING:
                logger.warning(f"Circuit breaker disabled due to cache error: {str(e)}")
