import { esObjeto, mensajeRespuesta } from '../error';
import type { Acceso, FalloApi } from '../types';

const base = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '');
type Opciones = { acceso?: Acceso; referencia?: string; signal?: AbortSignal; metodo?: string; datos?: unknown };

// Un único envío por llamada. Las operaciones de escritura nunca se reintentan.
export async function peticion<T>(ruta: string, opciones: Opciones = {}): Promise<T> {
  const { acceso, referencia, signal, metodo = 'GET', datos } = opciones;
  const senales = [acceso?.signal, signal].filter((s): s is AbortSignal => !!s);
  const control = senales.length ? AbortSignal.any(senales) : undefined;
  control?.throwIfAborted();
  let respuesta: Response;
  try {
    respuesta = await fetch(`${base}${ruta}`, {
      method: metodo,
      signal: control,
      headers: {
        Accept: 'application/json',
        ...(datos !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(acceso ? { Authorization: `Bearer ${acceso.token}` } : {}),
        ...(referencia ? { 'X-Reserva-Token': referencia } : {}),
      },
      ...(datos !== undefined ? { body: JSON.stringify(datos) } : {}),
    });
  } catch (error) {
    control?.throwIfAborted();
    if (error instanceof Error && error.name === 'AbortError') throw error;
    throw new Error(metodo === 'GET'
      ? 'No pudimos conectar con la barbería. Revisá tu conexión e intentá de nuevo.'
      : 'Se perdió la conexión. La operación podría haberse realizado; consultá los datos antes de repetirla.');
  }
  control?.throwIfAborted();
  if (respuesta.status === 401 && acceso) acceso.alVencer();
  if (respuesta.status === 204 && respuesta.ok) return undefined as T;
  let cuerpo: unknown;
  try { cuerpo = await respuesta.json(); }
  catch {
    if (respuesta.ok) throw new Error('El servidor devolvió una respuesta inesperada. Consultá los datos antes de repetir la operación.');
  }
  control?.throwIfAborted();
  if (!respuesta.ok) {
    const fallo: FalloApi = new Error(mensajeRespuesta(cuerpo, respuesta.status));
    fallo.estado = respuesta.status;
    const detalle = esObjeto(cuerpo) ? cuerpo.detail : undefined;
    if (esObjeto(detalle) && typeof detalle.codigo === 'string') fallo.codigo = detalle.codigo;
    const espera = Number(respuesta.headers.get('Retry-After'));
    if (espera > 0 && Number.isFinite(espera)) fallo.espera = espera;
    if (esObjeto(detalle) && typeof detalle.segundos_restantes === 'number') fallo.espera = detalle.segundos_restantes;
    throw fallo;
  }
  if (cuerpo === null || typeof cuerpo !== 'object') throw new Error('El servidor devolvió datos con un formato inesperado.');
  return cuerpo as T;
}

export async function listarTodo<T>(ruta: string, acceso: Acceso, signal?: AbortSignal): Promise<T[]> {
  const todos: T[] = [];
  for (let offset = 0; ; offset += 200) {
    const pagina = await peticion<T[]>(`${ruta}?offset=${offset}&limit=200`, { acceso, signal });
    if (!Array.isArray(pagina)) throw new Error('El servidor no devolvió una lista válida.');
    todos.push(...pagina);
    if (pagina.length < 200) return todos;
  }
}
