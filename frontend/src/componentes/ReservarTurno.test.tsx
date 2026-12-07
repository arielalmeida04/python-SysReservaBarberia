import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import ReservarTurno from './ReservarTurno';
import ConfirmarTurno from './ConfirmarTurno';
import MisTurnos from './MisTurnos';
import { esFuturo, fechaLegible, fechaLocal, sumarDias } from './SelectorHorario';
import type { ReservaPublica, Servicio } from '../types';

const responder = (datos: unknown, estado = 200) => new Response(JSON.stringify(datos), { status: estado, headers: { 'Content-Type': 'application/json' } });
let servicios: Servicio[];
let llamadas: { ruta: string; opciones?: RequestInit }[];
let conflicto: string | null;
let correo: boolean;
let disponibles: { franja_horaria_id: number; hora: string }[];
const crearAcceso = () => ({ token: 'prueba', signal: new AbortController().signal, alVencer: vi.fn() });
const vence = () => new Date(Date.now() + 600000).toISOString();

beforeEach(() => {
  servicios = [{ id: 41, nombre: 'Servicio de prueba', precio: 17350.25, genero: 'UNISEX' }]; llamadas = []; conflicto = null; correo = true;
  disponibles = [{ franja_horaria_id: 17, hora: '10:00' }, { franja_horaria_id: 18, hora: '10:30' }];
  vi.stubGlobal('fetch', vi.fn(async (url: string, opciones?: RequestInit) => {
    const ruta = new URL(url, 'http://localhost').pathname.replace(/^\/api/, ''); llamadas.push({ ruta, opciones });
    if (ruta === '/tipos-cortes') return responder(servicios);
    if (ruta === '/disponibilidad') return responder({ fecha: new URL(url, 'http://localhost').searchParams.get('fecha'), franjas: disponibles });
    if (ruta === '/turnos') {
      if (conflicto) { disponibles = disponibles.slice(1); return responder({ detail: { codigo: conflicto, mensaje: conflicto === 'limite_turnos' ? 'Alcanzaste el cupo de turnos.' : 'El horario ya se ocupó.' } }, 409); }
      return responder({ id: 72, estado: 'pendiente', vence_en: vence(), correo_enviado: correo }, 201);
    }
    if (ruta === '/turnos/72/confirmar') return responder({ id: 72, estado: 'confirmado' });
    if (ruta === '/turnos/72/reenviar-codigo') return responder({ correo_enviado: true, vence_en: vence() });
    return responder({ detail: 'Not Found' }, 404);
  }));
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); vi.useRealTimers(); });
async function seleccionarHorario() { fireEvent.click(await screen.findByRole('button', { name: '10:00' })); }

