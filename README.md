# Sistema de reservas para barbería

Backend en **Python + FastAPI + Uvicorn** para registro, login, disponibilidad,
reserva, confirmación por correo y cancelación de turnos. El dueño administra
la agenda y las franjas horarias.

Por ahora se usa **SQLite** en un archivo local. El código está preparado para
migrar a PostgreSQL cambiando `URL_BASE_DATOS` y corriendo las migraciones.

## Requisitos

- Python 3.13
- Las dependencias de `requirements.txt` / `requirements-dev.txt`

## Puesta en marcha

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Revisar/ajustar .env (ya hay uno de desarrollo)
cp .env.example .env   # solo si no existe .env

alembic upgrade head
python -m app.scripts.inicializar

uvicorn app.main:app --reload
```

La documentación interactiva queda en `http://127.0.0.1:8000/docs`.

`python -m app.scripts.inicializar` es idempotente:

- crea las **70 franjas** (martes a sábado, 09:30–12:30 y 16:30–19:30);
- crea o actualiza el **administrador** con `ADMIN_EMAIL` y `ADMIN_CONTRASENA`
  del entorno. El registro público nunca crea administradores.

## Configuración (`.env`)

| Variable | Descripción |
| --- | --- |
| `URL_BASE_DATOS` | URL de SQLAlchemy. Por defecto `sqlite:///./barberia.db`. |
| `SECRETO_JWT` | Secreto para firmar los tokens (mínimo 32 bytes recomendado). |
| `ALGORITMO_JWT` | `HS256` por defecto. |
| `MINUTOS_TOKEN_ACCESO` | Duración del token; por defecto 30 minutos. |
| `PEPPER_CODIGO` | Secreto con el que se calcula el HMAC de los códigos. |
| `SMTP_HOST`, `SMTP_PUERTO`, `SMTP_USUARIO`, `SMTP_CONTRASENA` | Servidor de correo. |
| `SMTP_REMITENTE` | Remitente de los correos. |
| `SMTP_TLS`, `SMTP_SSL` | Seguridad de la conexión SMTP. |
| `NOMBRE_BARBERIA` | Nombre que aparece en el correo. |
| `ADMIN_EMAIL`, `ADMIN_CONTRASENA` | Credenciales del administrador a provisionar. |
| `ADMIN_NOMBRE`, `ADMIN_APELLIDO`, `ADMIN_CELULAR` | Datos del administrador. |

El `.env` incluido es de desarrollo: **cambiá los secretos y la contraseña del
administrador antes de desplegar**.

### Correo

Si `SMTP_HOST` está vacío o el envío falla, la reserva se crea igual y la API
devuelve `correo_enviado: false`. El código nunca se registra en logs ni se
expone por la API. Para probar localmente podés usar MailHog o cualquier SMTP
de desarrollo configurando las variables `SMTP_*`.

## API

Todas las rutas salvo registro, login y `/salud` requieren
`Authorization: Bearer <token>`. Las rutas de administración además exigen rol
`admin` (se consulta el rol vigente en la base en cada request).

| Método y ruta | Acceso | Descripción |
| --- | --- | --- |
| `POST /auth/registro` | Público | Crea un cliente. No acepta `rol`. |
| `POST /auth/login` | Público | Devuelve `access_token` (30 min). |
| `GET /disponibilidad?fecha=YYYY-MM-DD` | Cliente | Franjas libres del día. |
| `GET /mis-turnos` | Cliente | Turnos propios en `proximos` e `historial`. |
| `POST /turnos` | Cliente | Crea una reserva pendiente y envía el código. |
| `POST /turnos/{id}/confirmar` | Cliente | Confirma con el código de 6 dígitos. |
| `POST /turnos/{id}/reenviar-codigo` | Cliente | Reenvía; máximo 1 vez por minuto. |
| `POST /turnos/{id}/solicitar-cancelacion` | Cliente | Pasa a `cancelacion_solicitada`. |
| `GET /admin/turnos?fecha=YYYY-MM-DD` | Admin | Agenda completa de la fecha. |
| `POST /admin/turnos/{id}/cancelar` | Admin | Cancela o acepta una solicitud. |
| `POST /admin/turnos/{id}/rechazar-cancelacion` | Admin | Vuelve a `confirmado`. |
| `GET /admin/franjas` | Admin | Lista las 70 franjas (apoyo a la gestión). |
| `PATCH /admin/franjas/{id}` | Admin | Recibe `habilitada`; afecta nuevas reservas. |
| `GET /salud` | Público | Estado del servicio. |

