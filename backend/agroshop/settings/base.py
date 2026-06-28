"""
AGROSHOP MALI — Settings de base
Partagé par tous les environnements (dev, prod)
"""
import os
from pathlib import Path
from datetime import timedelta
import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env('SECRET_KEY')
DEBUG = env.bool('DEBUG', default=False)
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# =============================================
# APPLICATIONS
# =============================================
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

def _importable(module_name):
    try:
        __import__(module_name)
        return True
    except Exception:
        return False

# Liste souhaitée d'apps tierces. On les inclut uniquement si le package
# est importable — ceci permet d'exécuter les tests locaux sans installer
# toutes les dépendances optionnelles.
_REQUESTED_THIRD_PARTY = [
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'django_filters',
    'django_celery_beat',
    'django_celery_results',
    'storages',
]

THIRD_PARTY_APPS = [app for app in _REQUESTED_THIRD_PARTY if _importable(app)]

LOCAL_APPS = [
    'agroshop.apps.produits',
    'agroshop.apps.commandes',
    'agroshop.apps.clients',
    'agroshop.apps.paiements',
    'agroshop.apps.notifications',
    'agroshop.apps.rapports',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# =============================================
# MIDDLEWARE
# =============================================
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'agroshop.apps.api.metrics.RequestMetricsMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'agroshop.apps.api.middleware.VendorUserNormalizationMiddleware',
]

# Insérer le middleware CORS seulement si le package est installé
if _importable('corsheaders'):
    MIDDLEWARE.insert(2, 'corsheaders.middleware.CorsMiddleware')

ROOT_URLCONF = 'agroshop.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates', BASE_DIR.parent / 'frontend' / 'build'],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.debug',
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]

STATICFILES_DIRS = [BASE_DIR.parent / 'frontend' / 'build' / 'static']

WSGI_APPLICATION = 'agroshop.wsgi.application'

# =============================================
# BASE DE DONNÉES PostgreSQL ou SQLite (dev)
# =============================================
DATABASE_URL_VALUE = env('DATABASE_URL', default=None)

if DATABASE_URL_VALUE:
    DATABASES = {
        'default': env.db('DATABASE_URL', default='sqlite:///db.sqlite3')
    }
    if DATABASES['default']['ENGINE'].startswith('django.db.backends.postgresql'):
        DATABASES['default'].setdefault('OPTIONS', {})
        DATABASES['default']['OPTIONS'].update({
            'sslmode': env('DB_SSLMODE', default='require'),
            'connect_timeout': 10,
        })
        DATABASES['default']['CONN_MAX_AGE'] = 60
        DATABASES['default']['OPTIONS'].update({'sslrootcert': None})
else:
    if DEBUG:
        # Mode développement : SQLite (pas d'infrastructure requise)
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.sqlite3',
                'NAME': BASE_DIR / 'db.sqlite3',
            }
        }
    else:
        # Mode production : PostgreSQL
        DATABASES = {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': env('DB_NAME'),
                'USER': env('DB_USER'),
                'PASSWORD': env('DB_PASSWORD'),
                'HOST': env('DB_HOST', default='localhost'),
                'PORT': env('DB_PORT', default='5432'),
                'OPTIONS': {
                    'sslmode': env('DB_SSLMODE', default='require'),
                    'connect_timeout': 10,
                },
                'CONN_MAX_AGE': 60,  # Connexions persistantes (performance)
            }
        }

# =============================================
# CACHE — Redis en production, memoire locale en dev
# =============================================
if DEBUG:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-dev-cache',
            'TIMEOUT': 300,
        }
    }
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': env('REDIS_URL', default='redis://127.0.0.1:6379/1'),
            'TIMEOUT': 300,
        }
    }

# =============================================
# E-MAILS — backend par défaut et expéditeur
# =============================================
EMAIL_HOST = env('EMAIL_HOST', default='')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
EMAIL_USE_SSL = env.bool('EMAIL_USE_SSL', default=False)
EMAIL_TIMEOUT = env.int('EMAIL_TIMEOUT', default=20)

