from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .api_views import (
    IntegrationProviderViewSet, PaymentTransactionViewSet, IntegrationRequestViewSet,
    PaymentCallbackView, IntegrationHealthCheckView, DocumentUploadView,
    CommunicationView, GovernmentAPIView
)

# Create router for ViewSets
router = DefaultRouter()
router.register(r'providers', IntegrationProviderViewSet)
router.register(r'payments', PaymentTransactionViewSet)
router.register(r'requests', IntegrationRequestViewSet)

# API URL patterns
api_patterns = [
    # Router URLs
    path('', include(router.urls)),
    
    # Health check
    path('health/', IntegrationHealthCheckView.as_view(), name='integration-health-check'),
    
    # Payment callbacks
    path('payment/callback/<str:provider_name>/', PaymentCallbackView.as_view(), name='payment-callback'),
    
    # Document upload
    path('documents/upload/', DocumentUploadView.as_view(), name='document-upload'),
    
    # Communication
    path('communication/', CommunicationView.as_view(), name='communication'),
    
    # Government API
    path('government/', GovernmentAPIView.as_view(), name='government-api'),
]

# Main URL patterns
urlpatterns = [
    path('api/integrations/', include(api_patterns)),
]