it('usa el servicio y precio recibidos, crea una vez y confirma con código', async () => {
  render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  expect(screen.getByRole<HTMLInputElement>('radio').checked).toBe(true);
  expect(screen.getAllByText(/17.350,25/).length).toBeGreaterThan(0);
  const boton = screen.getByRole('button', { name: 'Reservar turno' });
  fireEvent.click(boton); fireEvent.click(boton);
  await screen.findByRole('heading', { name: 'Confirmá tu reserva' });
  const creaciones = llamadas.filter(l => l.ruta === '/turnos'); expect(creaciones).toHaveLength(1);
  expect(JSON.parse(String(creaciones[0].opciones?.body))).toMatchObject({ tipo_corte_id: 41, franja_horaria_id: 17 });
  fireEvent.change(screen.getByLabelText('Código de confirmación'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  await screen.findByRole('heading', { name: 'Tu turno está confirmado' });
});
it('correo_enviado=false conserva la reserva y nunca repite su creación', async () => {
  correo = false; render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  fireEvent.click(screen.getByRole('button', { name: 'Reservar turno' }));
  await screen.findByText(/Tu reserva fue creada, pero no pudimos enviar el correo/);
  expect(llamadas.filter(l => l.ruta === '/turnos')).toHaveLength(1);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Reenviar en/ }).disabled).toBe(true);
});
it.each(['horario_ocupado', 'limite_turnos'])('409 %s conserva el mensaje y refresca disponibilidad', async codigo => {
  conflicto = codigo; render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  fireEvent.click(screen.getByRole('button', { name: 'Reservar turno' }));
  await screen.findByText(codigo === 'limite_turnos' ? 'Alcanzaste el cupo de turnos.' : 'El horario ya se ocupó.');
  await waitFor(() => expect(screen.queryByRole('button', { name: '10:00' })).toBeNull());
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Reservar turno' }).disabled).toBe(true);
  expect(llamadas.filter(l => l.ruta === '/disponibilidad')).toHaveLength(2);
});
it('permite elegir entre servicios y maneja un catálogo vacío', async () => {
  servicios.push({ id: 52, nombre: 'Otro servicio', precio: 5000, genero: 'MASCULINO' });
  const vista = render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  fireEvent.click(screen.getByRole('radio', { name: /Otro servicio/ }));
  fireEvent.click(screen.getByRole('button', { name: 'Reservar turno' }));
  await screen.findByRole('heading', { name: 'Confirmá tu reserva' });
  expect(JSON.parse(String(llamadas.find(l => l.ruta === '/turnos')?.opciones?.body)).tipo_corte_id).toBe(52);
  vista.unmount(); servicios = []; render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />);
  await screen.findByText(/Todavía no hay servicios disponibles/);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Reservar turno' }).disabled).toBe(true);
});
it('una disponibilidad vacía no presenta horas inventadas ni las llama ocupadas', async () => {
  disponibles = []; render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />);
  await screen.findByText('No hay horarios disponibles para este día.');
  expect(screen.queryByRole('button', { name: '20:00' })).toBeNull(); expect(screen.queryByText(/ocupados/)).toBeNull();
});
it('descarta una disponibilidad tardía al cambiar de fecha', async () => {
  const pendientes: { fecha: string; resolver: (respuesta: Response) => void }[] = [];
  vi.stubGlobal('fetch', vi.fn((url: string) => {
    if (url.includes('/tipos-cortes')) return Promise.resolve(responder(servicios));
    const fecha = new URL(url, 'http://localhost').searchParams.get('fecha')!;
    return new Promise<Response>(resolver => pendientes.push({ fecha, resolver }));
  }));
  render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />);
  await waitFor(() => expect(pendientes).toHaveLength(1));
  fireEvent.change(screen.getByLabelText('Día del turno'), { target: { value: sumarDias(fechaLocal(), 1) } });
  await waitFor(() => expect(pendientes).toHaveLength(2));
  await act(async () => pendientes[1].resolver(responder({ fecha: pendientes[1].fecha, franjas: [{ franja_horaria_id: 88, hora: '17:30' }] })));
  await screen.findByRole('button', { name: '17:30' });
  await act(async () => pendientes[0].resolver(responder({ fecha: pendientes[0].fecha, franjas: [{ franja_horaria_id: 17, hora: '10:00' }] })));
  expect(screen.queryByRole('button', { name: '10:00' })).toBeNull(); expect(screen.getByRole('button', { name: '17:30' })).toBeTruthy();
});
it('impide repetir una creación incierta tras un error de red', async () => {
  const fetchAnterior = globalThis.fetch;
  vi.stubGlobal('fetch', vi.fn((url: string, opciones?: RequestInit) => url.endsWith('/turnos') ? Promise.reject(new TypeError('red')) : fetchAnterior(url, opciones)));
  render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  fireEvent.click(screen.getByRole('button', { name: 'Reservar turno' }));
  await screen.findByText(/La operación podría haberse realizado/);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Reservar turno' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: 'Consultar Mis turnos' })).toBeTruthy();
});
it('reenvía el código de una reserva existente y respeta 429', async () => {
  render(<ConfirmarTurno acceso={crearAcceso()} turno={{ id: 72, vence_en: vence() }} resumen="Turno existente" alVolver={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: 'Reenviar código' }));
  await screen.findByText(/Enviamos un código nuevo/);
  expect(llamadas.filter(l => l.ruta === '/turnos')).toHaveLength(0);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Reenviar en/ }).disabled).toBe(true);
});
it('un 429 usa los segundos indicados por el servidor sin cerrar sesión', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: { codigo: 'reenvio_reciente', mensaje: 'Esperá 12 segundos.', segundos_restantes: 12 } }, 429)));
  const acceso = crearAcceso(); render(<ConfirmarTurno acceso={acceso} turno={{ id: 72, vence_en: vence() }} resumen="Turno" alVolver={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: 'Reenviar código' })); await screen.findByText('Esperá 12 segundos.');
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Reenviar en 12 s/ }).disabled).toBe(true); expect(acceso.alVencer).not.toHaveBeenCalled();
});
it('código agotado cierra el formulario y el vencimiento no cambia de día por zona', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: { codigo: 'codigo_agotado', mensaje: 'Se agotaron los intentos. El turno quedó vencido.' } }, 409)));
  const vista = render(<ConfirmarTurno acceso={crearAcceso()} turno={{ id: 72, vence_en: vence() }} resumen="Turno" alVolver={vi.fn()} />);
  fireEvent.change(screen.getByLabelText('Código de confirmación'), { target: { value: '000000' } }); fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  await screen.findByText('Se agotaron los intentos. El turno quedó vencido.'); expect(screen.queryByLabelText('Código de confirmación')).toBeNull();
  vista.unmount(); render(<ConfirmarTurno acceso={crearAcceso()} turno={{ id: 72, vence_en: new Date(Date.now() - 1).toISOString() }} resumen="Turno" alVolver={vi.fn()} />);
  expect(screen.getByText(/Terminó el plazo para confirmar/)).toBeTruthy(); expect(screen.queryByLabelText('Código de confirmación')).toBeNull();
});
it('separa historial por inicio y no ofrece cancelación de turnos pasados', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => url.includes('tipos-cortes') ? responder(servicios) : responder({ proximos: [], historial: [{ id: 3, tipo_corte_id: 41, fecha: sumarDias(fechaLocal(), -1), hora: '10:00', estado: 'confirmado', detalle: null, vence_en: new Date(Date.now() - 86400000).toISOString() }] })));
  render(<MisTurnos acceso={crearAcceso()} alReservar={vi.fn()} />); fireEvent.click(screen.getByRole('button', { name: 'Historial' }));
  await screen.findByText('Confirmado', { exact: true }); expect(screen.queryByRole('button', { name: 'Solicitar cancelación' })).toBeNull();
});
it('maneja fechas de agenda como fechas civiles de Córdoba', () => {
  expect(fechaLocal(new Date('2030-01-01T01:00:00Z'))).toBe('2029-12-31');
  expect(sumarDias('2029-12-31', 1)).toBe('2030-01-01');
  expect(fechaLegible('2030-01-01')).toContain('1 de enero');
  expect(esFuturo('2030-01-01', '10:00', new Date('2030-01-01T12:59:00Z'))).toBe(true);
  expect(esFuturo('2030-01-01', '10:00', new Date('2030-01-01T13:00:00Z'))).toBe(false);
});