# If SMTP settings are present, prefer SMTP even in DEBUG mode.
DEFAULT_EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend' if EMAIL_HOST else ('django.core.mail.backends.console.EmailBackend' if DEBUG else 'django.core.mail.backends.smtp.EmailBackend')
EMAIL_BACKEND = env('EMAIL_BACKEND', default=None) or DEFAULT_EMAIL_BACKEND
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='it43694@gmail.com') or 'it43694@gmail.com'
SUPPORT_EMAIL = env('SUPPORT_EMAIL', default='it43694@gmail.com') or 'it43694@gmail.com'

# =============================================
# AUTHENTIFICATION JWT
# =============================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    # Charger django_filters si disponible, sinon utiliser filtres internes DRF
    'DEFAULT_FILTER_BACKENDS': (
        ('django_filters.rest_framework.DjangoFilterBackend',) if _importable('django_filters') else ()
        + ('rest_framework.filters.SearchFilter', 'rest_framework.filters.OrderingFilter')
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',
        'user': '1000/hour',
        'paiement': '10/minute',   # Limite stricte anti-fraude
        'login': '5/minute',
    },
    'EXCEPTION_HANDLER': 'agroshop.apps.api.exceptions.custom_exception_handler',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=2),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=30),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# =============================================
# CORS — Autorise le frontend React
# =============================================
CORS_ALLOWED_ORIGINS = [
    # Développement local
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    # Production Cloudflare Pages
    "https://sene-nogoya-conseil.pages.dev",
    "https://agroshop.ml",
    "https://www.agroshop.ml",
    # Production Render
    "https://agroshop-backend.onrender.com",
]
CORS_ALLOW_CREDENTIALS = True

# =============================================
# CELERY — Tâches asynchrones & planifiées
# =============================================
CELERY_BROKER_URL = env('REDIS_URL', default='redis://127.0.0.1:6379/0')
CELERY_RESULT_BACKEND = 'django-db'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_TIMEZONE = 'Africa/Bamako'
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# =============================================
# VARIABLES D'ENVIRONNEMENT MÉTIER ET PAIEMENT
# =============================================
ORANGE_CLIENT_ID = env('ORANGE_CLIENT_ID', default='')
ORANGE_CLIENT_SECRET = env('ORANGE_CLIENT_SECRET', default='')
ORANGE_MERCHANT_KEY = env('ORANGE_MERCHANT_KEY', default='')
ORANGE_SUBSCRIPTION_KEY = env('ORANGE_SUBSCRIPTION_KEY', default='')
ORANGE_BASE_URL = env('ORANGE_BASE_URL', default='https://api.orange.com/orange-money-webpay/ml/v1')

WAVE_API_KEY = env('WAVE_API_KEY', default='')
WAVE_SECRET_KEY = env('WAVE_SECRET_KEY', default='')
WAVE_BASE_URL = env('WAVE_BASE_URL', default='https://api.wave.com/v1')

MOOV_USERNAME = env('MOOV_USERNAME', default='')
MOOV_PASSWORD = env('MOOV_PASSWORD', default='')
MOOV_BASE_URL = env('MOOV_BASE_URL', default='https://api.moovmali.com/v1')

WEBHOOK_SECRET = env('WEBHOOK_SECRET', default='')

AT_USERNAME = env('AT_USERNAME', default='agroshop')
AT_API_KEY = env('AT_API_KEY', default='')
AT_SENDER_ID = env('AT_SENDER_ID', default='AgriShop')
AT_SANDBOX = env.bool('AT_SANDBOX', default=False)

SITE_URL = env('SITE_URL', default='https://agroshop.ml')
API_URL = env('API_URL', default='https://api.agroshop.ml')
TEL_VENDEUR = env('TEL_VENDEUR', default='+22370000000')

# =============================================
# STOCKAGE — AWS S3 pour les photos produits
# =============================================
DEFAULT_FILE_STORAGE = 'storages.backends.s3boto3.S3Boto3Storage'
AWS_ACCESS_KEY_ID = env('AWS_ACCESS_KEY_ID', default='')
AWS_SECRET_ACCESS_KEY = env('AWS_SECRET_ACCESS_KEY', default='')
AWS_STORAGE_BUCKET_NAME = env('AWS_STORAGE_BUCKET_NAME', default='agroshop-mali')
AWS_S3_REGION_NAME = env('AWS_S3_REGION_NAME', default='eu-west-1')

