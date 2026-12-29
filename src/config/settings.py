"""
Django settings for kindly.

All configuration comes from environment variables; secrets come from files
whose path is given in an environment variable ending in ``_FILE`` (the same
convention the official PostgreSQL image uses). Nothing secret lives in the
repository.
"""

import os
from datetime import date
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise ImproperlyConfigured(f"Environment variable {name} is not set")
    return value


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, "true" if default else "false").strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


def secret(name: str) -> str:
    """Read a secret from the file named by ``<name>_FILE``."""
    path = env(f"{name}_FILE")
    try:
        return Path(path).read_text().strip()
    except OSError as exc:
        raise ImproperlyConfigured(f"Cannot read secret file for {name}") from exc


# Which process this is: each one only loads the secrets it needs (ADR-0006).
#   web      web application: Django key, MFA key, *public* credential key,
#            key for diary notes
#   worker   import worker: *private* credential key(s), key for diary notes
#   migrate  migrations: only its database password
#   test     test runner: everything, with its own throw-away keys
KINDLY_PROCESS = env("KINDLY_PROCESS", "web")
if KINDLY_PROCESS not in {"web", "worker", "migrate", "test"}:
    raise ImproperlyConfigured(f"Unknown KINDLY_PROCESS {KINDLY_PROCESS!r}")


def process_secret(name: str, *processes: str) -> str:
    """A secret only some processes get; empty for the others.

    Django refuses to run with an empty SECRET_KEY as soon as it is used, so a
    process that unexpectedly needs a secret it was not given fails loudly.
    """
    return secret(name) if KINDLY_PROCESS in {*processes, "test"} else ""


# --- Core -------------------------------------------------------------------

SECRET_KEY = process_secret("DJANGO_SECRET_KEY", "web")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",  # used by allauth's session list
    "django.contrib.postgres",  # ArrayField for shared areas (part of Django)
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.usersessions",
    "oauth2_provider",  # sign-in of an outside advisor (ADR-0191, assistant/mcp.py)
    "core",
    "accounts",
    "sources",
    "sources.hevy",
    "sources.garmin",
    "sources.resmed",
    "sources.apple_health",  # the export of the Health app as a file (ADR-0159)
    "sources.gcal",
    "sources.outlook",
    "sources.todoist",
    "sources.clickup",
    "sources.habitify",
    "sources.weather",
    "sources.kachelmann",
    "sharing",
    "health",
    "analysis",
    "home",
    "mind",
    "contacts",
    "documents",
    "planner",
    "reminders",
    "meds",
    "questionnaires",
    "careplan",
    "visit",
    "women",
    "selfcare",
    "goals",
    "modules",
    "feedback",
    "notices",
    "assistant",
    "nutrition",
    "public",  # public pages per target group and the waiting list (Zielgruppen Z0.4)
    "consumption",  # alcohol and tobacco (Zielgruppen Z2, Z8)
    "headache",  # headache diary (Zielgruppen Z3)
    "illness",  # acute illness: symptoms, temperature (ADR-0164)
    "focus",  # everyday life and focus (Zielgruppen Z6)
    "energy",  # dividing one's energy (Zielgruppen Z7)
    "shifts",  # shift work (Zielgruppen Z9)
    "recovery",  # recovery together with counselling (Zielgruppen Z10), behind KINDLY_RECOVERY
    "api",  # the root of the API and its contract (ADR-0162)
    "glucose",  # glucose next to sleep, training and meals (Zielgruppen Z11), behind KINDLY_GLUCOSE
    "offline",  # using kindly without a network (ADR-0163)
]

# fddb (ADR-0038) reads the diary page with the person's sign-in; fddb's
# terms do not provide for that. The operator can switch the module off.
if env_bool("KINDLY_SOURCE_FDDB", True):
    INSTALLED_APPS.append("sources.fddb")

# YAZIO (ADR-0080) signs in to the app's interface with the person's sign-in.
# It needs the YAZIO app's client id and secret (the same in every app,
# published by community projects; docs/quellen/yazio.md) from the operator's
# environment, never from the repository. Without them the module is off.
KINDLY_YAZIO_CLIENT_ID = os.environ.get("KINDLY_YAZIO_CLIENT_ID", "").strip()
KINDLY_YAZIO_CLIENT_SECRET = os.environ.get("KINDLY_YAZIO_CLIENT_SECRET", "").strip()
# Offered only with a client id, from here or the administration (ADR-0175: sources/keys.py).
if env_bool("KINDLY_SOURCE_YAZIO", True):
    INSTALLED_APPS.append("sources.yazio")

