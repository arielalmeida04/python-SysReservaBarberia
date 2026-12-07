import { peticion } from './http';
import { esObjeto } from '../error';
import type { Acceso, Disponibilidad, MisTurnosSalida, ReservaCreada, ReservaEntrada, ResultadoTurno, Servicio, Turno } from '../types';
import type { ReservaPublica, ReservaPublicaEntrada } from '../types';

export function esInstante(valor: unknown): valor is string {
  return typeof valor === 'string' && /(Z|[+-]\d{2}:\d{2})$/.test(valor) && Number.isFinite(Date.parse(valor));
}
export function esResultadoTurno(valor: unknown): valor is ResultadoTurno {
  return esObjeto(valor) && Number.isInteger(valor.id) && typeof valor.estado === 'string'
    && ['pendiente', 'confirmado', 'cancelacion_solicitada', 'cancelado', 'vencido'].includes(valor.estado);
}
export function esTurno(valor: unknown): valor is Turno {
  return esObjeto(valor) && esResultadoTurno(valor) && typeof valor.fecha === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(valor.fecha)
    && typeof valor.hora === 'string' && /^\d{2}:\d{2}$/.test(valor.hora) && Number.isInteger(valor.tipo_corte_id)
    && (valor.detalle === null || typeof valor.detalle === 'string') && esInstante(valor.vence_en);
}

export async function listarServicios(acceso?: Acceso, signal?: AbortSignal) {
  const datos = await peticion<Servicio[]>(acceso ? '/tipos-cortes' : '/publico/servicios', { acceso, signal });
  if (!Array.isArray(datos) || !datos.every(s => s && Number.isInteger(s.id) && typeof s.nombre === 'string' && typeof s.precio === 'number' && s.precio >= 0)) {
    throw new Error('No se pudo interpretar el catálogo de servicios.');
  }
  return datos;
}
export async function consultarDisponibilidad(acceso: Acceso | undefined, fecha: string, personal = false, signal?: AbortSignal) {
  const datos = await peticion<Disponibilidad>(`${!acceso ? '/publico' : personal ? '/admin' : ''}/disponibilidad?fecha=${encodeURIComponent(fecha)}`, { acceso, signal });
  if (datos.fecha !== fecha || !Array.isArray(datos.franjas)
    || !datos.franjas.every(h => h && Number.isInteger(h.franja_horaria_id) && /^\d{2}:\d{2}$/.test(h.hora))) {
    throw new Error('No se pudo interpretar la disponibilidad. Actualizá para volver a consultar.');
  }
  return datos;
}
export async function reservar(acceso: Acceso, datos: ReservaEntrada) {
  const resultado = await peticion<ReservaCreada>('/turnos', { acceso, metodo: 'POST', datos });
  if (!esResultadoTurno(resultado) || resultado.estado !== 'pendiente' || !esInstante(resultado.vence_en) || typeof resultado.correo_enviado !== 'boolean') {
    throw new Error('La respuesta de la reserva es inesperada. Consultá Mis turnos antes de volver a reservar.');
  }
  return resultado;
}
export async function misTurnos(acceso: Acceso, signal?: AbortSignal) {
  const datos = await peticion<MisTurnosSalida>('/mis-turnos', { acceso, signal });
  if (!Array.isArray(datos.proximos) || !datos.proximos.every(esTurno) || !Array.isArray(datos.historial) || !datos.historial.every(esTurno)) {
    throw new Error('No se pudo interpretar la lista de turnos.');
  }
  return datos;
}
export async function confirmarTurno(acceso: Acceso, id: number, codigo: string) {
  const resultado = await peticion<ResultadoTurno>(`/turnos/${id}/confirmar`, { acceso, metodo: 'POST', datos: { codigo } });
  if (!esResultadoTurno(resultado) || resultado.estado !== 'confirmado') throw new Error('Consultá Mis turnos para comprobar el resultado de la confirmación.');
  return resultado;
}
export async function reenviarCodigo(acceso: Acceso, id: number) {
  const resultado = await peticion<{ correo_enviado: boolean; vence_en: string }>(`/turnos/${id}/reenviar-codigo`, { acceso, metodo: 'POST' });
  if (!esInstante(resultado.vence_en) || typeof resultado.correo_enviado !== 'boolean') throw new Error('No se pudo comprobar el envío. Consultá Mis turnos antes de repetir la operación.');
  return resultado;
}
export const solicitarCancelacion = (acceso: Acceso, id: number) =>
  peticion<ResultadoTurno>(`/turnos/${id}/solicitar-cancelacion`, { acceso, metodo: 'POST' });

export function nuevaReferencia(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(32)), n => n.toString(16).padStart(2, '0')).join('');
}
function validarReservaPublica(valor: ReservaPublica): ReservaPublica {
  if (!esResultadoTurno(valor) || !esInstante(valor.vence_en) || typeof valor.correo_enviado !== 'boolean'
    || typeof valor.fecha !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(valor.fecha) || !Number.isFinite(Date.parse(`${valor.fecha}T12:00:00Z`))
    || typeof valor.hora !== 'string' || !/^([01]\d|2[0-3]):[0-5]\d$/.test(valor.hora) || typeof valor.servicio !== 'string'
    || typeof valor.precio !== 'number' || !Number.isFinite(valor.precio) || valor.precio < 0
    || typeof valor.nombre !== 'string' || typeof valor.celular !== 'string' || typeof valor.email !== 'string'
    || (valor.reenviar_desde !== null && !esInstante(valor.reenviar_desde))) {
    throw new Error('No pudimos comprobar el resultado. Consultá el estado de esta solicitud antes de repetirla.');
  }
  return valor;
}
export async function reservarPublico(referencia: string, datos: ReservaPublicaEntrada) {
  return validarReservaPublica(await peticion<ReservaPublica>('/publico/reservas', { referencia, metodo: 'POST', datos }));
}
export async function consultarReservaPublica(referencia: string) {
  return validarReservaPublica(await peticion<ReservaPublica>('/publico/reservas/actual', { referencia }));
}
export async function confirmarPublico(referencia: string, codigo: string) {
  return validarReservaPublica(await peticion<ReservaPublica>('/publico/reservas/confirmar', { referencia, metodo: 'POST', datos: { codigo } }));
}
export async function reenviarPublico(referencia: string) {
  return validarReservaPublica(await peticion<ReservaPublica>('/publico/reservas/reenviar-codigo', { referencia, metodo: 'POST' }));
}
