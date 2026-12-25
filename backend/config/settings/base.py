"""
Base settings to build other settings files upon.
"""

import ipaddress
import re
from pathlib import Path
from socket import gethostbyname, gethostname
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import environ
from django.utils.csp import CSP

from application.__init__ import __version__
from config.settings.database_options import postgresql_options
from config.settings.huey_database import create_huey_database

ROOT_DIR = Path(__file__).resolve(strict=True).parent.parent.parent
# application/
APPS_DIR = ROOT_DIR / "application"
env = environ.Env()


def env_time_zone(name: str, default: str) -> str:
    value = env.str(name, default=default)
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as e:
        raise ValueError(f"{name} '{value}' is not a valid IANA time zone, e.g. 'Europe/Berlin'") from e
    return value


READ_DOT_ENV_FILE = env.bool("DJANGO_READ_DOT_ENV_FILE", default=False)
if READ_DOT_ENV_FILE:
    # OS environment variables take precedence over variables from .env
    env.read_env(str(ROOT_DIR / ".env"))

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#debug
DEBUG = env.bool("DJANGO_DEBUG", False)

# https://docs.djangoproject.com/en/dev/ref/settings/#secret-key
SECRET_KEY = env("DJANGO_SECRET_KEY")
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = ["localhost", "127.0.0.1", gethostbyname(gethostname())] + [
    x.strip() for x in env("ALLOWED_HOSTS").split(",")
]

# https://docs.djangoproject.com/en/dev/ref/settings/#time-zone
TIME_ZONE = env_time_zone("TIME_ZONE", "CET")
# https://docs.djangoproject.com/en/dev/ref/settings/#language-code
LANGUAGE_CODE = "en-us"
# https://docs.djangoproject.com/en/dev/ref/settings/#site-id
SITE_ID = 1
# https://docs.djangoproject.com/en/dev/ref/settings/#use-i18n
USE_I18N = True
# https://docs.djangoproject.com/en/dev/ref/settings/#use-tz
USE_TZ = True
# https://docs.djangoproject.com/en/dev/ref/settings/#locale-paths
LOCALE_PATHS = [str(ROOT_DIR / "locale")]

# CACHES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#caches
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "",
    }
}

# DATABASES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#databases

if env("DATABASE_ENGINE") == "django.db.backends.sqlite3":
    DATABASES = {
        "default": {
            "ATOMIC_REQUESTS": True,
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": env.str("DATABASE_DB", "/var/lib/sqlite/secobserve.db"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ATOMIC_REQUESTS": True,
            "ENGINE": env("DATABASE_ENGINE"),
            "HOST": env("DATABASE_HOST"),
            "PORT": env("DATABASE_PORT"),
            "NAME": env("DATABASE_DB"),
            "USER": env("DATABASE_USER"),
            "PASSWORD": env("DATABASE_PASSWORD"),
        }
    }

    if env("DATABASE_ENGINE") == "django.db.backends.mysql":
        DATABASES["default"]["OPTIONS"] = {"charset": "utf8mb4"}
        if env("MYSQL_AZURE", default="false") == "flexible":
            DATABASES["default"]["OPTIONS"]["ssl"] = {"ca": "/app/combined-ca-certificates.pem"}

    if env("DATABASE_ENGINE") == "django.db.backends.postgresql":
        DATABASES["default"]["OPTIONS"] = postgresql_options(env)

# https://docs.djangoproject.com/en/stable/ref/settings/#std:setting-DEFAULT_AUTO_FIELD
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# URLS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#root-urlconf
ROOT_URLCONF = "config.urls"
# https://docs.djangoproject.com/en/dev/ref/settings/#wsgi-application
WSGI_APPLICATION = "config.wsgi.application"

# APPS
# ------------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.forms",
]
THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "django_filters",
    "huey.contrib.djhuey",
    "huey.contrib.djhuey.stats",
]

