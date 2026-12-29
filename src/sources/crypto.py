"""
Encryption of source credentials (ADR-0006).

HPKE (RFC 9180) with X25519, HKDF-SHA256 and ChaCha20-Poly1305 from the
``cryptography`` package: anyone with the *public* key can encrypt, only the
holder of the *private* key can decrypt. The web process has only the public
key, the worker has the private key(s).

The ``info`` value binds each ciphertext to its subject (pseudonym), connection and key,
so a ciphertext copied into another row (or another person's row) does not
decrypt.
"""

import hashlib
import json
from functools import cache

from cryptography.hazmat.primitives import hpke, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from django.conf import settings

SUITE = hpke.Suite(hpke.KEM.X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.CHACHA20_POLY1305)
CONTEXT = b"kindly/source-credential/v1"
PEM_END = "-----END PRIVATE KEY-----"


class CredentialKeyError(Exception):
    """No key available to decrypt (e.g. called in the web process)."""


def key_id(public_key: X25519PublicKey) -> str:
    raw = public_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return hashlib.sha256(raw).hexdigest()[:32]


def _info(subject_id, connection_id: int, kid: str) -> bytes:
    return b"|".join([CONTEXT, str(subject_id).encode(), str(connection_id).encode(), kid.encode()])


@cache
def _private_keys(pem_text: str) -> dict[str, X25519PrivateKey]:
    keys = {}
    for block in pem_text.split(PEM_END):
        if block.strip():
            key = serialization.load_pem_private_key((block + PEM_END).encode(), password=None)
            if not isinstance(key, X25519PrivateKey):
                raise CredentialKeyError("credential keys must be X25519 keys")
            keys[key_id(key.public_key())] = key
    return keys


@cache
def _load_public_key(pem_text: str) -> X25519PublicKey:
    key = serialization.load_pem_public_key(pem_text.encode())
    if not isinstance(key, X25519PublicKey):
        raise CredentialKeyError("credential key must be an X25519 key")
    return key


def _public_key() -> X25519PublicKey:
    if settings.KINDLY_CREDENTIAL_PUBLIC_KEY:
        return _load_public_key(settings.KINDLY_CREDENTIAL_PUBLIC_KEY)
    if settings.KINDLY_CREDENTIAL_PRIVATE_KEYS:
        # The worker (refreshed OAuth tokens): encrypt for its newest key,
        # which is the first one in the file.
        first = next(iter(_private_keys(settings.KINDLY_CREDENTIAL_PRIVATE_KEYS).values()))
        return first.public_key()
    raise CredentialKeyError("no credential key configured")


def encrypt(secret: dict, *, subject_id, connection_id: int) -> tuple[str, bytes]:
    """Encrypt a credential (e.g. ``{"api_key": ...}``); returns (key_id, ciphertext)."""
    public = _public_key()
    kid = key_id(public)
    plaintext = json.dumps(secret, separators=(",", ":")).encode()
    return kid, SUITE.encrypt(plaintext, public, _info(subject_id, connection_id, kid))


def decrypt(ciphertext: bytes, *, kid: str, subject_id, connection_id: int) -> dict:
    """Decrypt a credential. Only possible where the private key is available."""
    if not settings.KINDLY_CREDENTIAL_PRIVATE_KEYS:
        raise CredentialKeyError("this process cannot decrypt credentials")
    private = _private_keys(settings.KINDLY_CREDENTIAL_PRIVATE_KEYS).get(kid)
    if private is None:
        raise CredentialKeyError("unknown credential key")
    plaintext = SUITE.decrypt(bytes(ciphertext), private, _info(subject_id, connection_id, kid))
    return json.loads(plaintext)


# --- Files (ADR-0011) --------------------------------------------------------------
#
# Envelope encryption: each blob gets a random 256-bit data key. The chunks are
# encrypted with ChaCha20-Poly1305 under that key; the data key is encrypted
# with HPKE for the worker, bound to subject and blob. The associated data of
# every chunk names blob, position and whether it is the last one, so chunks
# cannot be swapped, reordered or cut off without the worker noticing.

FILE_CONTEXT = b"kindly/file-key/v1"
CHUNK_CONTEXT = b"kindly/file-chunk/v1"


def _file_info(subject_id, blob_id: int, kid: str) -> bytes:
    return b"|".join([FILE_CONTEXT, str(subject_id).encode(), str(blob_id).encode(), kid.encode()])


def new_file_key(*, subject_id, blob_id: int) -> tuple[bytes, str, bytes]:
    """A fresh data key; returns (key, key_id, wrapped key for the worker)."""
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

    key = ChaCha20Poly1305.generate_key()
    public = _public_key()
    kid = key_id(public)
    return key, kid, SUITE.encrypt(key, public, _file_info(subject_id, blob_id, kid))


def unwrap_file_key(wrapped: bytes, *, kid: str, subject_id, blob_id: int) -> bytes:
    if not settings.KINDLY_CREDENTIAL_PRIVATE_KEYS:
        raise CredentialKeyError("this process cannot decrypt files")
    private = _private_keys(settings.KINDLY_CREDENTIAL_PRIVATE_KEYS).get(kid)
    if private is None:
        raise CredentialKeyError("unknown credential key")
    return SUITE.decrypt(bytes(wrapped), private, _file_info(subject_id, blob_id, kid))


def _chunk_aad(blob_id: int, seq: int, final: bool) -> bytes:
    return b"|".join([CHUNK_CONTEXT, str(blob_id).encode(), str(seq).encode(), b"final" if final else b"more"])


def _nonce(seq: int) -> bytes:
    return seq.to_bytes(12, "big")  # one key per blob, so the position is a unique nonce


def encrypt_chunk(key: bytes, data: bytes, *, blob_id: int, seq: int, final: bool) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

    return ChaCha20Poly1305(key).encrypt(_nonce(seq), data, _chunk_aad(blob_id, seq, final))


def decrypt_chunk(key: bytes, ciphertext: bytes, *, blob_id: int, seq: int, final: bool) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

    return ChaCha20Poly1305(key).decrypt(_nonce(seq), bytes(ciphertext), _chunk_aad(blob_id, seq, final))


ACCOUNT_CONTEXT = b"kindly/source-account/v1"
NOT_ACCOUNTS = {"weather", "kachelmann"}


def account_hmac(source: str, external_id: str) -> str:
    """The account at a source as a keyed hash (ADR-0008 stage 2, DA-24): the
    same account gives the same value, but without the worker's key nobody can
    tell from the data database which account at Garmin or FDDB it was."""
    import hashlib
    import hmac

    if source in NOT_ACCOUNTS:
        return str(external_id)  # a place or a weather station, not a person's account at a provider
    if not settings.KINDLY_ACCOUNT_ID_KEY:
        raise CredentialKeyError("this process has no key for account ids")
    message = b"|".join([ACCOUNT_CONTEXT, source.encode(), str(external_id).encode()])
    return hmac.new(settings.KINDLY_ACCOUNT_ID_KEY.encode(), message, hashlib.sha256).hexdigest()


def is_account_hmac(value: str) -> bool:
    import re

    return bool(re.fullmatch(r"[0-9a-f]{64}", value or ""))