# Polar (ADR-0097): AccessLink with kindly's own client at Polar. The web
# process needs the client id (it sends the person to Polar's consent page),
# only the worker has the client secret (it exchanges the code for a token).
# Without a client id the module is off.
KINDLY_POLAR_CLIENT_ID = os.environ.get("KINDLY_POLAR_CLIENT_ID", "").strip()
if env_bool("KINDLY_SOURCE_POLAR", True):  # offered only with a client id (ADR-0175)
    INSTALLED_APPS.append("sources.polar")

# Writing into Google and Outlook calendars (ADR-0140): kindly's own app at
# Google and at Microsoft. Like Polar: the web process has the client id (the
# consent page), only the worker the secret. Without a client id the module is off.
KINDLY_GOOGLE_CLIENT_ID = os.environ.get("KINDLY_GOOGLE_CLIENT_ID", "").strip()
KINDLY_MICROSOFT_CLIENT_ID = os.environ.get("KINDLY_MICROSOFT_CLIENT_ID", "").strip()
KINDLY_MICROSOFT_TENANT = os.environ.get("KINDLY_MICROSOFT_TENANT", "").strip() or "common"
# Offered only with a client id, from here or the administration (ADR-0175).
INSTALLED_APPS += ["sources.gcal_write", "sources.outlook_write"]

# Synthetic demo source for development (never in production).
KINDLY_DEMO_SOURCE = env_bool("KINDLY_DEMO_SOURCE", False)
if KINDLY_DEMO_SOURCE:
    INSTALLED_APPS.append("sources.demo")

MIDDLEWARE = [
    # Too large requests are refused before anything reads them (S-DH1).
    "core.middleware.RequestSizeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # The audit log learns the address of an administration account's request (ADR-0148).
    "accounts.audit_log.RequestMiddleware",
    # The operations log: errors and slow pages, by the page's name only (ADR-0148).
    "core.middleware.OpsLogMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "allauth.usersessions.middleware.UserSessionsMiddleware",
    # The active role of the sign-in (ADR-0154): after allauth, which keeps seeing the account one signed in
    # with; before acting for someone and before the RLS context.
    "accounts.profiles.ProfileMiddleware",
    # Acting for someone else (ADR-0057): must come before the RLS context.
    "sharing.proxy.ProxyMiddleware",
    # Row-Level Security: tell PostgreSQL whose data this request may see.
    "core.middleware.UserContextMiddleware",
    # Language from the user's personal settings (overrides browser language).
    "accounts.middleware.UserLanguageMiddleware",
    # Inactivity timeout, lifetime since sign-in, new id after re-authentication.
    "accounts.sessions.SessionLifetimeMiddleware",
    # Accounts that need MFA (admins; everybody if the security settings
    # say so) may only reach the MFA setup pages until they have it.
    "accounts.middleware.RequireMFAMiddleware",
    # Admin accounts are for administration only (ADR-0012).
    "accounts.middleware.AdminAccountsAdministrateOnlyMiddleware",
    "accounts.middleware.ProfessionalsAccompanyOnlyMiddleware",
    # Personal accounts consent to the processing of health data first (ADR-0103).
    "accounts.middleware.RequireConsentMiddleware",
    "accounts.middleware.AskAddressMiddleware",  # ADR-0111
    # A wrong method gets a page with title and language, not an empty one (B17).
    "core.middleware.NotAllowedPageMiddleware",
    # Pages of switched-off modules (ADR-0058).
    "modules.middleware.ModuleMiddleware",
    # Offline use (ADR-0163): an entry made without a network is taken once; signing out deletes the device copy.
    "offline.middleware.OnceMiddleware",
    "offline.middleware.ForgetOnSignOutMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.brand.context",
                "accounts.context.profile",
                "accounts.context.beta",
                "accounts.admin_nav.context",
                "reminders.context.due",
                "modules.nav.context",
                "modules.tour.context",
                "assistant.context.assistant",
                "notices.context.announcements",
                "sharing.message_views.context",
            ],
        },
    },
]

# --- Database and cache -----------------------------------------------------


