import type { FalloApi } from './types';

export function esObjeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === 'object' && valor !== null && !Array.isArray(valor);
}

export function mensajeRespuesta(datos: unknown, estado: number): string {
  const detalle = esObjeto(datos) ? datos.detail : undefined;
  if (esObjeto(detalle) && typeof detalle.mensaje === 'string') return detalle.mensaje;
  if (Array.isArray(detalle)) {
    const campos: Record<string, string> = {
      nombre: 'nombre', apellido: 'apellido', celular: 'celular', email: 'correo',
      contrasena: 'contraseña', codigo: 'código', precio: 'precio', fecha: 'fecha',
      tipo_corte_id: 'servicio', franja_horaria_id: 'horario', detalle: 'observación',
    };
    const nombres = detalle.flatMap((item: unknown) => {
      if (!esObjeto(item) || !Array.isArray(item.loc)) return [];
      const campo = String(item.loc.at(-1));
      return campos[campo] ? [campos[campo]] : [];
    });
    return nombres.length ? `Revisá estos campos: ${[...new Set(nombres)].join(', ')}.` : 'Revisá los datos del formulario.';
  }
  const mensajes: Record<number, string> = {
    401: 'La sesión no es válida o venció. Volvé a ingresar.',
    403: 'No tenés permiso para realizar esta operación.',
    404: 'No se encontró el recurso solicitado.',
    409: 'La operación entra en conflicto con los datos actuales. Actualizá y revisá la selección.',
    422: 'Revisá los datos del formulario.',
    429: 'Esperá un momento antes de volver a intentarlo.',
  };
  return mensajes[estado] || 'El servidor no pudo completar la operación. Intentá más tarde.';
}

export function mensajeError(error: unknown): string {
  return error instanceof Error ? error.message : 'No se pudo completar la operación.';
}

export function falloApi(error: unknown): FalloApi {
  return error instanceof Error ? error : new Error(mensajeError(error));
}

export function esCancelacion(error: unknown): boolean {
  return error instanceof Error && error.name === 'AbortError';
}
