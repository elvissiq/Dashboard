"""Criptografia da senha do Protheus guardada no banco (Fernet, chave derivada do cookie_secret)."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from . import settings

_fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(("senha-protheus:" + settings.COOKIE_SECRET).encode()).digest()))


def fechar(texto: str) -> str:
    return _fernet.encrypt(texto.encode()).decode()


def abrir(token: str | None) -> str:
    if not token:
        return ""
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken:  # o cookie_secret mudou: pede a senha de novo
        return ""
