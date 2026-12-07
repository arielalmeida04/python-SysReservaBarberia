export type Tema = 'crema' | 'blanco' | 'negro';
export type Pantalla = 'reservar' | 'mis-turnos' | 'agenda' | 'presencial' | 'clientes'
  | 'usuarios' | 'roles' | 'permisos' | 'franjas' | 'servicios';
export interface Referencia { id: number; nombre: string }
export interface RegistroEntrada {
  nombre: string; apellido: string; celular: string; email: string; contrasena: string;
}
export interface Usuario extends Omit<RegistroEntrada, 'contrasena'> {
  id: number; roles: Referencia[]; creado_en?: string;
}
export interface ContactoEntrada { nombre: string; celular: string; email: string }
export interface Cliente extends ContactoEntrada { id: number; creado_en: string }
export interface ReservaPublicaEntrada extends ReservaEntrada, ContactoEntrada {}
export interface ReservaPublica extends ReservaCreada, ContactoEntrada {
  fecha: string; hora: string; servicio: string; precio: number; reenviar_desde: string | null;
}
// GET /auth/me. No se deducen permisos del JWT ni del storage.
export interface Identidad extends Usuario { es_dueno: boolean; permisos: string[] }
export interface Acceso {
  token: string;
  signal: AbortSignal;
  alVencer: () => void;
}
export type Genero = 'UNISEX' | 'MASCULINO' | 'FEMENINO';
export interface Servicio extends Referencia { precio: number; genero: Genero }
export interface Horario { franja_horaria_id: number; hora: string }
export interface Disponibilidad { fecha: string; franjas: Horario[] }
export type EstadoTurno = 'pendiente' | 'confirmado' | 'cancelacion_solicitada' | 'cancelado' | 'vencido';
export interface ReservaEntrada {
  fecha: string; franja_horaria_id: number; tipo_corte_id: number; detalle?: string;
}
export interface ResultadoTurno { id: number; estado: EstadoTurno }
export interface ReservaCreada extends ResultadoTurno { vence_en: string; correo_enviado: boolean }
export interface Turno extends ResultadoTurno {
  fecha: string; hora: string; tipo_corte_id: number; detalle: string | null; vence_en: string;
}
export interface MisTurnosSalida { proximos: Turno[]; historial: Turno[] }
export interface TurnoAgenda extends Turno { cliente: ContactoEntrada & { id: number | null; cliente_id: number; apellido: string } }
export interface AgendaSalida { fecha: string; turnos: TurnoAgenda[] }
export interface Franja { id: number; dia: number; hora: string; habilitada: boolean }
export interface Permiso extends Referencia { descripcion: string | null }
export interface Rol extends Permiso { permisos: Referencia[] }
export interface FalloApi extends Error { estado?: number; codigo?: string; espera?: number }
