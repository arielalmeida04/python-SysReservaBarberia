import { afterEach, describe, expect, it, vi } from 'vitest';
import { peticion } from './http';
import { mensajeRespuesta } from '../error';

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const responder = (datos: unknown, estado = 200) => new Response(JSON.stringify(datos), { status: estado, headers: { 'Content-Type': 'application/json' } });
const acceso = () => ({ token: 'token-prueba', signal: new AbortController().signal, alVencer: vi.fn() });

describe('Peticiones a la API', () => {
  it('envía la referencia pública solo en cabecera, sin JWT ni parámetros URL', async () => {
    const fetch = vi.fn().mockResolvedValue(responder({ estado: 'pendiente' })); vi.stubGlobal('fetch', fetch);
    await peticion('/publico/reservas/actual', { referencia: 'a'.repeat(64) });
    expect(fetch.mock.calls[0][0]).toBe('/api/publico/reservas/actual');
    expect(fetch.mock.calls[0][1].headers['X-Reserva-Token']).toBe('a'.repeat(64));
    expect(fetch.mock.calls[0][1].headers.Authorization).toBeUndefined();
  });
  it('envía Authorization y JSON una sola vez', async () => {
    const fetch = vi.fn().mockResolvedValue(responder({ id: 1 }, 201)); vi.stubGlobal('fetch', fetch);
    const sesion = acceso();
    await peticion('/turnos', { acceso: sesion, metodo: 'POST', datos: { fecha: '2030-06-04' } });
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(fetch.mock.calls[0][0]).toBe('/api/turnos');
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer token-prueba');
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ fecha: '2030-06-04' });
  });
  it('acepta 204 sin intentar leer JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })));
    expect(await peticion('/roles/9', { metodo: 'DELETE', acceso: acceso() })).toBeUndefined();
  });
  it('401 invalida sesión, 403 la conserva', async () => {
    const sesion = acceso();
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: 'Forbidden' }, 403)));
    await expect(peticion('/roles', { acceso: sesion })).rejects.toMatchObject({ estado: 403 });
    expect(sesion.alVencer).not.toHaveBeenCalled();
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: 'Unauthorized' }, 401)));
    await expect(peticion('/roles', { acceso: sesion })).rejects.toMatchObject({ estado: 401 });
    expect(sesion.alVencer).toHaveBeenCalledOnce();
  });
  it('conserva el código de conflicto y el tiempo de reenvío', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: { codigo: 'reenvio_reciente', mensaje: 'Esperá 22 segundos.', segundos_restantes: 22 } }, 429)));
    await expect(peticion('/reenviar', { acceso: acceso(), metodo: 'POST' })).rejects.toMatchObject({ estado: 429, codigo: 'reenvio_reciente', espera: 22 });
  });
  it('no reintenta una escritura ante error de red', async () => {
    const fetch = vi.fn().mockRejectedValue(new TypeError('Failed to fetch')); vi.stubGlobal('fetch', fetch);
    await expect(peticion('/turnos', { acceso: acceso(), metodo: 'POST' })).rejects.toThrow('podría haberse realizado');
    expect(fetch).toHaveBeenCalledOnce();
  });
  it('maneja HTML y JSON inesperado sin mostrar contenido del servidor', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>error privado</html>', { status: 502 })));
    await expect(peticion('/turnos')).rejects.toThrow('El servidor no pudo completar');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>página</html>')));
    await expect(peticion('/turnos')).rejects.toThrow('respuesta inesperada');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder('texto')));
    await expect(peticion('/turnos')).rejects.toThrow('formato inesperado');
  });
  it('descarta la respuesta de una sesión cerrada aunque fetch ignore el aborto', async () => {
    let resolver!: (respuesta: Response) => void;
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(r => { resolver = r; })));
    const control = new AbortController();
    const consulta = peticion('/mis-turnos', { acceso: { ...acceso(), signal: control.signal } });
    control.abort(); resolver(responder({ proximos: [], historial: [] }));
    await expect(consulta).rejects.toMatchObject({ name: 'AbortError' });
  });
  it('422 identifica campos sin exponer el input sensible de Pydantic', () => {
    const mensaje = mensajeRespuesta({ detail: [{ loc: ['body', 'contrasena'], input: 'secreto', msg: 'too short' }] }, 422);
    expect(mensaje).toContain('contraseña'); expect(mensaje).not.toContain('secreto');
  });
});
