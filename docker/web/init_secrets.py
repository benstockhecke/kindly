"""
Create the development secrets once, inside the Docker volume "secrets".

The secrets never leave kindly-dev: they are not in the repository and not on
the workstation. Each consumer gets its own subdirectory, mounted on its own, so a
container only sees the secrets it needs (least privilege, ADR-0004/0006):

  db/       PostgreSQL (uid 999): passwords to create the roles with
  migrate/  migrations: password of the owner role
  web/      web process: its DB password, Django key, MFA key, the key for
            diary notes and the *public* key for source credentials
  worker/   import worker: its DB password, the key for diary notes and
            the *private* key for source credentials
  test/     test runner: owner DB password plus its own throw-away keys

Existing files are never overwritten, so restarts keep the same secrets.
"""

import base64
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

ROOT = Path("/run/kindly-secrets")
POSTGRES_UID = 999
APP_UID = 10001


def write(path: Path, value: str, uid: int) -> None:
    path.parent.mkdir(mode=0o755, exist_ok=True)
    if path.exists():
        return
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    with os.fdopen(fd, "w") as f:
        f.write(value)
    os.chown(path, uid, uid)
    print(f"created {path.relative_to(ROOT)}")


def shared(name: str, factory) -> str:
    """A value needed in several directories: reuse it if it already exists."""
    for path in ROOT.glob(f"*/{name}"):
        return path.read_text()
    return factory()


def password() -> str:
    return secrets.token_urlsafe(32)


def key_pair() -> tuple[str, str]:
    private = X25519PrivateKey.generate()
    private_pem = private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return private_pem, public_pem


owner_pw = shared("owner_password", password)
web_pw = shared("web_password", password)
worker_pw = shared("worker_password", password)

write(ROOT / "db" / "postgres_password", password(), POSTGRES_UID)
write(ROOT / "db" / "owner_password", owner_pw, POSTGRES_UID)
write(ROOT / "db" / "web_password", web_pw, POSTGRES_UID)
write(ROOT / "db" / "worker_password", worker_pw, POSTGRES_UID)

write(ROOT / "migrate" / "db_password", owner_pw, APP_UID)

write(ROOT / "web" / "db_password", web_pw, APP_UID)
write(ROOT / "web" / "django_secret_key", secrets.token_urlsafe(50), APP_UID)
write(ROOT / "web" / "mfa_encryption_key", Fernet.generate_key().decode(), APP_UID)
write(ROOT / "worker" / "db_password", worker_pw, APP_UID)
# Diary notes (ADR-0041): web shows them to the person, the worker will serve
# a future assistant; both need the same key.
note_key = shared("note_key", lambda: base64.urlsafe_b64encode(os.urandom(32)).decode())
write(ROOT / "web" / "note_key", note_key, APP_UID)
write(ROOT / "worker" / "note_key", note_key, APP_UID)
# Keyed hash of the account ids at the sources (ADR-0008 stage 2, DA-24): only the worker forms it.
write(ROOT / "worker" / "account_id_key", base64.urlsafe_b64encode(os.urandom(32)).decode(), APP_UID)
if not (ROOT / "worker" / "credential_private_keys").exists():
    private_pem, public_pem = key_pair()
    write(ROOT / "worker" / "credential_private_keys", private_pem, APP_UID)
    write(ROOT / "web" / "credential_public_key", public_pem, APP_UID)

# The tests get their own keys, never the ones of the running development stack.
write(ROOT / "test" / "db_password", owner_pw, APP_UID)
write(ROOT / "test" / "django_secret_key", secrets.token_urlsafe(50), APP_UID)
write(ROOT / "test" / "mfa_encryption_key", Fernet.generate_key().decode(), APP_UID)
write(ROOT / "test" / "note_key", base64.urlsafe_b64encode(os.urandom(32)).decode(), APP_UID)
write(ROOT / "test" / "account_id_key", base64.urlsafe_b64encode(os.urandom(32)).decode(), APP_UID)
if not (ROOT / "test" / "credential_private_keys").exists():
    private_pem, public_pem = key_pair()
    write(ROOT / "test" / "credential_private_keys", private_pem, APP_UID)
    write(ROOT / "test" / "credential_public_key", public_pem, APP_UID)
