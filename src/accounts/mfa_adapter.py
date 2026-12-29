"""
Encrypt TOTP secrets and recovery-code seeds before allauth stores them.

allauth's default adapter stores these values in plain text. Anyone with a
copy of the database (a backup, a dump) could then generate valid second-factor
codes. Encrypting them with a key that lives outside the database closes that
gap. Fernet (from the ``cryptography`` package) is authenticated symmetric
encryption: tampered ciphertexts are rejected instead of decrypting to garbage.

MultiFernet allows key rotation later: put the new key first; old ciphertexts
remain readable with the older keys.
"""

from functools import cache

from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings


@cache
def _fernet() -> MultiFernet:
    return MultiFernet([Fernet(key) for key in settings.KINDLY_MFA_ENCRYPTION_KEYS])


class MFAAdapter(DefaultMFAAdapter):
    def encrypt(self, text: str) -> str:
        return _fernet().encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text: str) -> str:
        return _fernet().decrypt(encrypted_text.encode()).decode()