# Two databases (ADR-0008): accounts (who someone is) and data (health data
# under a pseudonym). No foreign key crosses them; core.routers decides which
# app lives where. Same server for now; production moves "default" to a
# server of its own.
def _database(name: str, prefix: str) -> dict:
    """A connection. ``prefix`` (ACCOUNTS or DATA) lets each database have a
    server, user and password of its own (stage 3 of ADR-0008, DA-17):
    POSTGRES_ACCOUNTS_HOST, POSTGRES_DATA_PASSWORD_FILE and so on; without
    them both use the common POSTGRES_* settings, as on one server today."""

    def own(setting: str, default: str | None = None) -> str:
        return env(f"POSTGRES_{prefix}_{setting}", env(f"POSTGRES_{setting}", default))

    password = (
        f"POSTGRES_{prefix}_PASSWORD" if os.environ.get(f"POSTGRES_{prefix}_PASSWORD_FILE") else "POSTGRES_PASSWORD"
    )
    return {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": own("HOST", "db"),
        "PORT": own("PORT", "5432"),
        "NAME": name,
        # kindly_web, kindly_worker or kindly_owner, depending on the process.
        "USER": own("USER"),
        "PASSWORD": secret(password),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"options": connection_options(KINDLY_PROCESS)},
    }


# Per process, the same as docker/db/roles.sql sets per role (which also covers a shell or psql):
# * ADR-0100, DA-15: no JIT compilation. The Row-Level Security rules make PostgreSQL overestimate
#   small queries and compile them first; that took 1 s of a 1.1 s query.
# * DA-08 (ADR-0114): time limits, so a hanging statement or an open transaction does not hold locks
#   and connections. Longer work sets more with SET LOCAL.
TIME_LIMITS = {
    "web": {"statement_timeout": "30s", "lock_timeout": "5s", "idle_in_transaction_session_timeout": "60s"},
    "worker": {"statement_timeout": "5min", "idle_in_transaction_session_timeout": "10min"},
    "migrate": {"lock_timeout": "10s"},
}


def connection_options(process: str) -> str:
    limits = {"jit": "off", **TIME_LIMITS.get(process, {})}
    return " ".join(f"-c {name}={value}" for name, value in limits.items())


DATABASES = {
    "default": _database(env("POSTGRES_ACCOUNTS_DB", "kindly_accounts"), "ACCOUNTS"),
    "data": _database(env("POSTGRES_DATA_DB", "kindly_data"), "DATA"),
}
if KINDLY_PROCESS == "worker":
    # The worker may not even connect to the accounts database (no CONNECT
    # privilege); any accidental use of it fails at once instead.
    DATABASES["default"] = {"ENGINE": "django.db.backends.dummy"}
DATABASE_ROUTERS = ["core.routers.DataRouter"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# allauth stores rate-limit counters and used TOTP codes in the cache. A
# per-process memory cache would let an attacker multiply the limits by the
# number of worker processes, so a shared database cache is used.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "django_cache",
    }
}

# --- Source credentials (ADR-0006) ------------------------------------------

# The web process only has the public key: it can encrypt credentials, never
# decrypt them. Only the worker has the private key(s); the file may hold
# several PEM keys so a key can be replaced without losing older credentials.
KINDLY_CREDENTIAL_PUBLIC_KEY = process_secret("KINDLY_CREDENTIAL_PUBLIC_KEY", "web")
KINDLY_CREDENTIAL_PRIVATE_KEYS = process_secret("KINDLY_CREDENTIAL_PRIVATE_KEYS", "worker")
# Keyed hash of the account ids at the sources (ADR-0008 stage 2, ADR-0116): the worker only (the assistant,
# also a worker process, does without it).
KINDLY_ACCOUNT_ID_KEY = (
    secret("KINDLY_ACCOUNT_ID_KEY")
    if KINDLY_PROCESS in {"worker", "test"} and env("KINDLY_ACCOUNT_ID_KEY_FILE", "")
    else ""
)

# --- Import worker (ADR-0005) ------------------------------------------------

KINDLY_SYNC_INTERVAL_MINUTES = int(env("KINDLY_SYNC_INTERVAL_MINUTES", "60"))
KINDLY_WORKER_POLL_SECONDS = int(env("KINDLY_WORKER_POLL_SECONDS", "30"))


def optional_secret(name: str, *processes: str) -> str:
    """A secret that may be missing (a feature stays off without it)."""
    path = env(f"{name}_FILE", "")
    if KINDLY_PROCESS not in processes or not path:
        return ""
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


