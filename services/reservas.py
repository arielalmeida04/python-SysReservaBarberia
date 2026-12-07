from datetime import date, datetime

from sqlalchemy.exc import IntegrityError

from model.franja_horaria import FranjaHoraria
from model.tipos import EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from model.cliente import Cliente
from model.rol import PERMISO_GESTIONAR_TURNOS
from repositories.franjas import FranjaRepository
from repositories.transacciones import transaccion
from repositories.tipos_cortes import TipoCorteRepository
from repositories.turnos import TurnoRepository
from repositories.usuarios import UsuarioRepository
from repositories.clientes import ClienteRepository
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
        clientes: ClienteRepository,
    ):
        self.turnos = turnos
        self.franjas = franjas
        self.tipos_cortes = tipos_cortes
        self.usuarios = usuarios
        self.correo = correo
        self.clientes = clientes

    def crear_publica(
        self, *, contacto: dict[str, str], referencia_hash: str,
        solicitud_hash: str, fecha: date, franja_horaria_id: int, tipo_corte_id: int,
    ) -> tuple[Turno, bool]:
        return self._crear_turno(
            None, contacto=contacto, referencia_hash=referencia_hash,
            solicitud_hash=solicitud_hash, fecha=fecha,
            franja_horaria_id=franja_horaria_id, tipo_corte_id=tipo_corte_id,
        )

    def crear_presencial_cliente(
        self, actor: Usuario, cliente: Cliente, *, fecha: date,
        franja_horaria_id: int, tipo_corte_id: int, detalle: str | None = None,
    ) -> Turno:
        AutenticacionService.exigir_permiso(actor, PERMISO_GESTIONAR_TURNOS)
        cuenta = self.usuarios.obtener_por_email(cliente.email)
        usuario = self.usuarios.obtener_cliente_por_id(cuenta.id) if cuenta else None
        turno, _ = self._crear_turno(
            usuario, cliente=cliente, fecha=fecha, franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id, detalle=detalle, confirmado=True,
        )
        return turno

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
        usuario: Usuario | None,
        *,
        fecha: date,
        franja_horaria_id: int,
        tipo_corte_id: int,
        detalle: str | None = None,
        ahora: datetime | None = None,
        confirmado: bool = False,
        cliente: Cliente | None = None,
        contacto: dict[str, str] | None = None,
        referencia_hash: str | None = None,
        solicitud_hash: str | None = None,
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
                if usuario is not None:
                    if self.usuarios.bloquear_por_id(usuario.id) is None:
                        raise ErrorApi(401, "no_autenticado", "La sesión ya no es válida.")
                    cliente = self.clientes.obtener_o_crear(
                        email=usuario.email, nombre=f"{usuario.nombre} {usuario.apellido}".strip(),
                        celular=usuario.celular,
                    )
                elif cliente is not None:
                    cliente = self.clientes.obtener_por_id(cliente.id, bloquear=True)
                elif contacto is not None:
                    cliente = self.clientes.obtener_o_crear(**contacto)
                if cliente is None:
                    raise ErrorApi(404, "cliente_no_encontrado", "El cliente no existe.")

                # El bloqueo de Cliente une el cupo público, privado y presencial.
                # También serializa reintentos de una solicitud del mismo correo.
                if referencia_hash is not None:
                    existente = self.turnos.obtener_por_referencia(referencia_hash)
                    if existente is not None:
                        if existente.solicitud_hash != solicitud_hash:
                            raise ErrorApi(409, "referencia_utilizada", "La referencia ya corresponde a otra solicitud.")
                        if existente.vence_en <= ahora:
                            raise ErrorApi(410, "referencia_vencida", "La referencia de reserva venció.")
                        return existente, existente.correo_enviado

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

                activos = self.turnos.listar_activos_de_cliente(cliente.id)
                cantidad_activos = sum(
                    1
                    for turno_activo, franja_activa in activos
                    if self._es_activo_futuro(turno_activo, franja_activa, ahora)
                )
                if cantidad_activos >= MAX_TURNOS_ACTIVOS:
                    raise ErrorApi(
                        409,
                        "limite_turnos",
                        "No es posible reservar otro turno con estos datos en este momento."
                        if contacto else "Ya tenés 2 turnos activos futuros. Cancelá uno para reservar otro.",
                    )

                # Libera el horario de un pendiente vencido antes de insertar.
                self.turnos.marcar_vencidos_de_franja(fecha, franja.id, ahora)

                codigo = None if confirmado else generar_codigo()
                # En un confirmado el plazo no se usa; se conserva el inicio
                # por compatibilidad con la columna obligatoria existente.
                vence_en = inicio if confirmado else min(ahora + tiempo.DURACION_CODIGO, inicio)
                turno = self.turnos.crear(
                    usuario_id=usuario.id if usuario is not None else None,
                    cliente_id=cliente.id,
                    referencia_publica_hash=referencia_hash,
                    solicitud_hash=solicitud_hash,
                    nombre_contacto=contacto["nombre"] if contacto else None,
                    celular_contacto=contacto["celular"] if contacto else None,
                    email_contacto=contacto["email"] if contacto else None,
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
            contacto["email"] if contacto else cliente.email,
            codigo, contacto["nombre"] if contacto else cliente.nombre, vence_en
        )
        if referencia_hash is not None:
            with transaccion(self.turnos.sesion):
                self.turnos.guardar_resultado_correo(turno.id, correo_enviado)
        return turno, correo_enviado
