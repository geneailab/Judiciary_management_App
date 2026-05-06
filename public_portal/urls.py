from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'cases', views.PublicCaseViewSet, basename='public-case')
router.register(r'hearings', views.PublicHearingViewSet, basename='public-hearing')
# router.register(r'documents', views.PublicDocumentViewSet, basename='public-document')  # ViewSet commented out
router.register(r'notices', views.PublicNoticeViewSet, basename='public-notice')
# router.register(r'faqs', views.PublicFAQViewSet, basename='public-faq')  # ViewSet commented out
# router.register(r'forms', views.PublicFormViewSet, basename='public-form')  # ViewSet commented out
# router.register(r'statistics', views.PublicStatisticsViewSet, basename='public-statistics')  # ViewSet commented out
# router.register(r'feedback', views.PublicFeedbackViewSet, basename='public-feedback')  # ViewSet commented out

urlpatterns = [
    path('api/public/', include(router.urls)),
]





