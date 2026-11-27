from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

ZONA_BARBERIA = ZoneInfo("America/Argentina/Cordoba")
DIAS_ATENCION = (2, 3, 4, 5, 6)  # martes a sábado (ISO: lunes=1)
DIAS_MAXIMOS_RESERVA = 30
DURACION_CODIGO = timedelta(minutes=10)


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def fecha_local(instante: datetime) -> date:
    return instante.astimezone(ZONA_BARBERIA).date()


def inicio_turno(fecha: date, hora: time) -> datetime:
    """Instante absoluto (UTC) del inicio de un turno en la zona de la barbería."""
    return datetime.combine(fecha, hora, tzinfo=ZONA_BARBERIA).astimezone(timezone.utc)


def rango_fechas_permitidas(ahora: datetime) -> tuple[date, date]:
    hoy = fecha_local(ahora)
    return hoy, hoy + timedelta(days=DIAS_MAXIMOS_RESERVA)


def formatear_hora(hora: time) -> str:
    return hora.strftime("%H:%M")


def formatear_fecha_hora(instante: datetime) -> str:
    return instante.astimezone(ZONA_BARBERIA).strftime("%d/%m/%Y %H:%M")
