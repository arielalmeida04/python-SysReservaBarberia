import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import type { Identidad, Servicio, Turno } from './types';
import { fechaLocal, sumarDias } from './componentes/SelectorHorario';

const responder = (datos: unknown, estado = 200) => new Response(JSON.stringify(datos), { status: estado, headers: { 'Content-Type': 'application/json' } });
const cliente: Identidad = { id: 7, nombre: 'Ana', apellido: 'Prueba', celular: '12345678', email: 'ana@example.com', roles: [{ id: 1, nombre: 'cliente' }], es_dueno: false, permisos: ['turnos_propios'] };
const recepcion: Identidad = { ...cliente, id: 8, nombre: 'Recepción', roles: [{ id: 3, nombre: 'recepcionista' }], permisos: ['gestionar_turnos', 'consultar_clientes', 'registrar_clientes'] };
const dueno: Identidad = { ...cliente, id: 1, nombre: 'Dueño', roles: [{ id: 2, nombre: 'admin' }], es_dueno: true, permisos: [] };
let identidad: Identidad;
let servicios: Servicio[];
let fallo: { ruta: string; estado: number; metodo?: string } | null;
let llamadas: { ruta: string; opciones?: RequestInit }[];
let turnos: Turno[];

beforeEach(() => {
  localStorage.clear(); identidad = { ...dueno, nombre: 'Ana' }; servicios = [{ id: 41, nombre: 'Corte de prueba', precio: 15500, genero: 'UNISEX' }]; fallo = null; llamadas = [];
  turnos = [{ id: 22, fecha: sumarDias(fechaLocal(), 1), hora: '10:00', estado: 'confirmado', tipo_corte_id: 41, detalle: null, vence_en: new Date(Date.now() + 600000).toISOString() }];
  vi.stubGlobal('fetch', vi.fn(async (url: string, opciones?: RequestInit) => {
    const ruta = new URL(url, 'http://localhost').pathname.replace(/^\/api/, ''); const metodo = opciones?.method ?? 'GET';
    llamadas.push({ ruta, opciones });
    if (fallo?.ruta === ruta && (!fallo.metodo || fallo.metodo === metodo)) return responder({ detail: { codigo: 'prueba', mensaje: fallo.estado === 403 ? 'No tenés permiso para esta operación.' : 'Sesión inválida.' } }, fallo.estado);
    if (ruta === '/auth/login') return responder({ access_token: 'sesion-prueba', token_type: 'bearer' });
    if (ruta === '/auth/me') return responder(identidad);
    if (ruta === '/auth/registro') return responder(cliente, 201);
    if (ruta === '/tipos-cortes' || ruta === '/publico/servicios') return responder(servicios);
    if (ruta === '/tipos-cortes/41' && metodo === 'PATCH') { servicios[0] = { ...servicios[0], ...JSON.parse(String(opciones?.body)) }; return responder(servicios[0]); }
    if (ruta === '/disponibilidad' || ruta === '/admin/disponibilidad' || ruta === '/publico/disponibilidad') return responder({ fecha: new URL(url, 'http://localhost').searchParams.get('fecha'), franjas: [{ franja_horaria_id: 19, hora: '10:00' }] });
    if (ruta === '/mis-turnos') return responder({ proximos: turnos, historial: [] });
    if (ruta === '/turnos/22/solicitar-cancelacion') { turnos[0].estado = 'cancelacion_solicitada'; return responder({ id: 22, estado: 'cancelacion_solicitada' }); }
    if (ruta === '/clientes') return responder([{ id: 7, nombre: 'Ana Prueba', celular: cliente.celular, email: cliente.email, creado_en: new Date().toISOString() }]);
    if (ruta === '/usuarios') return responder([cliente]);
    if (ruta === '/admin/turnos-cliente' && metodo === 'POST') return responder({ id: 33, estado: 'confirmado' }, 201);
    if (ruta === '/admin/turnos') return responder({ fecha: new URL(url, 'http://localhost').searchParams.get('fecha'), turnos: [] });
    if (ruta === '/roles') return responder([{ id: 1, nombre: 'cliente', descripcion: null, permisos: [{ id: 1, nombre: 'turnos_propios' }] }]);
    return responder({ detail: 'Not Found' }, 404);
  }));
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });
async function ingresar() {
  fireEvent.click(screen.getByRole('button', { name: 'Acceso del personal' }));
  fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'ana@example.com' } });
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'clave-de-prueba' } });
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }));
  await screen.findByText(`Hola, ${identidad.nombre}`);
}

