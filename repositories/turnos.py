from datetime import date, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from model.franja_horaria import FranjaHoraria
from model.tipos import ESTADOS_ACTIVOS, EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from model.cliente import Cliente


class TurnoRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def crear(
        self,
        *,
        usuario_id: int | None,
        cliente_id: int,
        franja_horaria_id: int,
        tipo_corte_id: int,
        fecha: date,
        estado: EstadoTurno,
        codigo_verificacion_hash: str | None,
        vence_en: datetime,
        ultimo_envio_codigo_en: datetime | None,
        detalle: str | None,
        referencia_publica_hash: str | None = None,
        solicitud_hash: str | None = None,
        nombre_contacto: str | None = None,
        celular_contacto: str | None = None,
        email_contacto: str | None = None,
    ) -> Turno:
        turno = Turno(
            usuario_id=usuario_id,
            cliente_id=cliente_id,
            referencia_publica_hash=referencia_publica_hash,
            solicitud_hash=solicitud_hash,
            nombre_contacto=nombre_contacto,
            celular_contacto=celular_contacto,
            email_contacto=email_contacto,
            franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id,
            fecha=fecha,
            estado=estado,
            codigo_verificacion_hash=codigo_verificacion_hash,
            vence_en=vence_en,
            ultimo_envio_codigo_en=ultimo_envio_codigo_en,
            detalle=detalle,
        )
        self.sesion.add(turno)
        self.sesion.flush()
        return turno

    def obtener_por_referencia(self, huella: str, *, bloquear: bool = False) -> Turno | None:
        consulta = select(Turno).where(Turno.referencia_publica_hash == huella)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta.execution_options(populate_existing=True))

    def guardar_resultado_correo(self, turno_id: int, enviado: bool) -> None:
        self.sesion.execute(update(Turno).where(Turno.id == turno_id).values(correo_enviado=enviado))

    def listar_activos_de_cliente(self, cliente_id: int) -> list[tuple[Turno, FranjaHoraria]]:
        consulta = select(Turno, FranjaHoraria).join(
            FranjaHoraria, Turno.franja_horaria_id == FranjaHoraria.id
        ).where(Turno.cliente_id == cliente_id, Turno.estado.in_(ESTADOS_ACTIVOS))
        return [(fila[0], fila[1]) for fila in self.sesion.execute(consulta)]

    def obtener_por_id(
        self, turno_id: int, *, bloquear: bool = False
    ) -> Turno | None:
        consulta = select(Turno).where(Turno.id == turno_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def obtener_con_franja(
        self, turno_id: int, *, bloquear: bool = False
    ) -> tuple[Turno, FranjaHoraria] | None:
        consulta = (
            select(Turno, FranjaHoraria)
            .join(
                FranjaHoraria,
                Turno.franja_horaria_id == FranjaHoraria.id,
            )
            .where(Turno.id == turno_id)
        )
        if bloquear:
            consulta = consulta.with_for_update(of=Turno)
        # Una consulta previa de la referencia pública puede haber cargado una
        # versión anterior. Releer tras obtener el bloqueo evita usar un código
        # invalidado por un reenvío concurrente.
        fila = self.sesion.execute(consulta.execution_options(populate_existing=True)).first()
        return (fila[0], fila[1]) if fila else None

    def listar_activos_de_usuario(
        self, usuario_id: int
    ) -> list[tuple[Turno, FranjaHoraria]]:
        consulta = (
            select(Turno, FranjaHoraria)
            .join(
                FranjaHoraria,
                Turno.franja_horaria_id == FranjaHoraria.id,
            )
            .where(
                Turno.usuario_id == usuario_id,
                Turno.estado.in_(ESTADOS_ACTIVOS),
            )
        )
        return [(fila[0], fila[1]) for fila in self.sesion.execute(consulta).all()]

    def listar_ocupados_de_fecha(
        self, fecha: date
    ) -> list[tuple[Turno, FranjaHoraria]]:
        consulta = (
            select(Turno, FranjaHoraria)
            .join(
                FranjaHoraria,
                Turno.franja_horaria_id == FranjaHoraria.id,
            )
            .where(
                Turno.fecha == fecha,
                Turno.estado.in_(ESTADOS_ACTIVOS),
            )
        )
        return [(fila[0], fila[1]) for fila in self.sesion.execute(consulta).all()]

    def listar_de_usuario(
        self, usuario_id: int
    ) -> list[tuple[Turno, FranjaHoraria]]:
        consulta = (
            select(Turno, FranjaHoraria)
            .join(
                FranjaHoraria,
                Turno.franja_horaria_id == FranjaHoraria.id,
            )
            .where(Turno.usuario_id == usuario_id)
            .order_by(Turno.fecha, FranjaHoraria.hora)
        )
        return [(fila[0], fila[1]) for fila in self.sesion.execute(consulta).all()]

    def listar_de_fecha(
        self, fecha: date
    ) -> list[tuple[Turno, FranjaHoraria, Usuario | Cliente]]:
        consulta = (
            select(Turno, FranjaHoraria, Usuario, Cliente)
            .join(
                FranjaHoraria,
                Turno.franja_horaria_id == FranjaHoraria.id,
            )
            .outerjoin(Usuario, Turno.usuario_id == Usuario.id)
            .join(Cliente, Turno.cliente_id == Cliente.id)
            .where(Turno.fecha == fecha)
            .order_by(FranjaHoraria.hora)
        )
        return [
            (fila[0], fila[1], fila[2] if fila[2] is not None else fila[3])
            for fila in self.sesion.execute(consulta).all()
        ]

    def marcar_vencidos_de_franja(
        self, fecha: date, franja_horaria_id: int, ahora: datetime
    ) -> int:
        """Marca como vencidos los pendientes expirados de un horario concreto."""
        resultado = self.sesion.execute(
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

    def incrementar_intentos(self, turno_id: int) -> int | None:
        """Incrementa los intentos de forma atómica si el turno sigue pendiente."""
        resultado = self.sesion.execute(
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
        return self.sesion.scalar(
            select(Turno.intentos_codigo).where(Turno.id == turno_id)
        )

    def confirmar_atomico(
        self,
        turno_id: int,
        hash_esperado: str,
        ahora: datetime,
    ) -> bool:
        """Confirma solo si el turno sigue pendiente, vigente y con el mismo código."""
        resultado = self.sesion.execute(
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
        self,
        turno_id: int,
        estado_actual: EstadoTurno,
        nuevo_estado: EstadoTurno,
        *,
        limpiar_codigo: bool = False,
    ) -> bool:
        valores = {"estado": nuevo_estado}
        if limpiar_codigo:
            valores["codigo_verificacion_hash"] = None
        resultado = self.sesion.execute(
            update(Turno)
            .where(
                Turno.id == turno_id,
                Turno.estado == estado_actual,
            )
            .values(**valores)
            .execution_options(synchronize_session=False)
        )
        return resultado.rowcount == 1

    def cancelar_si_activo(self, turno_id: int) -> bool:
        resultado = self.sesion.execute(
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

    def rechazar_cancelacion_si_corresponde(self, turno_id: int) -> bool:
        resultado = self.sesion.execute(
            update(Turno)
            .where(
                Turno.id == turno_id,
                Turno.estado == EstadoTurno.cancelacion_solicitada,
            )
            .values(estado=EstadoTurno.confirmado)
            .execution_options(synchronize_session=False)
        )
        return resultado.rowcount == 1
