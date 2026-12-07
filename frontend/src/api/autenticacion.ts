import { peticion } from './http';
import { esObjeto } from '../error';
import type { Acceso, Identidad, RegistroEntrada, Usuario } from '../types';

export async function ingresar(email: string, contrasena: string, signal?: AbortSignal) {
  const datos = await peticion<{ access_token: string; token_type: string }>('/auth/login', {
    metodo: 'POST', datos: { email: email.trim(), contrasena }, signal,
  });
  if (typeof datos.access_token !== 'string' || !datos.access_token) throw new Error('El servidor no devolvió una sesión válida.');
  return datos.access_token;
}
export const registrar = (datos: RegistroEntrada, signal?: AbortSignal) =>
  peticion<Usuario>('/auth/registro', { metodo: 'POST', datos, signal });

export async function consultarIdentidad(acceso: Acceso, signal?: AbortSignal): Promise<Identidad> {
  const datos = await peticion<Identidad>('/auth/me', { acceso, signal });
  if (!esObjeto(datos) || !Number.isInteger(datos.id) || typeof datos.nombre !== 'string'
    || typeof datos.es_dueno !== 'boolean' || !Array.isArray(datos.roles)
    || !datos.roles.every(r => esObjeto(r) && typeof r.nombre === 'string' && Number.isInteger(r.id))
    || !Array.isArray(datos.permisos) || !datos.permisos.every(p => typeof p === 'string')) {
    throw new Error('No se pudo comprobar la identidad y los permisos de la sesión.');
  }
  return datos;
}