# =============================================
# LOGGING — structured JSON output for production observability
# =============================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {
            '()': 'agroshop.utils.json_logging.JSONFormatter'
        },
        'standard': {'format': '%(asctime)s %(levelname)s %(name)s: %(message)s'},
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'json',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}
AWS_S3_FILE_OVERWRITE = False
AWS_DEFAULT_ACL = 'public-read'
AWS_S3_CUSTOM_DOMAIN = f"{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com"
MEDIA_URL = f"https://{AWS_S3_CUSTOM_DOMAIN}/"

# =============================================
# FICHIERS STATIQUES
# =============================================
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# =============================================
# SÉCURITÉ ET LOGGING (en prod uniquement)
# =============================================
if not DEBUG:
    # Redirections et cookies sécurisés
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30  # 30 jours
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_BROWSER_XSS_FILTER = True
    X_FRAME_OPTIONS = 'DENY'

    # Logging minimal (peut être étendu vers Sentry / logstash)
    LOGGING = {
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'verbose': {'format': '[%(asctime)s] %(levelname)s %(name)s: %(message)s'},
        },
        'handlers': {
            'console': {'class': 'logging.StreamHandler', 'formatter': 'verbose'},
        },
        'root': {'handlers': ['console'], 'level': 'INFO'},
    }

    # Sentry (optionnel) — initialisation seulement si SENTRY_DSN est fourni
    SENTRY_DSN = env('SENTRY_DSN', default='')
    if SENTRY_DSN:
        try:
            import sentry_sdk
            from sentry_sdk.integrations.django import DjangoIntegration

            sentry_sdk.init(
                dsn=SENTRY_DSN,
                integrations=[DjangoIntegration()],
                traces_sample_rate=0.1,
                send_default_pii=False,
            )
        except Exception:
            # Ne pas planter l'application si sentry non disponible
            pass

# =============================================
# INTERNATIONALISATION
# =============================================
LANGUAGE_CODE = 'fr-ml'
TIME_ZONE = 'Africa/Bamako'
USE_I18N = True
USE_TZ = True

# =============================================
# PARAMÈTRES MÉTIER AGROSHOP
# =============================================
AGROSHOP = {
    'CURRENCY': 'XOF',
    'CURRENCY_SYMBOL': 'FCFA',
    'COUNTRY': 'ML',
    'PHONE_PREFIX': '+223',
    'LIVRAISON': {
        'BAMAKO_VILLE': 2000,
        'BAMAKO_PERIPH': 3000,
        'SIKASSO': 7000,
        'SEGOU': 7000,
        'MOPTI': 12000,
        'KAYES': 12000,
        'GAO': 18000,
        'TOMBOUCTOU': 20000,
        'KIDAL': 25000,
    },
    'FIDELITE': {
        'POINTS_PAR_1000': 1,        # 1 point par 1 000 FCFA dépensé
        'VALEUR_POINT': 5,           # 1 point = 5 FCFA de réduction
        'MIN_POINTS_UTILISE': 100,   # Minimum 100 points pour utiliser
        'BONUS_PARRAINAGE': 50,      # 50 points si tu parraines un ami
        'BONUS_INSCRIPTION': 20,     # 20 points offerts à l'inscription
        'DAYS_EXPIRATION_POINTS': 365,  # Les points expirent après 12 mois
        'TIERS': [
            {'code': 'bronze', 'nom': 'Bronze', 'seuil': 0, 'benefices': ['Livraison standard', 'Accès offres régulières']},
            {'code': 'argent', 'nom': 'Argent', 'seuil': 200, 'benefices': ['Livraison prioritaire', 'Offres early access']},
            {'code': 'or', 'nom': 'Or', 'seuil': 500, 'benefices': ['Livraison gratuite au-dessus de 50 000 FCFA', 'Accès ventes privées']},
        ],
        'DOUBLE_POINTS_SAISON': ['04', '05'],  # Avril-Mai : double points
    },
    'SAISONS': {
        'ALERTE_PRE_HIVERNAGE': '03-01',   # 1er mars : début des rappels
        'DEBUT_HIVERNAGE': '06-01',
        'FIN_HIVERNAGE': '10-31',
        'DEBUT_CONTRE_SAISON': '11-01',
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