# Looking up the active ingredient of a product on the web (ADR-0065): the
# worker searches with Kagi; without a key the person is told it is not set
# up. The web process only decides whether to offer the button.
KINDLY_KAGI_API_KEY = optional_secret("KINDLY_KAGI_API_KEY", "worker")
# Polar's client secret (ADR-0097), worker only.
KINDLY_POLAR_CLIENT_SECRET = optional_secret("KINDLY_POLAR_CLIENT_SECRET", "worker")
# Google's and Microsoft's client secrets for writing into calendars (ADR-0140), worker only.
KINDLY_GOOGLE_CLIENT_SECRET = optional_secret("KINDLY_GOOGLE_CLIENT_SECRET", "worker")
KINDLY_MICROSOFT_CLIENT_SECRET = optional_secret("KINDLY_MICROSOFT_CLIENT_SECRET", "worker")
KINDLY_PRODUCT_LOOKUP = env_bool("KINDLY_PRODUCT_LOOKUP", True)

# --- Users and passwords ----------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "allauth.account.auth_backends.AuthenticationBackend",
]

# Argon2id first: memory-hard, recommended by OWASP. Older hashes are upgraded
# automatically on the next login.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

# ASVS 5.0 V6.2 (docs/asvs-l2.md): at least 15 characters (the strongly
# recommended value), no composition rules and no maximum below 64, common
# passwords blocked (Django's list of 20,000), passwords similar to the user's
# data or built from kindly's context words blocked.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 15},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
    {"NAME": "accounts.passwords.ContextWordValidator"},
    # Known from data breaches (Pwned Passwords via the worker; switch in the
    # admin's security settings).
    {"NAME": "accounts.pwned.PwnedPasswordValidator"},
]
# How long a password check waits for the worker to fetch a Pwned Passwords range.
KINDLY_PWNED_WAIT_SECONDS = float(env("KINDLY_PWNED_WAIT_SECONDS", "5"))
# Links to set or reset a password (also invitations) are valid for one day;
# an admin can resend an invitation.
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24

LOGIN_URL = "account_login"
LOGIN_REDIRECT_URL = "home"

# --- allauth: accounts ------------------------------------------------------

ACCOUNT_ADAPTER = "accounts.adapter.AccountAdapter"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[kindly] "
# Do not reveal whether an email address has an account.
ACCOUNT_PREVENT_ENUMERATION = True
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = False
ACCOUNT_LOGIN_ON_PASSWORD_RESET = False
# Fresh login required for sensitive actions within this many seconds.
ACCOUNT_REAUTHENTICATION_TIMEOUT = 300
ACCOUNT_REAUTHENTICATION_REQUIRED = True
# Changing the email address (ADR-0078): one address per account; a new one
# replaces it once confirmed by mail. With a second factor, allowed only
# right after the factor was asked again (accounts.fresh_mfa) - allauth
# would otherwise refuse new addresses on such accounts altogether.
ACCOUNT_CHANGE_EMAIL = True
MFA_ALLOW_UNVERIFIED_EMAIL = True
ACCOUNT_SESSION_REMEMBER = False
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
# The client address for allauth's rate limits (sign-in, password reset):
# Caddy is the one proxy in front of the web process and sets
# X-Forwarded-For itself (ignoring what a client sends). Without this, every
# visitor counted as Caddy's address, so a few failed sign-ins of one person
# locked everybody out (ADR-0072).
ALLAUTH_TRUSTED_PROXY_COUNT = 1

