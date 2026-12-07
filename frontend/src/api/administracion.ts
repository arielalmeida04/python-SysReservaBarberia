import { listarTodo, peticion } from './http';
import { esResultadoTurno, esTurno } from './turnos';
import { esObjeto } from '../error';
import type { Acceso, AgendaSalida, Franja, Permiso, RegistroEntrada, ReservaEntrada, ResultadoTurno, Rol, Servicio, Usuario } from '../types';
import type { Cliente, ContactoEntrada } from '../types';

export async function consultarAgenda(acceso: Acceso, fecha: string, signal?: AbortSignal) {
  const datos = await peticion<AgendaSalida>(`/admin/turnos?fecha=${encodeURIComponent(fecha)}`, { acceso, signal });
  if (datos.fecha !== fecha || !Array.isArray(datos.turnos) || !datos.turnos.every(t => esTurno(t) && esObjeto(t.cliente)
    && typeof t.cliente.nombre === 'string' && typeof t.cliente.apellido === 'string' && typeof t.cliente.celular === 'string')) {
    throw new Error('No se pudo interpretar la agenda.');
  }
  return datos;
}
export async function crearPresencial(acceso: Acceso, datos: ReservaEntrada & { cliente_id: number }) {
  const resultado = await peticion<ResultadoTurno>('/admin/turnos-cliente', { acceso, metodo: 'POST', datos });
  if (!esResultadoTurno(resultado) || resultado.estado !== 'confirmado') throw new Error('No se pudo comprobar el resultado. Consultá la agenda antes de volver a cargar el turno.');
  return resultado;
}
export const resolverTurno = (acceso: Acceso, id: number, accion: 'cancelar' | 'rechazar-cancelacion') =>
  peticion<ResultadoTurno>(`/admin/turnos/${id}/${accion}`, { acceso, metodo: 'POST' });
export async function listarUsuarios(acceso: Acceso, signal?: AbortSignal) {
  const datos = await listarTodo<Usuario>('/usuarios', acceso, signal);
  if (!datos.every(u => u && Number.isInteger(u.id) && typeof u.nombre === 'string' && typeof u.apellido === 'string'
    && typeof u.email === 'string' && typeof u.celular === 'string' && Array.isArray(u.roles) && u.roles.every(r => r && Number.isInteger(r.id) && typeof r.nombre === 'string'))) {
    throw new Error('No se pudo interpretar el listado de usuarios.');
  }
  return datos;
}
export async function listarClientes(acceso: Acceso, _esDueno: boolean, signal?: AbortSignal) {
  const clientes = await listarTodo<Cliente>('/clientes', acceso, signal);
  if (!clientes.every(c => c && Number.isInteger(c.id) && typeof c.nombre === 'string'
    && typeof c.email === 'string' && typeof c.celular === 'string')) throw new Error('No se pudo interpretar el listado de clientes.');
  return clientes;
}
export const crearCliente = (acceso: Acceso, datos: ContactoEntrada) =>
  peticion<Cliente>('/clientes', { acceso, metodo: 'POST', datos });
export const crearUsuario = (acceso: Acceso, datos: RegistroEntrada & { roles_ids: number[] }) =>
  peticion<Usuario>('/usuarios', { acceso, metodo: 'POST', datos });
export const editarUsuario = (acceso: Acceso, id: number, datos: Partial<RegistroEntrada> & { roles_ids?: number[] }) =>
  peticion<Usuario>(`/usuarios/${id}`, { acceso, metodo: 'PATCH', datos });
export const eliminarUsuario = (acceso: Acceso, id: number) =>
  peticion<void>(`/usuarios/${id}`, { acceso, metodo: 'DELETE' });
export async function listarRoles(acceso: Acceso, signal?: AbortSignal) {
  const datos = await listarTodo<Rol>('/roles', acceso, signal);
  if (!datos.every(r => r && Number.isInteger(r.id) && typeof r.nombre === 'string' && Array.isArray(r.permisos)
    && r.permisos.every(p => p && Number.isInteger(p.id) && typeof p.nombre === 'string'))) throw new Error('No se pudo interpretar el listado de roles.');
  return datos;
}
export const guardarRol = (acceso: Acceso, id: number | null, datos: { nombre: string; descripcion: string }) =>
  peticion<Rol>(id === null ? '/roles' : `/roles/${id}`, { acceso, metodo: id === null ? 'POST' : 'PATCH', datos });
export const eliminarRol = (acceso: Acceso, id: number) => peticion<void>(`/roles/${id}`, { acceso, metodo: 'DELETE' });
export const cambiarPermisoRol = (acceso: Acceso, rolId: number, permisoId: number, asignar: boolean) =>
  peticion<Rol>(`/roles/${rolId}/permisos/${permisoId}`, { acceso, metodo: asignar ? 'POST' : 'DELETE' });
export async function listarPermisos(acceso: Acceso, signal?: AbortSignal) {
  const datos = await listarTodo<Permiso>('/permisos', acceso, signal);
  if (!datos.every(p => p && Number.isInteger(p.id) && typeof p.nombre === 'string')) throw new Error('No se pudo interpretar el catálogo de permisos.');
  return datos;
}
export const guardarPermiso = (acceso: Acceso, id: number | null, datos: { nombre: string; descripcion: string }) =>
  peticion<Permiso>(id === null ? '/permisos' : `/permisos/${id}`, { acceso, metodo: id === null ? 'POST' : 'PATCH', datos });
export const eliminarPermiso = (acceso: Acceso, id: number) => peticion<void>(`/permisos/${id}`, { acceso, metodo: 'DELETE' });
export async function listarFranjas(acceso: Acceso, signal?: AbortSignal) {
  const datos = await peticion<Franja[]>('/admin/franjas', { acceso, signal });
  if (!Array.isArray(datos) || !datos.every(f => f && Number.isInteger(f.id) && Number.isInteger(f.dia)
    && typeof f.hora === 'string' && /^\d{2}:\d{2}$/.test(f.hora) && typeof f.habilitada === 'boolean')) throw new Error('No se pudo interpretar la plantilla de horarios.');
  return datos;
}
export const cambiarFranja = (acceso: Acceso, id: number, habilitada: boolean) =>
  peticion<Franja>(`/admin/franjas/${id}`, { acceso, metodo: 'PATCH', datos: { habilitada } });
export const guardarServicio = (acceso: Acceso, id: number | null, datos: Omit<Servicio, 'id'>) =>
  peticion<Servicio>(id === null ? '/tipos-cortes' : `/tipos-cortes/${id}`, { acceso, metodo: id === null ? 'POST' : 'PATCH', datos });
export const eliminarServicio = (acceso: Acceso, id: number) => peticion<void>(`/tipos-cortes/${id}`, { acceso, metodo: 'DELETE' });
