from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'filing-types', views.FilingTypeViewSet, basename='filing-type')
router.register(r'filings', views.EFilingViewSet, basename='efiling')
router.register(r'filing-documents', views.EFilingDocumentViewSet, basename='efiling-document')
router.register(r'filing-audits', views.EFilingAuditViewSet, basename='efiling-audit')

urlpatterns = [
    path('api/efiling/', include(router.urls)),
]