# Functions with a likely medical purpose (test of 2026-12-07, AP 4; ADR-0106): off until a lawyer has
# looked at them. Switched on only on purpose, per installation.
# The assistant may read laboratory values, medications, breathing therapy, mood, diary notes, cycle, prostate.
KINDLY_ASSISTANT_CLINICAL_AREAS = env_bool("KINDLY_ASSISTANT_CLINICAL_AREAS", False)
# "Maybe an early warning sign" in the mood diary (ADR-0054).
KINDLY_MIND_EARLY_HINTS = env_bool("KINDLY_MIND_EARLY_HINTS", False)
# Hints to crisis lines and the crisis plan in the head, under "More", offline, with messages and after an alarming
# entry (request, 2026-12-12: "erst einmal nicht"). Off until switched on; the crisis plan itself stays a module, the
# imprint keeps the emergency numbers, the assistant still names them when someone writes of a crisis (ADR-0144).
KINDLY_CRISIS_HINTS = env_bool("KINDLY_CRISIS_HINTS", False)
# For professionals: the list of people outside their normal range and the arrows ↑/↓ in the overview.
KINDLY_PRO_ALERTS = env_bool("KINDLY_PRO_ALERTS", False)
# Zielgruppen (ADR-0125 ff.): off until a lawyer has looked at them.
# Headache diary: "before attacks more often …" from the person's own data (Z3).
KINDLY_HEADACHE_TRIGGER_HINTS = env_bool("KINDLY_HEADACHE_TRIGGER_HINTS", False)
# Everyday life and focus: days with and without a medication side by side (Z6).
KINDLY_MED_EFFECT_VIEWS = env_bool("KINDLY_MED_EFFECT_VIEWS", False)
# Dividing one's energy: "perhaps less today" after a day of big strain (Z7).
KINDLY_PACING_HINTS = env_bool("KINDLY_PACING_HINTS", False)
# Recovery together with a counselling service: the whole topic, until a DPIA and a legal review exist (Z10).
KINDLY_RECOVERY = env_bool("KINDLY_RECOVERY", False)
# Glucose from a sensor: the whole topic and its sources, until the MDR classification is clarified (Z11).
KINDLY_GLUCOSE = env_bool("KINDLY_GLUCOSE", False)
# Questionnaires whose licence is not clarified (ADR-0134): ASRS part A, HIT-6, MIDAS.
KINDLY_LICENSED_QUESTIONNAIRES = env_bool("KINDLY_LICENSED_QUESTIONNAIRES", False)
# Stage C of training (ADR-0135): kindly adapts the amount of a professional's training plan within the bounds the
# professional set. Software that steers a therapy: a medical device; never on in production without CE marking.
KINDLY_TRAINING_ADAPT = env_bool("KINDLY_TRAINING_ADAPT", False)
# Dexcom (ADR-0133): the official API, developed against the sandbox only; without a client id no Dexcom.
KINDLY_DEXCOM_CLIENT_ID = os.environ.get("KINDLY_DEXCOM_CLIENT_ID", "").strip()
KINDLY_DEXCOM_CLIENT_SECRET = os.environ.get("KINDLY_DEXCOM_CLIENT_SECRET", "").strip()
KINDLY_DEXCOM_BASE_URL = os.environ.get("KINDLY_DEXCOM_BASE_URL", "https://sandbox-api.dexcom.com").strip()
if KINDLY_GLUCOSE:
    INSTALLED_APPS.append("sources.libreview")  # the LibreView export as a file (no unofficial interface)
    if KINDLY_DEXCOM_CLIENT_ID:
        INSTALLED_APPS.append("sources.dexcom")

# The topics a new account sees first when it chooses (Zielgruppen Z0.1, at most six; the rest under
# "More topics"). Package keys, comma-separated; empty: kindly's order (modules.registry.FEATURED).
# Building blocks and themes defined by a file (ADR-0143) live in src/definitions; a further folder for the tests'
# examples (tests/definitions). Empty in operation.
# Medical building blocks without certificate (ADR-0144): only in development and on staging; never in production.
KINDLY_UNCERTIFIED_MEDICAL = env_bool("KINDLY_UNCERTIFIED_MEDICAL", False)
# Medical parts without a server switch of their own that start switched off until the administration allows
# them (core.medical.is_on), comma-separated keys, e.g. "assistant_advice". Empty: all of them start on.
KINDLY_MEDICAL_START_OFF = frozenset(k.strip() for k in env("KINDLY_MEDICAL_START_OFF", "").split(",") if k.strip())
KINDLY_DEFINITIONS = os.environ.get("KINDLY_DEFINITIONS", "").strip()
KINDLY_FEATURED_THEMES = [k.strip() for k in os.environ.get("KINDLY_FEATURED_THEMES", "").split(",") if k.strip()]

# The product's name in every text (MD-04, Zielgruppen Z0.3): texts carry a placeholder (core/brand.py).
KINDLY_BRAND_NAME = os.environ.get("KINDLY_BRAND_NAME", "kindly")

# Self-registration is off until explicitly enabled (accounts by invitation).
KINDLY_SIGNUP_OPEN = env_bool("KINDLY_SIGNUP_OPEN", False)
# The waiting list on the public pages (ADR-0122): off in a fresh public installation, where nobody waits and
# strangers could make it send mails (ADR-0193).
KINDLY_WAITLIST = env_bool("KINDLY_WAITLIST", True)
# Beta phase (ADR-0074): a banner on every page to report problems and wishes.
KINDLY_BETA = env_bool("KINDLY_BETA", True)

