from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'templates', views.NotificationTemplateViewSet)
router.register(r'notifications', views.NotificationViewSet, basename='notification')
router.register(r'preferences', views.NotificationPreferenceViewSet, basename='preference')
router.register(r'batches', views.NotificationBatchViewSet)
router.register(r'channels', views.NotificationChannelViewSet)
router.register(r'bulk', views.BulkNotificationViewSet, basename='bulk-notification')

urlpatterns = [
    path('api/notifications/', include(router.urls)),
]
