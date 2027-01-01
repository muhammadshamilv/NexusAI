from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(DJANGO_DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR.parent.parent / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts",
    "cases",
    "activity",
    "evidence",
    "observations",
    "processing",
    "correlation",
    "colourcheck",
    "peoplelabel",
    "search",
    "dashboard",
    "graph",
    "similarity",
    "registry",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "nexus.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "nexus.wsgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

# People sign in with an email, so we use our own User model (accounts.User).
# This must be set before the first migration.
AUTH_USER_MODEL = "accounts.User"

# Only argon2 (the brief's rule). Django's Argon2PasswordHasher uses argon2id.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]

# Sign-in cookie: not readable by JavaScript, not sent from other sites,
# and HTTPS-only everywhere except local work (DEBUG on).
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
# Behind Nginx the browser's address has a port (8080) that Django does not see, so name the allowed ones.
CSRF_TRUSTED_ORIGINS = [
    "http://localhost:8080", "http://127.0.0.1:8080", "http://localhost:5173", "http://127.0.0.1:5173",
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Everything needs sign-in unless a route says otherwise. Signing in uses the session cookie.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

# The fixed list of permissions and the default permissions of each role.
PERMISSIONS_FILE = BASE_DIR.parent.parent / "shared" / "permissions.json"

# Where original evidence files are kept. Outside Git (the data/ folder is ignored).
EVIDENCE_ROOT = Path(env("EVIDENCE_ROOT", default=str(BASE_DIR.parent.parent / "data" / "evidence")))

# The shared list of colours, object classes and synonyms.
TAXONOMY_FILE = BASE_DIR.parent.parent / "shared" / "taxonomy.json"

# Background work (Celery + Redis). A worker process reads evidence one file at a time.
CELERY_BROKER_URL = env("REDIS_URL", default="redis://localhost:6379/0")
# Only the search sentence needs an answer back from the worker (a few seconds, then it is forgotten).
CELERY_RESULT_BACKEND = CELERY_BROKER_URL if CELERY_BROKER_URL.startswith("redis") else "cache+memory://"
CELERY_RESULT_EXPIRES = 300
CELERY_TASK_IGNORE_RESULT = True
SEARCH_SENTENCE_WAIT_SECONDS = 5  # if the model has not answered by then, search by colour and kind alone
CELERY_TASK_ACKS_LATE = True  # a task that dies halfway is run again
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE

# The AI models (outside Git). The worker loads them, the web server never does.
ML_ROOT = BASE_DIR.parent.parent / "ml"
M4_MODEL_DIR = Path(env("M4_MODEL_DIR", default=str(ML_ROOT / "weights" / "m4_model")))
M1_WEIGHTS = Path(env("M1_WEIGHTS", default=str(ML_ROOT / "weights" / "yolo26m.pt")))
# Frames read per second of video. The brief says 10: fewer makes tracking unreliable.
VIDEO_SAMPLE_FPS = env.float("VIDEO_SAMPLE_FPS", default=10.0)
VIDEO_CONF = env.float("VIDEO_CONF", default=0.4)  # lower finds more, and more mistakes
VIDEO_BAG_CONF = env.float("VIDEO_BAG_CONF", default=0.2)  # bags are small, so they get a lower bar
VIDEO_IMGSZ = env.int("VIDEO_IMGSZ", default=1280)  # bigger finds small things (bags at night), but is slower
# The trained link ranker (M5). If the file is missing the hand-set baseline is used. Set to "" to force the baseline.
LINK_RANKER_FILE = env("LINK_RANKER_FILE", default=str(ML_ROOT / "weights" / "m5_ranker.txt"))
# The trained case-similarity weights (M6). If the file is missing the hand-set weights from the brief are used.
SIMILARITY_WEIGHTS_FILE = env("SIMILARITY_WEIGHTS_FILE", default=str(ML_ROOT / "weights" / "m6_weights.json"))
MODEL_VERSIONS = {"people_search": "m3 siglip2-base-patch16-224 (untrained)", "statement_reader": "m4 2.0.0 (RoBERTa-base)", "detector": "yolo26m pretrained + pipeline 1.0.0"}