LOCAL_APPS = [
    "application.access_control",
    "application.audit_trail",
    "application.background_tasks",
    "application.commons",
    "application.constance",
    "application.core",
    "application.crypto_assets",
    "application.epss",
    "application.import_observations",
    "application.issue_tracker",
    "application.licenses",
    "application.metrics",
    "application.notifications",
    "application.reports",
    "application.rules",
    "application.scancodeio",
    "application.vex",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#installed-apps
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# https://docs.djangoproject.com/en/dev/ref/settings/#authentication-backends
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
]

# https://docs.djangoproject.com/en/dev/ref/settings/#auth-user-model
AUTH_USER_MODEL = "access_control.User"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-redirect-url
LOGIN_REDIRECT_URL = "users:redirect"
# https://docs.djangoproject.com/en/dev/ref/settings/#login-url
LOGIN_URL = "account_login"

# PASSWORDS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#password-hashers
PASSWORD_HASHERS = [
    # https://docs.djangoproject.com/en/dev/topics/auth/passwords/#using-argon2-with-django
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]
# https://docs.djangoproject.com/en/dev/ref/settings/#auth-password-validators
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# MIDDLEWARE
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#middleware
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # Deactivated LocaleMiddleware to ensure English messages
    # "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.common.BrokenLinkEmailsMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "application.commons.services.global_request.GlobalRequestMiddleware",
    "application.notifications.api.exception_handler.ExceptionNotificationMiddleware",
    "application.access_control.services.legacy_api_token.LegacyAPITokenMiddleware",
    "application.commons.services.request_cache.RequestCacheMiddleware",
    "application.commons.services.security_headers.SecurityHeadersMiddleware",
]

# STATIC
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#static-root
STATIC_ROOT = str(APPS_DIR / "staticfiles")
# https://docs.djangoproject.com/en/dev/ref/settings/#static-url
STATIC_URL = "/django-static/"
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#std:setting-STATICFILES_DIRS
STATICFILES_DIRS = [str(APPS_DIR / "static")]
# https://docs.djangoproject.com/en/dev/ref/contrib/staticfiles/#staticfiles-finders
STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]


def whitenoise_security_headers(headers: dict, path: str, url: str) -> None:
    headers["Permissions-Policy"] = "geolocation=() camera=(), microphone=()"


# https://whitenoise.evans.io/en/stable/django.html#WHITENOISE_ADD_HEADERS_FUNCTION
WHITENOISE_ADD_HEADERS_FUNCTION = whitenoise_security_headers

# MEDIA
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#media-root
MEDIA_ROOT = str(APPS_DIR / "media")
# https://docs.djangoproject.com/en/dev/ref/settings/#media-url
MEDIA_URL = "/media/"

# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
TEMPLATES = [
    {
        # https://docs.djangoproject.com/en/dev/ref/settings/#std:setting-TEMPLATES-BACKEND
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # https://docs.djangoproject.com/en/dev/ref/settings/#dirs
        "DIRS": [str(ROOT_DIR / "templates")],
        # https://docs.djangoproject.com/en/dev/ref/settings/#app-dirs
        "APP_DIRS": True,
        "OPTIONS": {
            # https://docs.djangoproject.com/en/dev/ref/settings/#template-context-processors
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.template.context_processors.i18n",
                "django.template.context_processors.media",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

# https://docs.djangoproject.com/en/dev/ref/settings/#form-renderer
FORM_RENDERER = "django.forms.renderers.TemplatesSetting"

# FIXTURES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#fixture-dirs
FIXTURE_DIRS = (str(APPS_DIR / "fixtures"),)

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-age
SESSION_COOKIE_AGE = 86400  # 1 day in seconds
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-httponly
SESSION_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-samesite
SESSION_COOKIE_SAMESITE = "Strict"
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-secure
SESSION_COOKIE_SECURE = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-httponly
CSRF_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-samesite
CSRF_COOKIE_SAMESITE = "Strict"
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-secure
CSRF_COOKIE_SECURE = True
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-browser-xss-filter
SECURE_BROWSER_XSS_FILTER = False
# https://docs.djangoproject.com/en/dev/ref/settings/#x-frame-options
X_FRAME_OPTIONS = "DENY"
# https://django-csp.readthedocs.io/en/latest/configuration.html
SECURE_CSP = {
    "base-uri": [CSP.NONE],
    "default-src": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.SELF],
    "object-src": [CSP.NONE],
    "script-src": [CSP.SELF],
}
# https://docs.djangoproject.com/en/dev/ref/middleware/#http-strict-transport-security
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_PRELOAD = True
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-referrer-policy
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
# https://docs.djangoproject.com/en/dev/ref/settings/#email-host
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
# https://docs.djangoproject.com/en/dev/ref/settings/#email-port
EMAIL_PORT = env("EMAIL_PORT", default=1025)
# https://docs.djangoproject.com/en/dev/ref/settings/#email-host-user
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
# https://docs.djangoproject.com/en/dev/ref/settings/#email-host-password
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
# https://docs.djangoproject.com/en/dev/ref/settings/#email-use-tls
EMAIL_USE_TLS = env("EMAIL_USE_TLS", default=False)
# https://docs.djangoproject.com/en/dev/ref/settings/#email-timeout
EMAIL_TIMEOUT = 5

# ADMIN
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#admins
ADMINS = [("admin", "admin@example.com")]
# https://docs.djangoproject.com/en/dev/ref/settings/#managers
MANAGERS = ADMINS

# LOGGING
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#logging
# See https://docs.djangoproject.com/en/dev/topics/logging for
# more details on how to customize your logging configuration.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "%(levelname)s | %(asctime)s | %(name)s | " "%(process)d %(thread)d | %(message)s"}
    },
    "handlers": {
        "console": {
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        }
    },
    "root": {"level": "INFO", "handlers": ["console"]},
    "loggers": {
        # "django.db.backends": {
        #     "level": "DEBUG",
        #     "handlers": ["console"],
        # },
        "werkzeug": {
            "handlers": ["console"],
            "level": "CRITICAL",
        },
        "django.request": {
            "handlers": ["console"],
            "level": "CRITICAL",
        },
        "huey": {
            "handlers": ["console"],
            "level": "WARNING",
        },
    },
}

# django-rest-framework - https://www.django-rest-framework.org/api-guide/settings/
# -------------------------------------------------------------------------------
# AUTHENTICATION
# ------------------------------------------------------------------------------
if env.get_value("OIDC_AUTHORITY", default=None):
    DEFAULT_AUTHENTICATION_CLASSES = [
        "application.access_control.services.oidc_authentication.OIDCAuthentication",
        "application.access_control.services.api_token_authentication.APITokenAuthentication",
        "application.access_control.services.jwt_authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ]
else:
    DEFAULT_AUTHENTICATION_CLASSES = [
        "application.access_control.services.api_token_authentication.APITokenAuthentication",
        "application.access_control.services.jwt_authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ]

LOGIN_THROTTLE_RATE = env.str("LOGIN_THROTTLE_RATE", "10/minute")
# REST framework only reads the first letter of the period
if not re.fullmatch(r"\d+/[smhd][a-z]*", LOGIN_THROTTLE_RATE):
    raise ValueError(
        f"LOGIN_THROTTLE_RATE '{LOGIN_THROTTLE_RATE}' must have the format <number>/<second|minute|hour|day>"
    )

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": DEFAULT_AUTHENTICATION_CLASSES,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "application.commons.utils.PageNumberWithPageSizePagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "10/second",
        "user": "100/second",
        "login": LOGIN_THROTTLE_RATE,
    },
    "EXCEPTION_HANDLER": "notifications.api.exception_handler.custom_exception_handler",
}

# django-cors-headers - https://github.com/adamchainz/django-cors-headers#setup
CORS_ALLOWED_ORIGINS = [x.strip() for x in env("CORS_ALLOWED_ORIGINS").split(",")]
CORS_EXPOSE_HEADERS = ("content-disposition",)

# Your stuff...
# ------------------------------------------------------------------------------

