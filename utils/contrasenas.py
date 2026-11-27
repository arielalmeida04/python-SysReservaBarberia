from pwdlib import PasswordHash

_hasheador = PasswordHash.recommended()


def hashear_contrasena(contrasena: str) -> str:
    return _hasheador.hash(contrasena)


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    try:
        return _hasheador.verify(contrasena, hash_guardado)
    except Exception:
        return False
