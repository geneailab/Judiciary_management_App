from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
    openapi.Info(
        title="Judiciary Management System API",
        default_version='v1',
        description="API documentation for the Zambian Judiciary Management System",
        terms_of_service="https://www.google.com/policies/terms/",
        contact=openapi.Contact(email="admin@jms.gov.zm"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # API Gateway
    path('api/gateway/', include('gateway.urls')),
    
    # Security Module
    path('', include('security_module.urls')),
    
    # Authentication and user management
    path('', include('accounts.urls')),
    
    # Core modules
    path('', include('cases.urls')),
    path('', include('courts.urls')),
    
    # Document and filing systems
    path('', include('documents.urls')),
    path('', include('efiling.urls')),
    
    # Scheduling and workflow
    path('', include('scheduling.urls')),
    path('', include('workflows.urls')),
    
    # Reporting and notifications
    path('', include('reporting.urls')),
    path('', include('notifications.urls')),
    
    # Public portal
    path('', include('public_portal.urls')),
    
    # Integrations
    path('', include('integrations.urls')),
    
    # API Documentation
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path('api/schema/', schema_view.without_ui(cache_timeout=0), name='schema-json'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
