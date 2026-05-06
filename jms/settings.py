import os
import time
from pathlib import Path
from decouple import config

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY', default='django-insecure-change-me-in-production')

DEBUG = config('DEBUG', default=True, cast=bool)

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '0.0.0.0']

# Application definition
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'drf_yasg',
    'django_extensions',
    'django_celery_beat',
    'django_celery_results',
]

LOCAL_APPS = [
    'accounts',
    'cases',
    'courts',
    'documents',
    'efiling',
    'scheduling',
    'workflows',
    'reporting',
    'notifications',
    'public_portal',
    'gateway',
    'security_module',  # API Gateway
    
    # New modules for architecture enhancement
    'integrations',
    # 'security',
    # 'analytics',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    
    # API Gateway Middleware - Disabled in development for performance
    # 'gateway.middleware.RateLimitMiddleware',
    # 'gateway.middleware.GatewayAuthenticationMiddleware',
    # 'gateway.middleware.GatewayLoggingMiddleware',
    # 'gateway.middleware.CircuitBreakerMiddleware',
]

ROOT_URLCONF = 'jms.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'jms.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Production database configuration (PostgreSQL)
if not DEBUG:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME'),
            'USER': config('DB_USER'),
            'PASSWORD': config('DB_PASSWORD'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Lusaka'
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# REST Framework configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ],
}

# JWT Configuration
from datetime import timedelta

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=1),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
}

# CORS settings
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

CORS_ALLOW_CREDENTIALS = True

CELERY_BROKER_URL = config('REDIS_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = config('REDIS_URL', default='redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# API Gateway Configuration
GATEWAY_RATE_LIMIT = {
    'requests': 100,
    'window': 60  # seconds
}

# Gateway startup time for uptime calculation
STARTUP_TIME = time.time()

# Gateway monitoring configuration
GATEWAY_MONITORING = {
    'enable_health_checks': False,  # Disabled in development
    'enable_circuit_breaker': False,  # Disabled in development
    'enable_rate_limiting': False,  # Disabled in development
    'enable_logging': False,  # Disabled in development
    'log_level': 'ERROR',
}

GATEWAY_RATE_LIMIT_EXEMPT = [
    '/admin/',
    '/health/',
    '/metrics/',
    '/api/public/',
]

GATEWAY_PUBLIC_PATHS = [
    '/api/auth/login/',
    '/api/auth/register/',
    '/api/public/',
    '/swagger/',
    '/redoc/',
    '/admin/',
]

GATEWAY_SERVICE_ROUTES = {
    'cases': {
        'prefix': '/api/cases/',
        'service': 'case_management',
        'version': 'v1'
    },
    'documents': {
        'prefix': '/api/documents/',
        'service': 'document_management',
        'version': 'v1'
    },
    'efiling': {
        'prefix': '/api/efiling/',
        'service': 'efiling_service',
        'version': 'v1'
    },
    'scheduling': {
        'prefix': '/api/scheduling/',
        'service': 'scheduling_service',
        'version': 'v1'
    },
    'workflows': {
        'prefix': '/api/workflows/',
        'service': 'workflow_service',
        'version': 'v1'
    },
    'reporting': {
        'prefix': '/api/reporting/',
        'service': 'reporting_service',
        'version': 'v1'
    },
    'notifications': {
        'prefix': '/api/notifications/',
        'service': 'notification_service',
        'version': 'v1'
    },
    'public': {
        'prefix': '/api/public/',
        'service': 'public_portal',
        'version': 'v1'
    }
}

# Encryption Configuration
ENCRYPTION_KEYS = {
    'default': config('ENCRYPTION_KEY', default='your-default-encryption-key-here'),
    'sensitive': config('SENSITIVE_ENCRYPTION_KEY', default='your-sensitive-encryption-key-here'),
    'audit': config('AUDIT_ENCRYPTION_KEY', default='your-audit-encryption-key-here'),
}

# External System Integration Configuration
EXTERNAL_SYSTEMS = {
    'legal_research_ai': {
        'base_url': config('LEGAL_RESEARCH_API_URL', default='https://api.legal-research.ai'),
        'api_key': config('LEGAL_RESEARCH_API_KEY', default=''),
        'timeout': 30,
    },
    'government_services': {
        'base_url': config('GOVERNMENT_API_URL', default='https://api.gov.zm'),
        'api_key': config('GOVERNMENT_API_KEY', default=''),
        'certificate_id': config('GOVERNMENT_CERTIFICATE_ID', default=''),
        'timeout': 60,
    },
    'payment_gateway': {
        'base_url': config('PAYMENT_API_URL', default='https://api.payments.zm'),
        'api_key': config('PAYMENT_API_KEY', default=''),
        'timeout': 30,
    }
}

# Analytics Configuration
ANALYTICS_CONFIG = {
    'real_time_enabled': True,
    'prediction_model_path': BASE_DIR / 'analytics' / 'models',
    'cache_metrics_seconds': 300,
    'update_interval_seconds': 60,
}

# Security Configuration
SECURITY_CONFIG = {
    'field_encryption_enabled': True,
    'audit_logging_enabled': True,
    'api_rate_limiting_enabled': True,
    'session_timeout_minutes': 60,
    'password_policy': {
        'min_length': 8,
        'require_uppercase': True,
        'require_lowercase': True,
        'require_numbers': True,
        'require_special_chars': True,
    }
}

# Custom user model
AUTH_USER_MODEL = 'accounts.User'

# Database routers for domain separation (commented out for now)
# DATABASE_ROUTERS = [
#     'jms.database_routers.CaseManagementRouter',
#     'jms.database_routers.DocumentManagementRouter',
#     'jms.database_routers.EFilingRouter',
#     'jms.database_routers.SchedulingRouter',
#     'jms.database_routers.WorkflowRouter',
#     'jms.database_routers.AnalyticsRouter',
#     'jms.database_routers.AuditRouter',
# ]

# Simple database configuration for now
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Production database configuration (PostgreSQL)
if not DEBUG:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME'),
            'USER': config('DB_USER'),
            'PASSWORD': config('DB_PASSWORD'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
        }
    }

