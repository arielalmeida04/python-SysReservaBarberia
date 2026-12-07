import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { ingresar } from '../api/autenticacion';
import { esCancelacion, falloApi, mensajeError } from '../error';

export default function Login({ alIngresar, alVolver, aviso }: {
  alIngresar: (token: string) => void; alVolver: () => void; aviso: string;
}) {
  const [email, setEmail] = useState('');
  const [contrasena, setContrasena] = useState('');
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
    try { alIngresar(await ingresar(email, contrasena, control.current.signal)); }
    catch (error) {
      if (!esCancelacion(error)) setError(falloApi(error).estado === 401 ? 'El correo o la contraseña son incorrectos.' : mensajeError(error));
    } finally { enviando.current = false; setOcupado(false); setContrasena(''); }
  }

  return <div className="acceso-layout">
    <section className="bienvenida"><h1>Acceso del personal</h1>
      <p>Ingresá con tu cuenta para trabajar con la agenda y las funciones que tenés autorizadas.</p>
      <p className="nota">Para reservar como cliente no necesitás una cuenta.</p>
    </section>
    <section className="panel panel-acceso"><p className="ceja">DUEÑO Y RECEPCIÓN</p><h2>Ingresá a tu cuenta</h2>
      {aviso && <p className="aviso" role="status">{aviso}</p>}
      <form onSubmit={enviar}>
        <fieldset disabled={ocupado}>
          <label>Correo electrónico<input type="email" autoComplete="username" maxLength={254} required value={email} onChange={e => setEmail(e.target.value)} placeholder="tu@correo.com" /></label>
          <label>Contraseña<input type="password" autoComplete="current-password" maxLength={128} required value={contrasena} onChange={e => setContrasena(e.target.value)} /></label>
          <button className="primario ancho">{ocupado ? 'Ingresando…' : 'Ingresar'}</button>
        </fieldset>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
      <div className="pie-formulario"><button className="boton-texto" disabled={ocupado} onClick={alVolver}>Volver a reservar</button></div>
    </section>
  </div>;
}
