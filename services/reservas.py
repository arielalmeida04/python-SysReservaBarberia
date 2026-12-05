from datetime import date, datetime

from sqlalchemy.exc import IntegrityError

from model.franja_horaria import FranjaHoraria
from model.tipos import EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from model.rol import PERMISO_GESTIONAR_TURNOS
from repositories.franjas import FranjaRepository
from repositories.transacciones import transaccion
from repositories.tipos_cortes import TipoCorteRepository
from repositories.turnos import TurnoRepository
from repositories.usuarios import UsuarioRepository
from services.correo import CorreoService
from services.autenticacion import AutenticacionService
from utils import tiempo
from utils.codigos import generar_codigo, hashear_codigo
from utils.errores import ErrorApi

MAX_TURNOS_ACTIVOS = 2


class ReservaService:
    def __init__(
        self,
        turnos: TurnoRepository,
        franjas: FranjaRepository,
        tipos_cortes: TipoCorteRepository,
        usuarios: UsuarioRepository,
        correo: CorreoService,
    ):
        self.turnos = turnos
        self.franjas = franjas
        self.tipos_cortes = tipos_cortes
        self.usuarios = usuarios
        self.correo = correo

    def _es_activo_futuro(
        self, turno: Turno, franja: FranjaHoraria, ahora: datetime
    ) -> bool:
        if tiempo.inicio_turno(turno.fecha, franja.hora) <= ahora:
            return False
        if turno.estado == EstadoTurno.pendiente:
            return turno.vence_en > ahora
        return turno.estado in (
            EstadoTurno.confirmado,
            EstadoTurno.cancelacion_solicitada,
        )

    def crear_turno(
        self, usuario: Usuario, *, fecha: date, franja_horaria_id: int,
        tipo_corte_id: int, detalle: str | None = None,
        ahora: datetime | None = None,
    ) -> tuple[Turno, bool]:
        return self._crear_turno(
            usuario, fecha=fecha, franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id, detalle=detalle, ahora=ahora,
        )

    def crear_turno_presencial(
        self, actor: Usuario, *, usuario_id: int, fecha: date,
        franja_horaria_id: int, tipo_corte_id: int,
        detalle: str | None = None,
    ) -> Turno:
        AutenticacionService.exigir_permiso(actor, PERMISO_GESTIONAR_TURNOS)
        cliente = self.usuarios.obtener_cliente_por_id(usuario_id)
        if cliente is None:
            raise ErrorApi(404, "cliente_no_encontrado", "El cliente no existe.")
        turno, _ = self._crear_turno(
            cliente, fecha=fecha, franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id, detalle=detalle, confirmado=True,
        )
        return turno

    def _crear_turno(
        self,
        usuario: Usuario,
        *,
        fecha: date,
        franja_horaria_id: int,
        tipo_corte_id: int,
        detalle: str | None = None,
        ahora: datetime | None = None,
        confirmado: bool = False,
    ) -> tuple[Turno, bool]:
        ahora = ahora or tiempo.ahora_utc()
        hoy, limite = tiempo.rango_fechas_permitidas(ahora)
        if fecha < hoy or fecha > limite:
            raise ErrorApi(
                400,
                "fecha_fuera_de_rango",
                f"La fecha debe estar entre {hoy.isoformat()} y {limite.isoformat()}.",
            )
        if fecha.isoweekday() not in tiempo.DIAS_ATENCION:
            raise ErrorApi(
                400,
                "dia_no_habilitado",
                "La barbería no atiende ese día.",
            )

        codigo: str | None = None
        vence_en: datetime | None = None
        turno: Turno | None = None

        try:
            with transaccion(self.turnos.sesion):
                # Serializa las altas del mismo cliente antes de contar su cupo.
                if self.usuarios.bloquear_por_id(usuario.id) is None:
                    raise ErrorApi(
                        401, "no_autenticado", "La sesión ya no es válida."
                    )

                franja = self.franjas.obtener_por_id(
                    franja_horaria_id, bloquear=True
                )
                if franja is None:
                    raise ErrorApi(
                        404, "franja_no_encontrada", "La franja no existe."
                    )
                if franja.dia != fecha.isoweekday():
                    raise ErrorApi(
                        400,
                        "franja_no_corresponde_al_dia",
                        "La franja no corresponde al día de la fecha indicada.",
                    )
                if not franja.habilitada:
                    raise ErrorApi(
                        409,
                        "franja_deshabilitada",
                        "La franja ya no admite nuevas reservas.",
                    )

                if self.tipos_cortes.obtener_por_id(tipo_corte_id) is None:
                    raise ErrorApi(
                        404,
                        "tipo_corte_no_encontrado",
                        "El tipo de corte no existe.",
                    )

                inicio = tiempo.inicio_turno(fecha, franja.hora)
                if inicio <= ahora:
                    raise ErrorApi(
                        400,
                        "horario_pasado",
                        "El horario del turno ya comenzó.",
                    )

                activos = self.turnos.listar_activos_de_usuario(usuario.id)
                cantidad_activos = sum(
                    1
                    for turno_activo, franja_activa in activos
                    if self._es_activo_futuro(turno_activo, franja_activa, ahora)
                )
                if cantidad_activos >= MAX_TURNOS_ACTIVOS:
                    raise ErrorApi(
                        409,
                        "limite_turnos",
                        "Ya tenés 2 turnos activos futuros. "
                        "Cancelá uno para reservar otro.",
                    )

                # Libera el horario de un pendiente vencido antes de insertar.
                self.turnos.marcar_vencidos_de_franja(fecha, franja.id, ahora)

                codigo = None if confirmado else generar_codigo()
                # En un confirmado el plazo no se usa; se conserva el inicio
                # por compatibilidad con la columna obligatoria existente.
                vence_en = inicio if confirmado else min(ahora + tiempo.DURACION_CODIGO, inicio)
                turno = self.turnos.crear(
                    usuario_id=usuario.id,
                    franja_horaria_id=franja.id,
                    tipo_corte_id=tipo_corte_id,
                    fecha=fecha,
                    estado=EstadoTurno.confirmado if confirmado else EstadoTurno.pendiente,
                    codigo_verificacion_hash=hashear_codigo(codigo) if codigo is not None else None,
                    vence_en=vence_en,
                    ultimo_envio_codigo_en=None if confirmado else ahora,
                    detalle=detalle,
                )
        except IntegrityError:
            raise ErrorApi(
                409,
                "horario_ocupado",
                "El horario ya fue ocupado. Actualizá la disponibilidad.",
            )

        if confirmado and turno is not None:
            return turno, False
        if turno is None or codigo is None or vence_en is None:
            raise RuntimeError("No se pudo crear el turno.")
        correo_enviado = self.correo.enviar_codigo_seguro(
            usuario.email, codigo, usuario.nombre, vence_en
        )
        return turno, correo_enviado
