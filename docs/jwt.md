# JWT y autenticación

El sistema usa **PyJWT** con HS256. El token de acceso:

- Dura **30 minutos** (`MINUTOS_TOKEN_ACCESO`).
- Lleva el id del usuario en `sub` y el vencimiento en `exp`.
- **No contiene permisos ni roles**: se consultan en la base en cada request.

## Emisión

`POST /auth/login` devuelve `access_token`. El servicio `services/jwt.py`
crea el payload con `iat`, `exp` y `sub`, y lo firma con `SECRETO_JWT`.

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@barberia.local","contrasena":"Admin123456"}'
```

## Validación

`api/middlewares/auth.py` es una dependencia global registrada en `main.py`.
Solo exige token en los endpoints marcados con `@protected` de
`api/middlewares/protected.py`:

```python
@router.get("/mis-turnos")
@protected(permiso="turnos_propios")
def listar_mis_turnos(...):
    ...
```

El flujo es:

1. Leer `Authorization: Bearer <token>`.
2. Verificar firma y `exp` con el reloj de la aplicación.
3. Buscar el usuario vigente en la base.
4. Si el endpoint pide permiso, verificarlo con `AutenticacionService.tiene_permiso(...)`.
5. Guardar el usuario en `request.state.usuario`.

`dependencies.py` expone `UsuarioActualDep` para leer ese usuario en el endpoint.
Un endpoint protegido sin token responde `401`; con token válido pero sin el
permiso requerido responde `403`.

## Respuestas de error

```json
{"detail": {"codigo": "no_autenticado", "mensaje": "Se requiere una sesión válida."}}
{"detail": {"codigo": "token_invalido", "mensaje": "El token no es válido o expiró."}}
{"detail": {"codigo": "sin_permiso", "mensaje": "No tenés permiso para realizar esta operación."}}
```

## Seguridad

- `SECRETO_JWT`, `PEPPER_CODIGO` y las credenciales del admin van en `.env`.
- Nunca responder ni loguear contraseñas, códigos de verificación ni sus hashes.
- Las contraseñas se hashean con **pwdlib + Argon2** (`utils/contrasenas.py`).
- No hay refresh tokens ni recuperación de contraseña (fuera de alcance).
