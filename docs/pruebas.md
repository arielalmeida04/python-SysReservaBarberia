# Pruebas

Por ahora el proyecto **no incluye tests**: se borraron los anteriores y cada
desarrollador escribe los suyos. La carpeta `tests/` está reservada para pytest.

## Instalación

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

## Ejecución

```bash
.venv/bin/pytest -q
```

## Recomendaciones al escribir tests

- Definir las variables de entorno de prueba **antes** de importar `main`,
  porque `utils/configuracion.py` se instancia al importar.
- Usar un archivo SQLite temporal por test (no `StaticPool` en memoria) para
  reproducir el comportamiento real de transacciones.
- Aplicar migraciones con `alembic upgrade head` sobre esa URL y sembrar con
  `repositories.seed.sembrar_todo`.
- Para fijar el reloj, usar el parámetro `ahora` de los métodos de
  `services/turnos.py` y `services/disponibilidad.py`.
- Para tests HTTP, `fastapi.testclient.TestClient` + `httpx` (incluidos en
  `requirements-dev.txt`).
- Agrupar por capa: `tests/api/`, `tests/services/`, `tests/middlewares/`.

## Verificación manual de la estructura

```bash
.venv/bin/python -m compileall -q api model repositories services utils main.py dependencies.py scripts
.venv/bin/alembic check
.venv/bin/alembic downgrade base && .venv/bin/alembic upgrade head
.venv/bin/python -m scripts.inicializar
.venv/bin/python -c "from main import app; print(len(app.openapi()['paths']))"
```

## Concurrencia

Las pruebas reales de concurrencia (dos clientes reservando el mismo horario,
un cliente reservando dos turnos en paralelo) se hacen **después de migrar a
PostgreSQL**, donde existen el bloqueo de fila y `timestamptz`. En SQLite solo
se valida la lógica y el índice único parcial.
