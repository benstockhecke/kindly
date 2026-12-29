"""Credential encryption (ADR-0006, acceptance criteria 3 and 4). Synthetic keys only."""

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from sources import crypto

SECRET = {"api_key": "synthetic-key-0000-not-real"}


def pem(key: X25519PrivateKey) -> str:
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()


def public_pem(key: X25519PrivateKey) -> str:
    return (
        key.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )


def test_round_trip():
    kid, ciphertext = crypto.encrypt(SECRET, subject_id=1, connection_id=2)
    assert crypto.decrypt(ciphertext, kid=kid, subject_id=1, connection_id=2) == SECRET


def test_ciphertext_does_not_contain_plaintext():
    _, ciphertext = crypto.encrypt(SECRET, subject_id=1, connection_id=2)
    assert SECRET["api_key"].encode() not in ciphertext


def test_encryption_is_randomised():
    first = crypto.encrypt(SECRET, subject_id=1, connection_id=2)[1]
    assert first != crypto.encrypt(SECRET, subject_id=1, connection_id=2)[1]


@pytest.mark.parametrize("subject_id, connection_id", [(9, 2), (1, 9)])
def test_ciphertext_is_bound_to_user_and_connection(subject_id, connection_id):
    kid, ciphertext = crypto.encrypt(SECRET, subject_id=1, connection_id=2)
    with pytest.raises(Exception):
        crypto.decrypt(ciphertext, kid=kid, subject_id=subject_id, connection_id=connection_id)


def test_web_process_cannot_decrypt(settings):
    kid, ciphertext = crypto.encrypt(SECRET, subject_id=1, connection_id=2)
    # The web process has the public key only (see compose.yaml / settings).
    settings.KINDLY_CREDENTIAL_PRIVATE_KEYS = ""
    with pytest.raises(crypto.CredentialKeyError):
        crypto.decrypt(ciphertext, kid=kid, subject_id=1, connection_id=2)


def test_web_process_settings_have_no_private_key(monkeypatch):
    from config import settings as config_settings

    monkeypatch.setattr(config_settings, "KINDLY_PROCESS", "web")
    assert config_settings.process_secret("KINDLY_CREDENTIAL_PRIVATE_KEYS", "worker") == ""


def test_key_rotation_keeps_old_credentials_readable(settings):
    old, new = X25519PrivateKey.generate(), X25519PrivateKey.generate()
    settings.KINDLY_CREDENTIAL_PUBLIC_KEY = public_pem(old)
    settings.KINDLY_CREDENTIAL_PRIVATE_KEYS = pem(old)
    old_kid, old_ct = crypto.encrypt(SECRET, subject_id=1, connection_id=2)

    settings.KINDLY_CREDENTIAL_PUBLIC_KEY = public_pem(new)
    settings.KINDLY_CREDENTIAL_PRIVATE_KEYS = pem(new) + pem(old)
    new_kid, new_ct = crypto.encrypt(SECRET, subject_id=1, connection_id=2)

    assert old_kid != new_kid
    assert crypto.decrypt(old_ct, kid=old_kid, subject_id=1, connection_id=2) == SECRET
    assert crypto.decrypt(new_ct, kid=new_kid, subject_id=1, connection_id=2) == SECRET


def test_worker_encrypts_for_its_newest_key(settings):
    newest, older = X25519PrivateKey.generate(), X25519PrivateKey.generate()
    settings.KINDLY_CREDENTIAL_PUBLIC_KEY = ""
    settings.KINDLY_CREDENTIAL_PRIVATE_KEYS = pem(newest) + pem(older)
    kid, _ = crypto.encrypt(SECRET, subject_id=1, connection_id=2)
    assert kid == crypto.key_id(newest.public_key())