it('una fecha-hora mal formada de la reserva no rompe la pantalla ni permite repetir el alta', async () => {
  const fetchAnterior = globalThis.fetch;
  vi.stubGlobal('fetch', vi.fn((url: string, opciones?: RequestInit) => url.endsWith('/turnos')
    ? Promise.resolve(responder({ id: 72, estado: 'pendiente', vence_en: 'no-es-un-instante', correo_enviado: true }, 201))
    : fetchAnterior(url, opciones)));
  render(<ReservarTurno acceso={crearAcceso()} alVerTurnos={vi.fn()} />); await seleccionarHorario();
  fireEvent.click(screen.getByRole('button', { name: 'Reservar turno' }));
  await screen.findByText(/La respuesta de la reserva es inesperada/);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Reservar turno' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: 'Consultar Mis turnos' })).toBeTruthy();
});

function simularPublico(opciones: { perderAlta?: boolean; perderConfirmacion?: boolean; estadoConfirmacion?: string } = {}) {
  let publica: ReservaPublica;
  let primera = true;
  vi.stubGlobal('fetch', vi.fn(async (url: string, solicitud?: RequestInit) => {
    const ruta = new URL(url, 'http://localhost').pathname.replace(/^\/api/, '');
    llamadas.push({ ruta, opciones: solicitud });
    if (ruta === '/publico/servicios') return responder(servicios);
    if (ruta === '/publico/disponibilidad') return responder({ fecha: new URL(url, 'http://localhost').searchParams.get('fecha'), franjas: disponibles });
    if (ruta === '/publico/reservas') {
      if (conflicto) { disponibles = disponibles.slice(1); return responder({ detail: { codigo: conflicto, mensaje: 'El horario ya se ocupó.' } }, 409); }
      publica ??= { ...JSON.parse(String(solicitud?.body)), id: 72, estado: 'pendiente', hora: '10:00', servicio: servicios[0].nombre, precio: servicios[0].precio, vence_en: vence(), correo_enviado: correo, reenviar_desde: new Date(Date.now() + 60000).toISOString() };
      if (opciones.perderAlta && primera) { primera = false; throw new TypeError('Red interrumpida'); }
      return responder(publica, 201);
    }
    if (ruta === '/publico/reservas/actual') return responder(publica);
    if (ruta === '/publico/reservas/confirmar') {
      publica.estado = opciones.estadoConfirmacion === 'pendiente' ? 'pendiente' : 'confirmado';
      if (opciones.perderConfirmacion) throw new TypeError('Red interrumpida');
      return responder(publica);
    }
    return responder({ detail: 'Not Found' }, 404);
  }));
}

