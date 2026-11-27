import bcrypt


def hashear_contrasena(contrasena: str) -> str:
    return bcrypt.hashpw(
        contrasena.encode('utf-8'),
        bcrypt.gensalt()
    ).decode('utf-8')


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    try:
        return bcrypt.checkpw(
            contrasena.encode('utf-8'),
            hash_guardado.encode('utf-8')
        )
    except (ValueError, TypeError, AttributeError):
        return False