# Optimized cache configuration with fallback
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'unique-snowflake',
        'TIMEOUT': 300,
        'OPTIONS': {
            'MAX_ENTRIES': 1000,
        }
    }
}

# Use Redis only if available and configured
if config('USE_REDIS', default=False, cast=bool):
    CACHES = {
        'default': {
            'BACKEND': 'django_redis.cache.RedisCache',
            'LOCATION': config('REDIS_URL', default='redis://localhost:6379/1'),
            'OPTIONS': {
                'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                'CONNECTION_POOL_KWARGS': {
                    'max_connections': 50,
                    'retry_on_timeout': True,
                },
                'SOCKET_CONNECT_TIMEOUT': 5,
                'SOCKET_TIMEOUT': 5,
            }
        }
    }

EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='localhost')
EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='noreply@jms.gov.zm')

FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB
FILE_UPLOAD_PERMISSIONS = 0o644

if not DEBUG:
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_REDIRECT_EXEMPT = []
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = 'DENY'

# Optimized logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
        'minimal': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'WARNING',  # Reduced from INFO
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'jms.log',
            'formatter': 'verbose',
        },
        'console': {
            'level': 'WARNING',  # Reduced from DEBUG
            'class': 'logging.StreamHandler',
            'formatter': 'minimal',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'WARNING',  # Reduced from INFO
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'WARNING',  # Reduced from INFO
            'propagate': False,
        },
        'jms': {
            'handlers': ['console', 'file'],
            'level': 'WARNING',  # Reduced from DEBUG
            'propagate': False,
        },
        'gateway': {
            'handlers': ['file'],
            'level': 'ERROR',  # Only log errors from gateway
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['file'],
            'level': 'WARNING',  # Reduce SQL logging
            'propagate': False,
        },
    },
}

# Create required directories
os.makedirs(BASE_DIR / 'logs', exist_ok=True)
os.makedirs(BASE_DIR / 'media', exist_ok=True)
os.makedirs(BASE_DIR / 'staticfiles', exist_ok=True)

JMS_SETTINGS = {
    'CASE_NUMBER_PREFIX': 'JMS',
    'CASE_NUMBER_YEAR_FORMAT': '%Y',
    'DEFAULT_HEARING_DURATION': 60,  # minutes
    'MAX_FILE_SIZE': 50 * 1024 * 1024,  # 50MB
    'ALLOWED_FILE_TYPES': [
        'pdf', 'doc', 'docx', 'txt', 'jpg', 'jpeg', 'png', 'gif'
    ],
    'NOTIFICATION_BATCH_SIZE': 100,
    'REPORT_CACHE_TIMEOUT': 3600,  # 1 hour
}