# The maintenance mode (ADR-0146): files on a volume of their own that Caddy reads (notices/maintenance.py).
KINDLY_MAINTENANCE_DIR = os.environ.get("KINDLY_MAINTENANCE_DIR", "/srv/maintenance")
# Who runs this kindly (ADR-0103): shown in the privacy notice and the imprint.
# Empty values are shown as clearly marked gaps, so a missing detail is seen.
KINDLY_OPERATOR = {
    "name": env("KINDLY_OPERATOR_NAME", ""),
    "address": env("KINDLY_OPERATOR_ADDRESS", "").replace("\\n", "\n"),
    "email": env("KINDLY_OPERATOR_EMAIL", ""),
    "phone": env("KINDLY_OPERATOR_PHONE", ""),
    # Where it runs and which providers take part (host, mail), in the privacy notice's language: only the operator
    # knows it (ADR-0193).
    "hosting": env("KINDLY_OPERATOR_HOSTING", ""),
}
# The running release (set by the release stack, ADR-0072); shown with reports.
KINDLY_VERSION = env("KINDLY_VERSION", "dev")
# Where a report from the beta is taken over as an issue (ADR-0074): the
# administration's browser opens this page pre-filled; empty switches it off.
KINDLY_ISSUE_URL = env("KINDLY_ISSUE_URL", "")
# Professionals (doctors, therapists, ...) could sign up themselves (ADR-0033);
# during the beta they come with an invitation link like everyone (ADR-0073).
KINDLY_PROFESSIONAL_SIGNUP_OPEN = env_bool("KINDLY_PROFESSIONAL_SIGNUP_OPEN", False)

# --- allauth: MFA -----------------------------------------------------------

MFA_ADAPTER = "accounts.mfa_adapter.MFAAdapter"
# Fernet keys for encrypting TOTP secrets; first key encrypts, all decrypt.
KINDLY_MFA_ENCRYPTION_KEYS = [k for k in [process_secret("KINDLY_MFA_ENCRYPTION_KEY", "web")] if k]
# Keys for diary notes (ADR-0041): readable by the server (the person's pages
# in the web process, a future assistant in the worker), never stored in
# plain text. Several lines: the first encrypts, all decrypt (rotation).
KINDLY_NOTE_KEYS = [k.strip() for k in process_secret("KINDLY_NOTE_KEY", "web", "worker").splitlines() if k.strip()]
# Users choose their second factor on the MFA page. Optional for normal
# users, mandatory for staff (accounts.middleware). Passkeys/security keys
# (WebAuthn) need a fixed DNS name: on in production (KINDLY_WEBAUTHN=true,
# kindly.example.org), off on staging and in development, which run on an IP
# address (ADR-0003, ADR-0078). A passkey can also sign in on its own.
KINDLY_WEBAUTHN = env_bool("KINDLY_WEBAUTHN", False)
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"] + (["webauthn"] if KINDLY_WEBAUTHN else [])
MFA_TOTP_ISSUER = "kindly"
# The code field recognisable for password managers (accounts/mfa_forms.py).
MFA_FORMS = {
    "authenticate": "accounts.mfa_forms.TOTPAuthenticateForm",
    "reauthenticate": "accounts.mfa_forms.TOTPReauthenticateForm",
    "add_webauthn": "accounts.mfa_forms.AddPasskeyForm",
}
MFA_PASSKEY_LOGIN_ENABLED = KINDLY_WEBAUTHN
MFA_RECOVERY_CODE_COUNT = 10
# "Trust this browser" would skip MFA for a period; not wanted for health data.
MFA_TRUST_ENABLED = False

# --- allauth: sessions ------------------------------------------------------

USERSESSIONS_TRACK_ACTIVITY = True

# --- Sessions and cookies ---------------------------------------------------

# ASVS 7.3 (docs/asvs-l2.md): inactivity timeout and lifetime since sign-in are
# security settings in the admin (accounts.SecurityPolicy, default 30 minutes
# and 12 hours), enforced by accounts.sessions. The cookie lasts at most the
# upper bound of 24 hours (NIST SP 800-63B, AAL2).
SESSION_COOKIE_AGE = 60 * 60 * 24
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_NAME = "__Host-sessionid"
CSRF_COOKIE_NAME = "__Host-csrftoken"
LANGUAGE_COOKIE_NAME = "__Host-language"  # ASVS 3.3.1/3.3.3
LANGUAGE_COOKIE_SECURE = True
LANGUAGE_COOKIE_HTTPONLY = True
LANGUAGE_COOKIE_SAMESITE = "Lax"

