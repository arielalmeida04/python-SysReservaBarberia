from datetime import date, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.franja_horaria import FranjaHoraria
from app.models.tipos import ESTADOS_ACTIVOS, EstadoTurno
from app.models.turno import Turno
from app.models.usuario import Usuario


def crear(
    sesion: Session,
    *,
    usuario_id: int,
    franja_horaria_id: int,
    fecha: date,
    estado: EstadoTurno,
    codigo_verificacion_hash: str | None,
    vence_en: datetime,
    ultimo_envio_codigo_en: datetime | None,
    detalle: str | None,
) -> Turno:
    turno = Turno(
        usuario_id=usuario_id,
        franja_horaria_id=franja_horaria_id,
        fecha=fecha,
        estado=estado,
        codigo_verificacion_hash=codigo_verificacion_hash,
        vence_en=vence_en,
        ultimo_envio_codigo_en=ultimo_envio_codigo_en,
        detalle=detalle,
    )
    sesion.add(turno)
    sesion.flush()
    return turno


def obtener_por_id(
    sesion: Session, turno_id: int, *, bloquear: bool = False
) -> Turno | None:
    consulta = select(Turno).where(Turno.id == turno_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return sesion.scalar(consulta)


def obtener_con_franja(
    sesion: Session, turno_id: int, *, bloquear: bool = False
) -> tuple[Turno, FranjaHoraria] | None:
    consulta = (
        select(Turno, FranjaHoraria)
        .join(FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id)
        .where(Turno.id == turno_id)
    )
    if bloquear:
        consulta = consulta.with_for_update(of=Turno)
    fila = sesion.execute(consulta).first()
    return (fila[0], fila[1]) if fila else None


def listar_activos_de_usuario(
    sesion: Session, usuario_id: int
) -> list[tuple[Turno, FranjaHoraria]]:
    consulta = (
        select(Turno, FranjaHoraria)
        .join(FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id)
        .where(
            Turno.usuario_id == usuario_id,
            Turno.estado.in_(ESTADOS_ACTIVOS),
        )
    )
    return [(fila[0], fila[1]) for fila in sesion.execute(consulta).all()]


def listar_ocupados_de_fecha(
    sesion: Session, fecha: date
) -> list[tuple[Turno, FranjaHoraria]]:
    consulta = (
        select(Turno, FranjaHoraria)
        .join(FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id)
        .where(
            Turno.fecha == fecha,
            Turno.estado.in_(ESTADOS_ACTIVOS),
        )
    )
    return [(fila[0], fila[1]) for fila in sesion.execute(consulta).all()]


def listar_de_usuario(
    sesion: Session, usuario_id: int
) -> list[tuple[Turno, FranjaHoraria]]:
    consulta = (
        select(Turno, FranjaHoraria)
        .join(FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id)
        .where(Turno.usuario_id == usuario_id)
        .order_by(Turno.fecha, FranjaHoraria.hora)
    )
    return [(fila[0], fila[1]) for fila in sesion.execute(consulta).all()]


def listar_de_fecha(
    sesion: Session, fecha: date
) -> list[tuple[Turno, FranjaHoraria, Usuario]]:
    consulta = (
        select(Turno, FranjaHoraria, Usuario)
        .join(FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id)
        .join(Usuario, Turno.usuario_id == Usuario.id)
        .where(Turno.fecha == fecha)
        .order_by(FranjaHoraria.hora)
    )
    return [(fila[0], fila[1], fila[2]) for fila in sesion.execute(consulta).all()]


def marcar_vencidos_de_franja(
    sesion: Session, fecha: date, franja_horaria_id: int, ahora: datetime
) -> int:
    """Marca como vencidos los pendientes expirados de un horario concreto."""
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.fecha == fecha,
            Turno.franja_horaria_id == franja_horaria_id,
            Turno.estado == EstadoTurno.pendiente,
            Turno.vence_en <= ahora,
        )
        .values(
            estado=EstadoTurno.vencido,
            codigo_verificacion_hash=None,
        )
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount


def incrementar_intentos(sesion: Session, turno_id: int) -> int | None:
    """Incrementa los intentos de forma atómica si el turno sigue pendiente."""
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.id == turno_id,
            Turno.estado == EstadoTurno.pendiente,
        )
        .values(intentos_codigo=Turno.intentos_codigo + 1)
        .execution_options(synchronize_session=False)
    )
    if resultado.rowcount != 1:
        return None
    return sesion.scalar(select(Turno.intentos_codigo).where(Turno.id == turno_id))


def confirmar_atomico(
    sesion: Session,
    turno_id: int,
    hash_esperado: str,
    ahora: datetime,
) -> bool:
    """Confirma solo si el turno sigue pendiente, vigente y con el mismo código."""
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.id == turno_id,
            Turno.estado == EstadoTurno.pendiente,
            Turno.vence_en > ahora,
            Turno.codigo_verificacion_hash == hash_esperado,
        )
        .values(
            estado=EstadoTurno.confirmado,
            codigo_verificacion_hash=None,
        )
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount == 1


def cambiar_estado_si_actual(
    sesion: Session,
    turno_id: int,
    estado_actual: EstadoTurno,
    nuevo_estado: EstadoTurno,
    *,
    limpiar_codigo: bool = False,
) -> bool:
    valores = {"estado": nuevo_estado}
    if limpiar_codigo:
        valores["codigo_verificacion_hash"] = None
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.id == turno_id,
            Turno.estado == estado_actual,
        )
        .values(**valores)
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount == 1


def cancelar_si_activo(sesion: Session, turno_id: int) -> bool:
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.id == turno_id,
            Turno.estado.in_(ESTADOS_ACTIVOS),
        )
        .values(
            estado=EstadoTurno.cancelado,
            codigo_verificacion_hash=None,
        )
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount == 1


def rechazar_cancelacion_si_corresponde(sesion: Session, turno_id: int) -> bool:
    resultado = sesion.execute(
        update(Turno)
        .where(
            Turno.id == turno_id,
            Turno.estado == EstadoTurno.cancelacion_solicitada,
        )
        .values(estado=EstadoTurno.confirmado)
        .execution_options(synchronize_session=False)
    )
    return resultado.rowcount == 1