it('inicia en crema, persiste solo el tema y admite blanco y negro', () => {
  const vista = render(<App />); expect(document.documentElement.dataset.tema).toBe('crema');
  fireEvent.change(screen.getByLabelText('Tema'), { target: { value: 'negro' } }); expect(document.documentElement.dataset.tema).toBe('negro');
  vista.unmount(); render(<App />); expect(screen.getByLabelText<HTMLSelectElement>('Tema').value).toBe('negro');
  fireEvent.change(screen.getByLabelText('Tema'), { target: { value: 'blanco' } }); expect(document.documentElement.dataset.tema).toBe('blanco');
  expect(Object.keys(localStorage)).toEqual(['gk-tema']);
});
it('login consulta identidad y permisos; logout limpia datos y vuelve a pedir identidad', async () => {
  render(<App />); await ingresar(); await screen.findByRole('heading', { name: 'Agenda' });
  expect(localStorage.getItem('token')).toBeNull();
  fireEvent.click(screen.getByText('Cerrar sesión')); expect(screen.queryByRole('navigation')).toBeNull(); expect(screen.queryByText('Hola, Ana')).toBeNull();
  identidad = { ...recepcion, id: 10, nombre: 'Otro cliente' }; await ingresar();
  expect(llamadas.filter(l => l.ruta === '/auth/me')).toHaveLength(2); expect(screen.queryByText('Hola, Ana')).toBeNull();
});
it('recepción ve agenda, clientes y turno presencial, sin administración exclusiva', async () => {
  identidad = recepcion; render(<App />); await ingresar(); await screen.findByRole('heading', { name: 'Agenda' });
  const nav = within(screen.getByRole('navigation'));
  expect(nav.getByRole('button', { name: 'Clientes' })).toBeTruthy();
  for (const nombre of ['Usuarios', 'Roles', 'Permisos', 'Franjas']) expect(nav.queryByRole('button', { name: nombre })).toBeNull();
  fireEvent.click(nav.getByRole('button', { name: 'Servicios' })); await screen.findByText('Corte de prueba');
  expect(screen.queryByRole('button', { name: 'Editar' })).toBeNull();
});
it('un rol con asignaciones administrativas antiguas no ve funciones del dueño', async () => {
  identidad = { ...cliente, permisos: ['gestionar_usuarios', 'gestionar_tipos_cortes'] };
  render(<App />); await ingresar();
  expect(within(screen.getByRole('navigation')).queryByRole('button', { name: 'Usuarios' })).toBeNull();
  expect(screen.queryByRole('button', { name: 'Guardar servicio' })).toBeNull();
});
it('el dueño ve administración incluso sin relaciones de permisos', async () => {
  identidad = dueno; render(<App />); await ingresar();
  const nav = within(screen.getByRole('navigation'));
  for (const nombre of ['Usuarios', 'Roles', 'Permisos', 'Franjas']) expect(nav.getByRole('button', { name: nombre })).toBeTruthy();
});
it('401 privado cierra sesión y 403 muestra el rechazo sin cerrar', async () => {
  render(<App />); await ingresar(); fallo = { ruta: '/mis-turnos', estado: 403 };
  fireEvent.click(screen.getByRole('button', { name: 'Mis turnos' }));
  expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'No tenés permiso para esta operación.');
  expect(screen.getByText('Cerrar sesión')).toBeTruthy();
  fallo.estado = 401; fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }));
  await screen.findByText('Tu sesión venció. Volvé a ingresar.'); expect(screen.queryByRole('navigation')).toBeNull();
});
it('credenciales incorrectas se muestran dentro del login', async () => {
  fallo = { ruta: '/auth/login', estado: 401 }; render(<App />);
  fireEvent.click(screen.getByRole('button', { name: 'Acceso del personal' }));
  fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'ana@example.com' } });
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'incorrecta' } });
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }));
  await screen.findByText('El correo o la contraseña son incorrectos.'); expect(screen.queryByText('Tu sesión venció. Volvé a ingresar.')).toBeNull();
});
it('consulta permisos nuevamente al recuperar foco y retira navegación revocada', async () => {
  identidad = recepcion; render(<App />); await ingresar();
  identidad = { ...cliente, permisos: [] }; fireEvent(window, new Event('focus'));
  await waitFor(() => expect(screen.queryByRole('navigation')).toBeNull());
  await screen.findByText(/Esta cuenta no tiene funciones del personal/);
  expect(screen.getByText('Cerrar sesión')).toBeTruthy();
});
it('solicita cancelación y conserva el estado de solicitud, sin presentarlo como cancelado', async () => {
  render(<App />); await ingresar(); fireEvent.click(screen.getByRole('button', { name: 'Mis turnos' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Solicitar cancelación' }));
  fireEvent.click(screen.getByRole('button', { name: 'Sí, solicitar cancelación' }));
  await screen.findByText('Cancelación solicitada'); expect(screen.queryByText('Cancelado', { exact: true })).toBeNull();
  expect(llamadas.filter(l => l.ruta.endsWith('/solicitar-cancelacion'))).toHaveLength(1);
});
it('carga presencial confirmada para un cliente sin solicitar verificación', async () => {
  identidad = recepcion; render(<App />); await ingresar(); fireEvent.click(screen.getByRole('button', { name: 'Turno presencial' }));
  await screen.findByRole('option', { name: 'Ana Prueba · ana@example.com' });
  fireEvent.change(screen.getByLabelText('Cliente', { exact: true }), { target: { value: '7' } });
  fireEvent.click(await screen.findByRole('button', { name: '10:00' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar turno presencial' }));
  await screen.findByRole('heading', { name: 'Turno confirmado' });
  expect(screen.queryByLabelText('Código de confirmación')).toBeNull();
  const envio = llamadas.find(l => l.ruta === '/admin/turnos-cliente' && l.opciones?.method === 'POST');
  expect(JSON.parse(String(envio?.opciones?.body))).toMatchObject({ cliente_id: 7, tipo_corte_id: 41, franja_horaria_id: 19 });
});
it('el dueño edita un precio real del catálogo', async () => {
  identidad = dueno; render(<App />); await ingresar(); fireEvent.click(screen.getByRole('button', { name: 'Servicios' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Editar' }));
  fireEvent.change(screen.getByLabelText('Precio (ARS)'), { target: { value: '17850.50' } });
  fireEvent.click(screen.getByRole('button', { name: 'Guardar servicio' }));
  await screen.findByText('Servicio guardado. El catálogo ya muestra el precio actualizado.');
  expect(servicios[0].precio).toBe(17850.5);
});

it('permite acceder por teclado y mueve el foco al contenido después del login', async () => {
  const teclado = userEvent.setup(); render(<App />);
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByRole('link', { name: 'Saltar al contenido' }));
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByLabelText('Tema'));
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Acceso del personal' }));
  await teclado.keyboard('{Enter}');
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByLabelText('Correo electrónico'));
  await teclado.type(document.activeElement as HTMLElement, 'ana@example.com');
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByLabelText('Contraseña'));
  await teclado.type(document.activeElement as HTMLElement, 'clave-prueba');
  await teclado.tab(); expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Ingresar' }));
  await teclado.keyboard('{Enter}'); await screen.findByText('Hola, Ana');
  expect(document.activeElement).toBe(screen.getByRole('main'));
});

it('abre directamente la reserva pública sin consultar identidad ni mostrar registro', async () => {
  render(<App />); await screen.findByRole('heading', { name: 'Reservá tu turno' });
  await screen.findAllByText('Corte de prueba');
  expect(screen.queryByRole('button', { name: 'Ingresar' })).toBeNull();
  expect(screen.queryByText(/Crear cuenta/)).toBeNull();
  expect(screen.queryByRole('navigation')).toBeNull();
  expect(llamadas.some(l => l.ruta === '/auth/me')).toBe(false);
  expect(llamadas.some(l => l.ruta === '/publico/servicios')).toBe(true);
  expect(screen.getByRole('button', { name: 'Acceso del personal' })).toBeTruthy();
});

it('una cuenta cliente anterior no obtiene navegación del personal', async () => {
  identidad = cliente; render(<App />);
  fireEvent.click(screen.getByRole('button', { name: 'Acceso del personal' }));
  fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: cliente.email } });
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'clave-prueba' } });
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }));
  await screen.findByText(/Esta cuenta no tiene funciones del personal/);
  expect(screen.queryByRole('navigation')).toBeNull();
  expect(screen.queryByRole('button', { name: 'Mis turnos' })).toBeNull();
});
