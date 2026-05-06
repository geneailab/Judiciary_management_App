from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'templates', views.ReportTemplateViewSet)
router.register(r'instances', views.ReportInstanceViewSet)
router.register(r'dashboard', views.DashboardViewSet)
router.register(r'analytics', views.AnalyticsViewSet)

urlpatterns = [
    path('api/reporting/', include(router.urls)),
]
