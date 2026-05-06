from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'audit-logs', views.SecurityAuditLogViewSet, basename='security-audit-log')
router.register(r'alerts', views.SecurityAlertViewSet, basename='security-alert')
router.register(r'compliance-reports', views.ComplianceReportViewSet, basename='compliance-report')

urlpatterns = [
    # Router URLs
    path('api/security/', include(router.urls)),
    
    # Additional security endpoints
    path('api/security/status/', views.SecurityStatusView.as_view(), name='security-status'),
    path('api/security/threat-analysis/', views.ThreatAnalysisView.as_view(), name='threat-analysis'),
    path('api/security/encryption/', views.EncryptionStatusView.as_view(), name='encryption-status'),
    path('api/security/dashboard/', views.SecurityDashboardView.as_view(), name='security-dashboard'),
]

