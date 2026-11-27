# Roles y permisos

El sistema usa **RBAC completo** con cinco tablas:

| Tabla | Función |
| --- | --- |
| `usuario` | Personas del sistema. No tiene campo `rol`. |
| `rol` | `cliente`, `admin` y cualquier rol adicional que se cree. |
| `permiso` | Capacidad funcional (`gestionar_turnos`, por ejemplo). |
| `usuario_rol` | N:M entre usuarios y roles. |
| `rol_permiso` | N:M entre roles y permisos. |

`model/rol.py` define las constantes `ROL_CLIENTE`, `ROL_ADMIN`,
`PERMISO_TURNOS_PROPIOS`, etc. `services/autenticacion.py` comprueba
los permisos del usuario mediante `AutenticacionService.tiene_permiso(...)`.

## Catálogo sembrado

Permisos por **grupos funcionales**:

- `turnos_propios`: reservar, confirmar, reenviar código, ver turnos propios y
  solicitar cancelación.
- `gestionar_turnos`: agenda, cancelación y resolución de solicitudes.
- `gestionar_franjas`: habilitar o deshabilitar franjas.
- `gestionar_usuarios`: CRUD de usuarios y asignación de roles.
- `gestionar_roles`: CRUD de roles y asignación de permisos.
- `gestionar_permisos`: CRUD del catálogo de permisos.

Roles base:

- `cliente` → `turnos_propios`.
- `admin` → los cinco permisos de gestión.

El sembrado está en `repositories/seed.py` y se ejecuta con
`python -m scripts.inicializar`. Es idempotente: no duplica filas.

## Cómo se verifica

El middleware global (`api/middlewares/auth.py`) lee el permiso que declara
`@protected(permiso=...)` en cada endpoint y lo comprueba contra los roles
vigentes del usuario en la base. El JWT **no contiene permisos**: si se quita
un permiso a un rol, el cambio rige en el próximo request sin necesitar un token
nuevo.

## Endpoints de administración

| Ruta | Permiso |
| --- | --- |
| `GET/POST /usuarios`, `GET/PATCH/DELETE /usuarios/{id}` | `gestionar_usuarios` |
| `POST/DELETE /usuarios/{id}/roles/{rol_id}` | `gestionar_usuarios` |
| `GET/POST /roles`, `GET/PATCH/DELETE /roles/{id}` | `gestionar_roles` |
| `POST/DELETE /roles/{id}/permisos/{permiso_id}` | `gestionar_roles` |
| `GET/POST /permisos`, `GET/PATCH/DELETE /permisos/{id}` | `gestionar_permisos` |
| `GET /admin/turnos`, cancelar y rechazar | `gestionar_turnos` |
| `GET /admin/franjas`, `PATCH /admin/franjas/{id}` | `gestionar_franjas` |

## Reglas

- El registro público (`POST /auth/registro`) siempre asigna el rol `cliente`;
  no acepta roles ni permisos elegidos por el cliente.
- Los roles y permisos base no se pueden renombrar ni eliminar.
- No se puede eliminar un rol con usuarios asignados ni un permiso asignado a
  roles: primero hay que quitar las relaciones.
- Un usuario puede tener varios roles; sus permisos son la unión de los
  permisos de todos sus roles.
- La titularidad de los turnos se valida en `services/reservas.py`,
  `services/verificacion_turnos.py` y `services/cancelacion_turnos.py`;
  `services/consulta_turnos.py` filtra los turnos propios. Un turno ajeno
  responde `404` en las rutas del cliente.

## Ejemplo: rol parcial

```bash
# Crear un rol con un solo permiso
curl -X POST http://127.0.0.1:8000/roles \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' \
  -d '{"nombre":"recepcionista","permisos_ids":[2]}'

# Asignarlo a un usuario
curl -X POST http://127.0.0.1:8000/usuarios/3/roles/3 \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Ese usuario podrá ver la agenda, pero no gestionar franjas: responderá `403`.
