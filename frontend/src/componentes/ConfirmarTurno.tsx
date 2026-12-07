import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { confirmarTurno, reenviarCodigo } from '../api/turnos';
import { confirmarPublico, consultarReservaPublica, reenviarPublico } from '../api/turnos';
import { esCancelacion, falloApi, mensajeError } from '../error';
import type { Acceso, ReservaCreada, ReservaPublica } from '../types';
import { zonaBarberia } from './SelectorHorario';

export default function ConfirmarTurno({ acceso, referencia, reservaPublica, turno, resumen, alVolver }: {
  acceso?: Acceso; referencia?: string; reservaPublica?: ReservaPublica;
  turno: Pick<ReservaCreada, 'id' | 'vence_en'> & { correo_enviado?: boolean };
  resumen: string; alVolver: () => void;
}) {
  const [codigo, setCodigo] = useState('');
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState(turno.correo_enviado === false ? 'Tu reserva fue creada, pero no pudimos enviar el correo. Podés reenviar el código cuando se habilite.' : 'Ingresá el código de 6 dígitos que te enviamos por correo. Revisá también spam.');
  const [ahora, setAhora] = useState(Date.now);
  const [vence, setVence] = useState(turno.vence_en);
  const [reenvioDesde, setReenvioDesde] = useState(() => reservaPublica?.reenviar_desde ? Date.parse(reservaPublica.reenviar_desde) : turno.correo_enviado === undefined ? 0 : Date.now() + 60000);
  const [ocupado, setOcupado] = useState(false);
  const [confirmado, setConfirmado] = useState(reservaPublica?.estado === 'confirmado');
  const [cerrado, setCerrado] = useState(!!reservaPublica && !['pendiente', 'confirmado'].includes(reservaPublica.estado));
  const [incierto, setIncierto] = useState(false);
  const enviando = useRef(false);
  useEffect(() => { const id = window.setInterval(() => setAhora(Date.now()), 1000); return () => clearInterval(id); }, []);
  const segundos = Math.max(0, Math.ceil((Date.parse(vence) - ahora) / 1000));
  const espera = Math.max(0, Math.ceil((reenvioDesde - ahora) / 1000));

  async function operar(reenviar: boolean) {
    if (enviando.current || segundos <= 0 || cerrado || confirmado || incierto) return;
    enviando.current = true; setOcupado(true); setError('');
    try {
      if (reenviar) {
        const resultado = acceso ? await reenviarCodigo(acceso, turno.id) : await reenviarPublico(referencia!);
        const instante = Date.now();
        setVence(resultado.vence_en); setCodigo(''); setAhora(instante); setReenvioDesde('reenviar_desde' in resultado && resultado.reenviar_desde ? Date.parse(String(resultado.reenviar_desde)) : instante + 60000);
        setMensaje(resultado.correo_enviado ? 'Enviamos un código nuevo. El anterior dejó de ser válido; el plazo original se mantiene.' : 'El turno sigue creado, pero falló el envío. Esperá un minuto para volver a intentar.');
      } else {
        const resultado = acceso ? await confirmarTurno(acceso, turno.id, codigo) : await confirmarPublico(referencia!, codigo);
        if (resultado.estado !== 'confirmado') throw new Error('El turno todavía no está confirmado. Consultá su estado.');
        setConfirmado(true); setCodigo('');
      }
    } catch (error) {
      if (esCancelacion(error)) return;
      setError(mensajeError(error));
      const fallo = falloApi(error);
      if (fallo.estado === 429) { const instante = Date.now(); setAhora(instante); setReenvioDesde(instante + (fallo.espera ?? 60) * 1000); }
      if (fallo.estado === 409 || fallo.estado === 404 || fallo.estado === 410) setCerrado(true);
      if (!acceso && (!fallo.estado || fallo.estado >= 500)) { setIncierto(true); setCodigo(''); }
    } finally { enviando.current = false; setOcupado(false); }
  }
  function enviar(e: SubmitEvent<HTMLFormElement>) { e.preventDefault(); void operar(false); }

  async function recuperar() {
    if (!referencia || enviando.current) return;
    enviando.current = true; setOcupado(true); setError('');
    try {
      const actual = await consultarReservaPublica(referencia);
      setConfirmado(actual.estado === 'confirmado');
      setCerrado(!['pendiente', 'confirmado'].includes(actual.estado));
      setVence(actual.vence_en); setReenvioDesde(actual.reenviar_desde ? Date.parse(actual.reenviar_desde) : 0);
      setMensaje(actual.estado === 'pendiente' ? 'La reserva sigue pendiente. Ingresá el último código recibido para confirmarla.' : '');
      setIncierto(false);
    } catch (e) { setError(mensajeError(e)); if (falloApi(e).estado === 410) { setCerrado(true); setIncierto(false); } }
    finally { enviando.current = false; setOcupado(false); }
  }

  return <section className="panel confirmacion"><p className="ceja">{confirmado ? 'RESERVA CONFIRMADA' : 'PASO 3 · CONFIRMACIÓN'}</p>
    <h1>{confirmado ? 'Tu turno está confirmado' : 'Confirmá tu reserva'}</h1><p className="resumen-linea">{resumen}</p>
    {reservaPublica && <dl className="datos-confirmados"><div><dt>Nombre</dt><dd>{reservaPublica.nombre}</dd></div><div><dt>Correo</dt><dd>{reservaPublica.email}</dd></div><div><dt>Celular informado</dt><dd>{reservaPublica.celular}</dd></div><div><dt>Precio actual del servicio</dt><dd>{new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS' }).format(reservaPublica.precio)}</dd></div></dl>}
    {confirmado ? <><p role="status" className="exito">La reserva #{turno.id} quedó confirmada.</p><p>{acceso ? 'El pago se realiza en la barbería. Podés consultar tus turnos o solicitar una cancelación desde Mis turnos.' : 'Te esperamos en la barbería. El pago se realiza en el local. Guardá este resumen.'}</p></> : <>
      <p className="aviso" role="status">{mensaje}</p>
      {segundos > 0 && !cerrado ? <>
        <p>Confirmá antes de las <strong>{new Intl.DateTimeFormat('es-AR', { timeZone: zonaBarberia, hour: '2-digit', minute: '2-digit', second: '2-digit' }).format(new Date(vence))}</strong>.</p>
        <p className="contador">Tiempo restante: {Math.floor(segundos / 60)}:{String(segundos % 60).padStart(2, '0')}</p>
        <form onSubmit={enviar}><fieldset disabled={ocupado || incierto}><label>Código de confirmación<input className="codigo" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" minLength={6} maxLength={6} required value={codigo} onChange={e => setCodigo(e.target.value.replace(/\D/g, ''))} /></label>
          <button className="primario ancho">{ocupado ? 'Procesando…' : 'Confirmar turno'}</button></fieldset></form>
        <button className="boton-texto" disabled={ocupado || incierto || espera > 0} onClick={() => void operar(true)}>{espera > 0 ? `Reenviar en ${espera} s` : 'Reenviar código'}</button>
        <p className="nota">El código vence a los 10 minutos o al inicio del turno. Hay un máximo de 5 intentos fallidos.</p>
      </> : <p className="aviso">{cerrado ? 'Este turno ya no admite esta operación.' : acceso ? 'Terminó el plazo para confirmar. Consultá tus turnos antes de tomar otro horario.' : 'Terminó el plazo para confirmar. Podés volver a consultar los horarios disponibles.'}</p>}
      {incierto && <button disabled={ocupado} onClick={() => void recuperar()}>Consultar estado de la reserva</button>}
      {error && <p className="error" role="alert">{error}</p>}
    </>}
    {(acceso || confirmado || cerrado || segundos <= 0) && <button disabled={ocupado} onClick={alVolver}>{acceso ? 'Ver mis turnos' : 'Reservar otro turno'}</button>}
  </section>;
}
