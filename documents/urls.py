from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'types', views.DocumentTypeViewSet)
router.register(r'documents', views.DocumentViewSet, basename='document')
router.register(r'access-logs', views.DocumentAccessViewSet, basename='documentaccess')
router.register(r'shares', views.DocumentShareViewSet, basename='documentshare')

urlpatterns = [
    path('api/documents/', include(router.urls)),
]