# --- Retention (ADR-0013) ------------------------------------------------------
# How long logs are kept; removed daily by the housekeeping job (accounts) and
# by the worker (import runs and uploads, per pseudonym).
KINDLY_SECURITY_LOG_DAYS = int(env("KINDLY_SECURITY_LOG_DAYS", "365"))
# ADR-0148: the audit log (what the administration did and looked at) and the operations log (quality, no person)
KINDLY_AUDIT_LOG_DAYS = int(env("KINDLY_AUDIT_LOG_DAYS", "730"))
# ADR-0158: approved professional accounts need a second factor, 14 days after this day (or after joining)
KINDLY_PRO_MFA_FROM = date.fromisoformat(env("KINDLY_PRO_MFA_FROM", "2026-12-11"))
KINDLY_OPS_LOG_DAYS = int(env("KINDLY_OPS_LOG_DAYS", "90"))
# The state of the system in the administration (ADR-0151): where the web process finds the site's own certificate
# (Caddy, on the frontend network; empty: not checked), after how many hours without a backup the overview warns
# (0: no backups expected here, e.g. kindly-dev), and from which share of used disk.
KINDLY_TLS_CHECK = env("KINDLY_TLS_CHECK", "caddy:443")
KINDLY_BACKUP_MAX_HOURS = int(env("KINDLY_BACKUP_MAX_HOURS", "0") or 0)
KINDLY_DISK_WARN_PERCENT = int(env("KINDLY_DISK_WARN_PERCENT", "85"))
KINDLY_SLOW_REQUEST_MS = int(env("KINDLY_SLOW_REQUEST_MS", "3000"))
KINDLY_ADMIN_HISTORY_DAYS = int(env("KINDLY_ADMIN_HISTORY_DAYS", "730"))
KINDLY_IMPORT_LOG_DAYS = int(env("KINDLY_IMPORT_LOG_DAYS", "365"))

# Messages live in the session, not in a cookie of their own (ASVS 3.3).
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

# --- HTTP security ----------------------------------------------------------

# Caddy terminates TLS and sets X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SECURE_HSTS_SECONDS = int(env("DJANGO_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Strict CSP: no inline scripts or styles anywhere. allauth's templates only
# use external scripts plus <script type="application/json"> data blocks,
# which are not executed and therefore allowed under this policy.
# --- An outside advisor (ADR-0191): MCP with OAuth 2.1 --------------------------------------------------------
# The return addresses a client may register with (RFC 7591): Claude's and ChatGPT's. Comma-separated, https only;
# an entry ending in "*" allows one more path segment.
KINDLY_MCP_REDIRECTS = [
    u
    for u in env_list(
        "KINDLY_MCP_REDIRECTS",
        "https://claude.ai/api/mcp/auth_callback,https://claude.com/api/mcp/auth_callback,"
        # ChatGPT (request, 2026-12-16: its fixed address, and the one per connector (``*``: one more path segment)
        "https://chatgpt.com/connector_platform_oauth_redirect,https://chatgpt.com/connector/oauth/*",
    )
    if u.startswith("https://")
]
OAUTH2_PROVIDER = {
    "SCOPES": {"advisor": "Read kindly's guidance for planning, let kindly check plans, ask it short questions"},
    "DEFAULT_SCOPES": ["advisor"],
    "PKCE_REQUIRED": True,
    "ALLOWED_REDIRECT_URI_SCHEMES": ["https"],
    "ACCESS_TOKEN_EXPIRE_SECONDS": 3600,
    "REFRESH_TOKEN_EXPIRE_SECONDS": 30 * 24 * 3600,  # unused for a month: sign in again
    "ROTATE_REFRESH_TOKEN": True,
    "AUTHORIZATION_CODE_EXPIRE_SECONDS": 120,
    "REQUEST_APPROVAL_PROMPT": "force",  # the person agrees each time a client signs in
    "OIDC_ENABLED": False,
    "REFRESH_TOKEN_REUSE_PROTECTION": True,  # a replayed refresh token revokes the whole family
    "ALLOW_URI_WILDCARDS": False,
    # the behaviour of RFC 9700 (OAuth 2.0 Security Best Current Practice) everywhere: no implicit or password
    # grant, no "plain" PKCE, tokens only in the header and stored hashed, the issuer in the answer
    **{
        f"COMPLIANT_BCP_RFC9700_{gate}": True
        for gate in (
            "IMPLICIT_GRANT",
            "PASSWORD_GRANT",
            "PKCE_METHOD",
            "ACCESS_TOKEN_TRANSPORT",
            "AUTHZ_RESPONSE_ISS",
            "TOKEN_STORAGE",
            "REFRESH_TOKEN",
            "REDIRECT_URI_SCHEME",
            "REDIRECT_URI_MATCHING",
            "PKCE_REQUIRED",
        )
    },
}

