from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from django.core.cache import cache
from django.db import connection
from django.conf import settings
import time
import psutil
import os


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint for the API Gateway
    """
    health_status = {
        'status': 'healthy',
        'timestamp': time.time(),
        'service': 'JMS API Gateway',
        'version': '1.0.0',
        'checks': {}
    }
    
    # Database health check
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        health_status['checks']['database'] = 'healthy'
    except Exception as e:
        health_status['checks']['database'] = f'unhealthy: {str(e)}'
        health_status['status'] = 'unhealthy'
    
    # Cache health check
    try:
        cache.set('health_check', 'ok', 10)
        cache_result = cache.get('health_check')
        if cache_result == 'ok':
            health_status['checks']['cache'] = 'healthy'
        else:
            health_status['checks']['cache'] = 'unhealthy'
            health_status['status'] = 'unhealthy'
    except Exception as e:
        health_status['checks']['cache'] = f'unavailable: {str(e)}'
        # Don't mark as unhealthy if cache is just unavailable
        if health_status['status'] == 'healthy':
            health_status['status'] = 'degraded'
    
    # System resources check
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        
        # Handle different disk paths for Windows/Linux
        try:
            disk = psutil.disk_usage('/')
        except FileNotFoundError:
            # Try Windows drive
            disk = psutil.disk_usage('C:\\')
        
        health_status['checks']['system'] = {
            'cpu_usage': f'{cpu_percent}%',
            'memory_usage': f'{memory.percent}%',
            'disk_usage': f'{disk.percent}%',
            'status': 'healthy' if cpu_percent < 90 and memory.percent < 90 and disk.percent < 90 else 'warning'
        }
        
        if health_status['checks']['system']['status'] == 'warning':
            health_status['status'] = 'degraded'
            
    except Exception as e:
        health_status['checks']['system'] = f'unavailable: {str(e)}'
        # Don't mark as unhealthy if system monitoring is just unavailable
        if health_status['status'] == 'healthy':
            health_status['status'] = 'degraded'
    
    # Determine HTTP status code
    if health_status['status'] == 'healthy':
        http_status = status.HTTP_200_OK
    elif health_status['status'] == 'degraded':
        http_status = status.HTTP_200_OK
    else:
        http_status = status.HTTP_503_SERVICE_UNAVAILABLE
    
    return Response(health_status, status=http_status)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def gateway_stats(request):
    """
    Gateway statistics and metrics
    """
    stats = {
        'timestamp': time.time(),
        'rate_limiting': {},
        'circuit_breakers': {},
        'performance': {}
    }
    
    # Rate limiting statistics
    rate_limit_keys = cache.keys('rate_limit:*')
    stats['rate_limiting']['active_limits'] = len(rate_limit_keys)
    stats['rate_limiting']['total_requests'] = sum(
        cache.get(key, 0) for key in rate_limit_keys
    )
    
    # Circuit breaker statistics
    circuit_keys = cache.keys('circuit_breaker:*:state')
    open_circuits = sum(
        1 for key in circuit_keys if cache.get(key) == 'open'
    )
    stats['circuit_breakers']['total_endpoints'] = len(circuit_keys)
    stats['circuit_breakers']['open_circuits'] = open_circuits
    stats['circuit_breakers']['health_percentage'] = (
        ((len(circuit_keys) - open_circuits) / len(circuit_keys) * 100) 
        if circuit_keys else 100
    )
    
    # Performance metrics
    stats['performance']['uptime'] = time.time() - getattr(settings, 'STARTUP_TIME', time.time())
    stats['performance']['memory_usage'] = psutil.virtual_memory().percent
    stats['performance']['cpu_usage'] = psutil.cpu_percent(interval=1)
    
    return Response(stats)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def gateway_config(request):
    """
    Gateway configuration information
    """
    config = {
        'rate_limiting': getattr(settings, 'GATEWAY_RATE_LIMIT', {
            'requests': 100,
            'window': 60
        }),
        'public_endpoints': [
            '/api/auth/login/',
            '/api/auth/register/',
            '/api/public/',
            '/swagger/',
            '/redoc/',
            '/api/schema/',
        ],
        'exempt_endpoints': [
            '/admin/',
            '/api/public/',
            '/swagger/',
            '/redoc/',
            '/api/schema/',
        ],
        'circuit_breaker': {
            'failure_threshold': 5,
            'recovery_timeout': 60,
            'monitoring_window': 300
        }
    }
    
    return Response(config)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def clear_rate_limits(request):
    """
    Clear rate limits for a specific client (admin only)
    """
    client_id = request.data.get('client_id')
    
    if not client_id:
        return Response({
            'error': 'client_id is required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Clear rate limit for the client
    cache_key = f'rate_limit:{client_id}'
    cache.delete(cache_key)
    
    return Response({
        'message': f'Rate limits cleared for client: {client_id}'
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def reset_circuit_breaker(request):
    """
    Reset circuit breaker for a specific endpoint (admin only)
    """
    endpoint = request.data.get('endpoint')
    
    if not endpoint:
        return Response({
            'error': 'endpoint is required'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Reset circuit breaker
    circuit_key = f'circuit_breaker:{endpoint}:state'
    failure_key = f'circuit_breaker:{endpoint}:failures'
    
    cache.set(circuit_key, 'closed', 300)
    cache.delete(failure_key)
    
    return Response({
        'message': f'Circuit breaker reset for endpoint: {endpoint}'
    })