async function completarDatosPublicos() {
  await seleccionarHorario(); fireEvent.click(screen.getByRole('button', { name: 'Continuar' }));
  fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: 'Ana Pública' } });
  fireEvent.change(screen.getByLabelText('Celular'), { target: { value: '3435550101' } });
  fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'ANA@example.com' } });
}

it('reserva pública recorre horario, datos y código sin sesión ni contraseña', async () => {
  simularPublico(); render(<ReservarTurno alVerTurnos={vi.fn()} />);
  await completarDatosPublicos();
  for (const campo of ['Nombre', 'Celular', 'Correo electrónico']) expect(screen.getByLabelText<HTMLInputElement>(campo).required).toBe(true);
  expect(screen.queryByLabelText('Contraseña')).toBeNull(); expect(screen.queryByLabelText('Apellido')).toBeNull();
  const boton = screen.getByRole('button', { name: 'Enviar solicitud' }); fireEvent.click(boton); fireEvent.click(boton);
  await screen.findByRole('heading', { name: 'Confirmá tu reserva' });
  expect(screen.queryByText('Tu turno está confirmado')).toBeNull();
  const altas = llamadas.filter(l => l.ruta === '/publico/reservas'); expect(altas).toHaveLength(1);
  const datos = JSON.parse(String(altas[0].opciones?.body));
  expect(datos).toMatchObject({ nombre: 'Ana Pública', celular: '3435550101', email: 'ana@example.com', tipo_corte_id: 41, franja_horaria_id: 17 });
  expect(Object.keys(datos)).toHaveLength(6);
  const cabeceras = new Headers(altas[0].opciones?.headers);
  expect(cabeceras.has('Authorization')).toBe(false); expect(cabeceras.get('X-Reserva-Token')).toMatch(/^[a-f0-9]{64}$/);
  fireEvent.change(screen.getByLabelText('Código de confirmación'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  await screen.findByRole('heading', { name: 'Tu turno está confirmado' });
  expect(screen.getByText('Ana Pública')).toBeTruthy(); expect(screen.getByText('ana@example.com')).toBeTruthy();
  expect(screen.queryByRole('button', { name: 'Ver mis turnos' })).toBeNull();
  expect(screen.getByRole('button', { name: 'Reservar otro turno' })).toBeTruthy();
});

it('reserva pública conserva referencia y solicitud tras perder la respuesta del alta', async () => {
  simularPublico({ perderAlta: true }); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  await screen.findByRole('button', { name: 'Consultar estado' });
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Enviar solicitud' }).disabled).toBe(true);
  expect(llamadas.filter(l => l.ruta === '/publico/reservas')).toHaveLength(1);
  fireEvent.click(screen.getByRole('button', { name: 'Reintentar la misma solicitud' }));
  await screen.findByRole('heading', { name: 'Confirmá tu reserva' });
  const altas = llamadas.filter(l => l.ruta === '/publico/reservas');
  expect(altas).toHaveLength(2); expect(altas[1].opciones?.body).toBe(altas[0].opciones?.body);
  expect(new Headers(altas[1].opciones?.headers).get('X-Reserva-Token')).toBe(new Headers(altas[0].opciones?.headers).get('X-Reserva-Token'));
});

it('reserva pública recupera alta por GET sin repetir el POST', async () => {
  simularPublico({ perderAlta: true }); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Consultar estado' }));
  await screen.findByRole('heading', { name: 'Confirmá tu reserva' });
  expect(llamadas.filter(l => l.ruta === '/publico/reservas')).toHaveLength(1);
});

it('reserva pública refresca horarios ante 409 y permite elegir otro', async () => {
  conflicto = 'horario_ocupado'; simularPublico(); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  await screen.findByText('El horario ya se ocupó.');
  await screen.findByRole('button', { name: '10:30' });
  expect(screen.queryByRole('button', { name: '10:00' })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '10:30' }));
  expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Continuar' }).disabled).toBe(false);
});