SECURE_CSP = {
    "default-src": [CSP.NONE],
    "script-src": [CSP.SELF, "'inline-speculation-rules'"],  # only the prefetch rules in base.html, never code
    "style-src": [CSP.SELF],
    # data: for the TOTP QR code; blob: for a photo chosen for the assistant, shown and made smaller in the page
    # before it is sent (ADR-0192; request, 2026-12-17: "ich kann zwar ein Bild auswählen, es erscheint dann nirgends")
    "img-src": [CSP.SELF, "data:", "blob:"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "manifest-src": [CSP.SELF],  # the web app manifest (ADR-0162)
    "worker-src": [CSP.SELF],  # the service worker of the app
    # OAuth sources (ADR-0097): connecting ends in a redirect to the source's
    # consent page, which browsers check against form-action.
    "form-action": [
        CSP.SELF,
        *(["https://flow.polar.com"] if "sources.polar" in INSTALLED_APPS else []),
        *([KINDLY_DEXCOM_BASE_URL] if "sources.dexcom" in INSTALLED_APPS else []),
        *(["https://accounts.google.com"] if "sources.gcal_write" in INSTALLED_APPS else []),
        *(["https://login.microsoftonline.com"] if "sources.outlook_write" in INSTALLED_APPS else []),
        # an outside advisor's sign-in ends in a redirect back to it (ADR-0191)
        *sorted({f"{u.split('/')[0]}//{u.split('/')[2]}" for u in KINDLY_MCP_REDIRECTS}),
    ],
    "frame-ancestors": [CSP.NONE],
    "base-uri": [CSP.NONE],
}

# --- Email ------------------------------------------------------------------

# Django 6.1 style mail configuration (replaces EMAIL_HOST/EMAIL_PORT).
# In development all mail goes to Mailpit, which never delivers anything.
# In production (ADR-0072) a real mail server with a login: EMAIL_SECURITY
# "starttls" (port 587) or "tls" (port 465); the password is a file placed by
# Ben, read by the processes that send mail (web: sign-up, password reset;
# housekeeping, which runs as "migrate": reminders).
EMAIL_SECURITY = env("EMAIL_SECURITY", "none")
if EMAIL_SECURITY not in {"none", "starttls", "tls"}:
    raise ImproperlyConfigured(f"Unknown EMAIL_SECURITY {EMAIL_SECURITY!r}")
MAILERS = {
    "default": {
        "BACKEND": "core.mail.LoggingBackend",  # SMTP with a line in the operations log (ADR-0148)
        "OPTIONS": {
            "host": env("EMAIL_HOST", "mailpit"),
            "port": int(env("EMAIL_PORT", "1025")),
            "username": env("EMAIL_USER", ""),
            "password": optional_secret("EMAIL_PASSWORD", "web", "migrate"),
            "use_tls": EMAIL_SECURITY == "starttls",
            "use_ssl": EMAIL_SECURITY == "tls",
            "timeout": 10,
        },
    }
}
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "kindly <noreply@kindly.invalid>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# --- Internationalisation ---------------------------------------------------

LANGUAGE_CODE = "de"
LANGUAGES = [("de", _("German"))]
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True
USE_TZ = True
TIME_ZONE = "Europe/Berlin"

# --- Static files -----------------------------------------------------------

STATIC_URL = "static/"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "core.storage.VersionedStaticFilesStorage"},  # release in the address, cached long
}
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(env("DJANGO_STATIC_ROOT", "/srv/static"))

# --- Logging ----------------------------------------------------------------

# Plain logs to stdout. Request bodies, form data and tokens are never logged;
# Django only logs method, path and status for errors.
# One JSON object per line (ADR-0013): easy to search and to hand to a log
# system later. Messages never contain health data, credentials or tokens.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "config.logformat.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        # Avoid logging full SQL (could contain data) even at DEBUG.
        "django.db.backends": {"level": "WARNING"},
    },
}