Formatos: fechas `YYYY-MM-DD`, horas `HH:MM` y fecha-hora ISO 8601 con zona
para `vence_en`. Un turno ajeno responde `404` igual que uno inexistente.

### Errores

```json
{
  "detail": {
    "codigo": "horario_ocupado",
    "mensaje": "El horario ya fue ocupado. Actualizá la disponibilidad."
  }
}
```

Códigos principales:

- `401 no_autenticado` / `token_invalido`
- `403 sin_permiso`
- `404 turno_no_encontrado` / `franja_no_encontrada`
- `409 horario_ocupado` / `limite_turnos` / `franja_deshabilitada` /
  `estado_invalido` / `turno_iniciado` / `plazo_vencido` / `codigo_agotado`
- `400 codigo_invalido` (incluye `intentos_restantes`) /
  `fecha_fuera_de_rango` / `dia_no_habilitado` /
  `franja_no_corresponde_al_dia` / `horario_pasado`
- `429 reenvio_reciente` (incluye `segundos_restantes`)

Ante `409 horario_ocupado`, el frontend debe refrescar la disponibilidad.

## Reglas de negocio

- Zona horaria de la barbería: `America/Argentina/Cordoba`. Los instantes se
  guardan en UTC y se comparan como instantes absolutos.
- Se puede reservar desde hoy hasta 30 días corridos después, inclusive.
- Solo martes a sábado, franjas de 30 minutos; no se ofrecen horarios pasados.
- El campo `dia` de una franja usa ISO: 1 = lunes, 7 = domingo. La barbería
  atiende los días 2 a 6.
- Hasta 2 turnos activos futuros por cliente. No cuentan los ya iniciados,
  cancelados ni pendientes vencidos.
- La reserva nace `pendiente`; el plazo es el menor entre 10 minutos y el
  inicio del turno.
- El código es de un solo uso, se guarda como HMAC-SHA256 con `PEPPER_CODIGO`
  y se invalida al confirmar o reenviar. Al quinto intento fallido el turno
  pasa a `vencido`.
- La confirmación y el reenvío validan titularidad, estado y plazo en el
  backend. El reenvío no altera el plazo ni el contador de intentos.
- Una solicitud de cancelación **no libera el cupo**; aceptarla sí. Rechazarla
  mantiene la reserva.
- Los turnos son historial: `confirmado` no significa atendido. Próximos e
  historial se separan por el inicio del turno. Un pendiente vencido se
  muestra como `vencido` sin esperar una tarea programada.
- Cambiar la plantilla semanal no mueve turnos existentes.
- El índice único parcial sobre `(fecha, franja_horaria_id)` para estados
  activos es la defensa final contra duplicados (funciona en SQLite y en
  PostgreSQL).

## Pruebas

```bash
source .venv/bin/activate
pytest -q
```

Las pruebas usan SQLite temporal, reloj simulado y un correo simulado. Son 68
pruebas que cubren autenticación, roles, disponibilidad, reserva, límites,
vencimientos, códigos, reenvíos, cancelaciones, agenda y franjas.

Las pruebas de **concurrencia real** (dos clientes a la vez, bloqueo de fila)
quedan pendientes para cuando se migre a PostgreSQL, como indica `AGENTS.md`.

## Estructura

```text
app/
  models/         # entidades, restricciones e índice único parcial
  repositories/   # consultas, persistencia y transacciones
  services/       # reglas de negocio y coordinación con el correo
  controllers/    # routers y respuestas HTTP
  schemas/        # entrada/salida Pydantic
  security/       # Argon2, JWT, dependencias y HMAC de códigos
  scripts/        # inicialización de franjas y administrador
alembic/          # migraciones
tests/            # pruebas con pytest
```

## Pendiente / decisiones a coordinar con el frontend

- `GET /disponibilidad` requiere sesión. Si el frontend necesita mostrarla
  antes del login, hay que acordar hacerla pública.
- No hay CORS configurado; si el frontend corre en otro origen, hay que
  acordar los orígenes permitidos.
- La migración a PostgreSQL (URL, `timestamptz`, bloqueo de filas y pruebas de
  concurrencia) se hace cuando el desarrollador lo indique.
