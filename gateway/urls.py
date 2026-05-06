from django.urls import path
from . import views

urlpatterns = [
    # Health check endpoint
    path('health/', views.health_check, name='gateway_health'),
    
    # Gateway monitoring and statistics
    path('stats/', views.gateway_stats, name='gateway_stats'),
    path('config/', views.gateway_config, name='gateway_config'),
    
    # Admin operations
    path('clear-rate-limits/', views.clear_rate_limits, name='clear_rate_limits'),
    path('reset-circuit-breaker/', views.reset_circuit_breaker, name='reset_circuit_breaker'),
]