SPECTACULAR_SETTINGS = {
    "TITLE": "SecObserve",
    "DESCRIPTION": "...",
    "VERSION": __version__,
    # show file selection dialogue, see https://github.com/tfranzel/drf-spectacular/issues/455
    "COMPONENT_SPLIT_REQUEST": True,
    "SWAGGER_UI_DIST": "SIDECAR",  # shorthand to use the sidecar instead
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "SWAGGER_UI_SETTINGS": {"docExpansion": "none"},
    "ENUM_GENERATE_CHOICE_DESCRIPTION": False,
    "ENUM_NAME_OVERRIDES": {
        "ApprovalStatusEnum": "application.core.types.Assessment_Status.ASSESSMENT_STATUS_CHOICES_APPROVAL",
        "AssessmentStatusEnum": "application.core.types.Assessment_Status.ASSESSMENT_STATUS_CHOICES",
        "ComponentTypeEnum": "application.licenses.types.Component_Type.TYPE_CHOICES",
        "NotificationTypeEnum": "application.notifications.models.Notification.TYPE_CHOICES",
        "ParserTypeEnum": "application.import_observations.types.Parser_Type.TYPE_CHOICES",
        "PotentialDuplicateTypeEnum": "application.core.models.Potential_Duplicate.POTENTIAL_DUPLICATE_TYPES",
        "RuleStatusEnum": "application.rules.types.Rule_Status.RULE_STATUS_CHOICES",
        "RuleTypeEnum": "application.rules.types.Rule_Type.RULE_TYPE_CHOICES",
        "SeverityEnum": "application.core.types.Severity.SEVERITY_CHOICES",
        "Status82cEnum": "application.core.types.Status.STATUS_CHOICES",
        "VexDocumentTypeEnum": "application.vex.types.VEX_Document_Type.VEX_DOCUMENT_TYPE_CHOICES",
        "VexJustificationEnum": "application.core.types.VEX_Justification.VEX_JUSTIFICATION_CHOICES",
    },
}

FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY")

HUEY_IMMEDIATE = env.bool("HUEY_IMMEDIATE", False)
if HUEY_IMMEDIATE not in [True, False]:
    raise ValueError("HUEY_IMMEDIATE must be True or False")

db = DATABASES["default"]
huey_sqlite_url = env.str("HUEY_SQLITE_URL", "sqlite:////var/lib/huey/huey.db")
huey_database = create_huey_database(db, huey_sqlite_url)
huey_stats_database = create_huey_database(db, huey_sqlite_url)

HUEY_WORKERS = env.int("HUEY_WORKERS", 3)
if HUEY_WORKERS < 1:
    raise ValueError("HUEY_WORKERS must be at least 1")

# Threads share one CPU core, processes use one core each but need more memory
HUEY_WORKER_TYPE = env.str("HUEY_WORKER_TYPE", "thread")
if HUEY_WORKER_TYPE not in ["thread", "process"]:
    raise ValueError("HUEY_WORKER_TYPE must be thread or process")

# The deprecated variable still wins; without TIME_ZONE the schedules stay in UTC instead of moving to its CET default
BACKGROUND_TASKS_TIME_ZONE = env_time_zone("BACKGROUND_TASKS_TIME_ZONE", env.str("TIME_ZONE", default="UTC"))

HUEY = {
    "huey_class": "application.background_tasks.services.prefixed_sql_storage.PrefixedSqlHuey",
    "name": "secobserve",
    "database": huey_database,
    "results": False,  # Store return values of tasks.
    "store_none": False,  # If a task returns None, do not save to results.
    "immediate": HUEY_IMMEDIATE,  # Check the variable for documentation
    "utc": True,  # Use UTC for all times internally.
    "consumer": {
        "workers": HUEY_WORKERS,  # Number of worker threads/processes.
        "worker_type": HUEY_WORKER_TYPE,
        "initial_delay": 0.1,  # Smallest polling interval, same as -d.
        "backoff": 1.15,  # Exponential backoff using this rate, -b.
        "max_delay": 10.0,  # Max possible polling interval, -m.
        "scheduler_interval": 1,  # Check schedule every second, -s.
        "periodic": True,  # Enable crontab feature.
        "check_worker_health": True,  # Enable worker health checks.
        "health_check_interval": 60,  # Check worker health every second.
    },
}

