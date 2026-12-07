import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { registrar } from '../api/autenticacion';
import { esCancelacion, mensajeError } from '../error';
import type { RegistroEntrada } from '../types';

export const datosVacios: RegistroEntrada = { nombre: '', apellido: '', celular: '', email: '', contrasena: '' };
export function limpiarRegistro(datos: RegistroEntrada): RegistroEntrada {
  return { ...datos, nombre: datos.nombre.trim(), apellido: datos.apellido.trim(), celular: datos.celular.trim(), email: datos.email.trim().toLowerCase() };
}
export function CamposRegistro({ datos, alCambiar, edicion = false }: {
  datos: RegistroEntrada; alCambiar: (datos: RegistroEntrada) => void; edicion?: boolean;
}) {
  return <>
    <div className="dos-columnas"><label>Nombre<input required maxLength={80} autoComplete="given-name" value={datos.nombre} onChange={e => alCambiar({ ...datos, nombre: e.target.value })} /></label>
      <label>Apellido<input required maxLength={80} autoComplete="family-name" value={datos.apellido} onChange={e => alCambiar({ ...datos, apellido: e.target.value })} /></label></div>
    <label>Celular<input type="tel" required maxLength={30} autoComplete="tel" value={datos.celular} onChange={e => alCambiar({ ...datos, celular: e.target.value })} /></label>
    <label>Correo electrónico<input type="email" required maxLength={254} autoComplete="email" value={datos.email} onChange={e => alCambiar({ ...datos, email: e.target.value })} /></label>
    <label>{edicion ? 'Nueva contraseña (opcional)' : 'Contraseña'}<input type="password" required={!edicion} minLength={8} maxLength={128} autoComplete="new-password" value={datos.contrasena} onChange={e => alCambiar({ ...datos, contrasena: e.target.value })} />
      <small>{edicion ? 'Dejá este campo vacío para conservar la actual.' : 'Entre 8 y 128 caracteres.'}</small></label>
  </>;
}

export default function Registro({ alVolver, alCrearse }: { alVolver: () => void; alCrearse: () => void }) {
  const [datos, setDatos] = useState({ ...datosVacios });
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const enviando = useRef(false);
  const control = useRef<AbortController | null>(null);
  useEffect(() => () => control.current?.abort(), []);
  async function enviar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    if (enviando.current) return;
    enviando.current = true; setOcupado(true); setError('');
    control.current = new AbortController();
    try { await registrar(limpiarRegistro(datos), control.current.signal); alCrearse(); }
    catch (error) { if (!esCancelacion(error)) setError(mensajeError(error)); }
    finally { enviando.current = false; setOcupado(false); setDatos(d => ({ ...d, contrasena: '' })); }
  }
  return <section className="panel registro"><p className="ceja">UN LUGAR PARA TU PRÓXIMO CORTE</p><h1>Creá tu cuenta</h1>
    <p>Usaremos tu correo para enviarte el código de confirmación de cada reserva.</p>
    <form onSubmit={enviar}><fieldset disabled={ocupado}><CamposRegistro datos={datos} alCambiar={setDatos} />
      <button className="primario ancho">{ocupado ? 'Creando cuenta…' : 'Crear cuenta'}</button></fieldset>
      {error && <p role="alert" className="error">{error}</p>}
    </form><button className="boton-texto" disabled={ocupado} onClick={alVolver}>Ya tengo cuenta · Ingresar</button>
  </section>;
}