it('fallo de correo público conserva la reserva pendiente y respeta espera de reenvío', async () => {
  correo = false; simularPublico(); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  await screen.findByText(/Tu reserva fue creada, pero no pudimos enviar el correo/);
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Reenviar en/ }).disabled).toBe(true);
  expect(llamadas.filter(l => l.ruta === '/publico/reservas')).toHaveLength(1);
});

it('confirmación pública incierta consulta el estado sin reenviar el código', async () => {
  simularPublico({ perderConfirmacion: true }); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  fireEvent.change(await screen.findByLabelText('Código de confirmación'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Consultar estado de la reserva' }));
  await screen.findByRole('heading', { name: 'Tu turno está confirmado' });
  expect(llamadas.filter(l => l.ruta === '/publico/reservas/confirmar')).toHaveLength(1);
});

it('respuesta pendiente nunca muestra confirmación pública exitosa', async () => {
  simularPublico({ estadoConfirmacion: 'pendiente' }); render(<ReservarTurno alVerTurnos={vi.fn()} />); await completarDatosPublicos();
  fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }));
  fireEvent.change(await screen.findByLabelText('Código de confirmación'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  await screen.findByText('El turno todavía no está confirmado. Consultá su estado.');
  expect(screen.queryByRole('heading', { name: 'Tu turno está confirmado' })).toBeNull();
});

it('confirmación pública reenvía con su referencia y conserva el plazo original', async () => {
  const publica: ReservaPublica = { id: 72, estado: 'pendiente', fecha: fechaLocal(), hora: '10:00', servicio: 'Servicio de prueba', precio: 17350.25, nombre: 'Ana', celular: '3435550101', email: 'ana@example.com', correo_enviado: false, vence_en: vence(), reenviar_desde: new Date(Date.now() - 1000).toISOString() };
  const fetch = vi.fn().mockResolvedValue(responder({ ...publica, correo_enviado: true, reenviar_desde: new Date(Date.now() + 60000).toISOString() }));
  vi.stubGlobal('fetch', fetch);
  render(<ConfirmarTurno referencia={'a'.repeat(64)} reservaPublica={publica} turno={publica} resumen="Servicio de prueba · 10:00" alVolver={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: 'Reenviar código' }));
  await screen.findByText(/Enviamos un código nuevo/);
  expect(fetch.mock.calls[0][0]).toBe('/api/publico/reservas/reenviar-codigo');
  expect(new Headers(fetch.mock.calls[0][1].headers).get('X-Reserva-Token')).toBe('a'.repeat(64));
  expect(screen.getByRole<HTMLButtonElement>('button', { name: /Reenviar en/ }).disabled).toBe(true);
  expect(screen.queryByRole('heading', { name: 'Tu turno está confirmado' })).toBeNull();
});

it('referencia pública vencida cierra el formulario y permite volver a horarios', async () => {
  const publica: ReservaPublica = { id: 72, estado: 'pendiente', fecha: fechaLocal(), hora: '10:00', servicio: 'Servicio de prueba', precio: 17350.25, nombre: 'Ana', celular: '3435550101', email: 'ana@example.com', correo_enviado: true, vence_en: vence(), reenviar_desde: null };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(responder({ detail: { codigo: 'referencia_vencida', mensaje: 'Terminó el plazo de esta reserva.' } }, 410)));
  render(<ConfirmarTurno referencia={'a'.repeat(64)} reservaPublica={publica} turno={publica} resumen="Turno" alVolver={vi.fn()} />);
  fireEvent.change(screen.getByLabelText('Código de confirmación'), { target: { value: '123456' } });
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno' }));
  await screen.findByText('Terminó el plazo de esta reserva.');
  expect(screen.queryByLabelText('Código de confirmación')).toBeNull();
  expect(screen.getByRole('button', { name: 'Reservar otro turno' })).toBeTruthy();
});