# A task running for longer than this is considered stuck by the command check_background_tasks
HUEY_TASK_MAX_RUNTIME_HOURS = env.float("HUEY_TASK_MAX_RUNTIME_HOURS", 12)
if HUEY_TASK_MAX_RUNTIME_HOURS <= 0:
    raise ValueError("HUEY_TASK_MAX_RUNTIME_HOURS must be greater than 0")

# Retries of the OSV scan of a product after a transient error, e.g. an outage of OSV or a lost database connection
OSV_SCAN_RETRIES = env.int("OSV_SCAN_RETRIES", 2)
if OSV_SCAN_RETRIES < 0:
    raise ValueError("OSV_SCAN_RETRIES must not be negative")
OSV_SCAN_RETRY_DELAY = env.int("OSV_SCAN_RETRY_DELAY", 300)
if OSV_SCAN_RETRY_DELAY < 0:
    raise ValueError("OSV_SCAN_RETRY_DELAY must not be negative")

# Directory with the EPSS, cvss-bt and license data files, for installations without internet access
OFFLINE_DATA_DIR = env.str("OFFLINE_DATA_DIR", "")

# Outbound webhooks
WEBHOOK_RETRY_DELAYS = env.list("WEBHOOK_RETRY_DELAYS", cast=int, default=[60, 300, 1800, 7200, 21600])
if not WEBHOOK_RETRY_DELAYS or any(delay < 1 for delay in WEBHOOK_RETRY_DELAYS):
    raise ValueError("WEBHOOK_RETRY_DELAYS must be a non-empty list of positive integers")
WEBHOOK_TIMEOUT = env.int("WEBHOOK_TIMEOUT", 10)
if WEBHOOK_TIMEOUT < 1:
    raise ValueError("WEBHOOK_TIMEOUT must be at least 1")
WEBHOOK_FAILURE_ALERT_THRESHOLD = env.int("WEBHOOK_FAILURE_ALERT_THRESHOLD", 5)
if WEBHOOK_FAILURE_ALERT_THRESHOLD < 1:
    raise ValueError("WEBHOOK_FAILURE_ALERT_THRESHOLD must be at least 1")
WEBHOOK_DELIVERY_RETENTION_DAYS = env.int("WEBHOOK_DELIVERY_RETENTION_DAYS", 30)
if WEBHOOK_DELIVERY_RETENTION_DAYS < 1:
    raise ValueError("WEBHOOK_DELIVERY_RETENTION_DAYS must be at least 1")
WEBHOOK_ALLOWED_NETWORKS = [
    ipaddress.ip_network(network.strip(), strict=False)
    for network in env.list("WEBHOOK_ALLOWED_NETWORKS", default=[])
    if network.strip()
]

# Archive of the uploaded files on S3, switched off without a bucket
UPLOADED_FILES_S3_BUCKET = env.str("UPLOADED_FILES_S3_BUCKET", "")
UPLOADED_FILES_S3_ENDPOINT_URL = env.str("UPLOADED_FILES_S3_ENDPOINT_URL", "")
UPLOADED_FILES_S3_REGION = env.str("UPLOADED_FILES_S3_REGION", "us-east-1")
UPLOADED_FILES_S3_ADDRESSING_STYLE = env.str("UPLOADED_FILES_S3_ADDRESSING_STYLE", "auto")
if UPLOADED_FILES_S3_ADDRESSING_STYLE not in ["auto", "path", "virtual"]:
    raise ValueError("UPLOADED_FILES_S3_ADDRESSING_STYLE must be auto, path or virtual")
# Directory for files that could not be stored, shared by api and background; empty keeps no local copy
UPLOADED_FILES_LOCAL_DIR = env.str("UPLOADED_FILES_LOCAL_DIR", "")

HUEY_STATS = {
    "database": huey_stats_database,
    # The statistics keep the newest max_events rows per queue, and every task writes one row per
    # signal. huey's default of 2000 is filled by a single import that enqueues a task per product,
    # which leaves the background task statistics showing nothing but those enqueues.
    "max_events": env.int("HUEY_STATS_MAX_EVENTS", 100000),
    # huey's default of 6 hours would prune the in-flight entry of a stuck task before it is reported as stuck
    "inflight_hours": HUEY_TASK_MAX_RUNTIME_HOURS + 6,
}
