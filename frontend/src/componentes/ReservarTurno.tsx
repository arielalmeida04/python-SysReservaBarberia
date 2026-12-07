import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { consultarDisponibilidad, listarServicios, reservar } from '../api/turnos';
import { consultarReservaPublica, nuevaReferencia, reservarPublico } from '../api/turnos';
import { esCancelacion, falloApi, mensajeError } from '../error';
import type { Acceso, Horario, ReservaCreada, Servicio } from '../types';
import type { ContactoEntrada, ReservaPublica, ReservaPublicaEntrada } from '../types';
import SelectorHorario, { fechaLegible, fechaLocal, sumarDias } from './SelectorHorario';
import ConfirmarTurno from './ConfirmarTurno';

export function precioLegible(precio: number) {
  return new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS', maximumFractionDigits: 2 }).format(precio);
}

export const contactoVacio: ContactoEntrada = { nombre: '', celular: '', email: '' };
export function CamposContacto({ datos, alCambiar }: { datos: ContactoEntrada; alCambiar: (datos: ContactoEntrada) => void }) {
  return <>
    <label>Nombre<input autoComplete="name" required maxLength={161} value={datos.nombre} onChange={e => alCambiar({ ...datos, nombre: e.target.value })} /></label>
    <label>Celular<input type="tel" autoComplete="tel" required maxLength={30} value={datos.celular} onChange={e => alCambiar({ ...datos, celular: e.target.value })} /></label>
    <label>Correo electrónico<input type="email" autoComplete="email" required maxLength={254} value={datos.email} onChange={e => alCambiar({ ...datos, email: e.target.value })} /></label>
  </>;
}
export default function ReservarTurno({ acceso, alVerTurnos }: { acceso?: Acceso; alVerTurnos: () => void }) {
  const [servicios, setServicios] = useState<Servicio[]>([]);
  const [servicioId, setServicioId] = useState<number | null>(null);
  const [fecha, setFecha] = useState(fechaLocal);
  const [horarios, setHorarios] = useState<Horario[]>([]);
  const [horario, setHorario] = useState<Horario | null>(null);
  const [cargando, setCargando] = useState(true);
  const [cargandoServicios, setCargandoServicios] = useState(true);
  const [errorCatalogo, setErrorCatalogo] = useState('');
  const [errorHorarios, setErrorHorarios] = useState('');
  const [error, setError] = useState('');
  const [recarga, setRecarga] = useState(0);
  const [recargaCatalogo, setRecargaCatalogo] = useState(0);
  const [ocupado, setOcupado] = useState(false);
  const [creado, setCreado] = useState<ReservaCreada | null>(null);
  const [incierto, setIncierto] = useState(false);
  const [pasoDatos, setPasoDatos] = useState(false);
  const [datos, setDatos] = useState<ContactoEntrada>({ ...contactoVacio });
  const [creadoPublico, setCreadoPublico] = useState<ReservaPublica | null>(null);
  const solicitud = useRef<{ referencia: string; datos: ReservaPublicaEntrada } | null>(null);
  const enviando = useRef(false);
  const servicio = servicios.find(s => s.id === servicioId);

  useEffect(() => {
    const control = new AbortController();
    setCargandoServicios(true); setErrorCatalogo('');
    listarServicios(acceso, control.signal).then(lista => {
      if (control.signal.aborted) return;
      setServicios(lista); setServicioId(actual => lista.some(s => s.id === actual) ? actual : lista[0]?.id ?? null);
    }).catch(e => { if (!esCancelacion(e)) setErrorCatalogo(mensajeError(e)); })
      .finally(() => { if (!control.signal.aborted) setCargandoServicios(false); });
    return () => control.abort();
  }, [acceso, recargaCatalogo]);

  useEffect(() => {
    const control = new AbortController();
    setHorarios([]); setHorario(null); setErrorHorarios(''); setCargando(true);
    const hoy = fechaLocal();
    if (!fecha || fecha < hoy || fecha > sumarDias(hoy, 30)) {
      setErrorHorarios('Elegí una fecha desde hoy hasta dentro de 30 días.'); setCargando(false);
      return () => control.abort();
    }
    consultarDisponibilidad(acceso, fecha, false, control.signal).then(datos => {
      if (!control.signal.aborted) setHorarios(datos.franjas);
    }).catch(e => { if (!esCancelacion(e)) setErrorHorarios(mensajeError(e)); })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, fecha, recarga]);

  function cambiarFecha(nueva: string) { setHorario(null); setHorarios([]); setCargando(true); setFecha(nueva); setError(''); }

  async function enviar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    if (enviando.current || !servicio || !horario || cargando || creado || incierto) return;
    enviando.current = true; setOcupado(true); setError('');
    try {
      const seleccion = { fecha, franja_horaria_id: horario.franja_horaria_id, tipo_corte_id: servicio.id };
      if (acceso) setCreado(await reservar(acceso, seleccion));
      else {
        solicitud.current = { referencia: nuevaReferencia(), datos: { ...seleccion, nombre: datos.nombre.trim(), celular: datos.celular.trim(), email: datos.email.trim().toLowerCase() } };
        setCreadoPublico(await reservarPublico(solicitud.current.referencia, solicitud.current.datos));
      }
    } catch (error) {
      if (esCancelacion(error)) return;
      setError(mensajeError(error));
      const fallo = falloApi(error);
      if (fallo.estado === 409) { setHorario(null); setPasoDatos(false); setRecarga(n => n + 1); }
      if (fallo.estado === 404) setRecargaCatalogo(n => n + 1);
      if (!fallo.estado || fallo.estado >= 500) setIncierto(true);
    } finally { enviando.current = false; setOcupado(false); }
  }

  async function recuperar(reintentar: boolean) {
    if (!solicitud.current || enviando.current) return;
    enviando.current = true; setOcupado(true); setError('');
    try {
      const anterior = solicitud.current;
      const resultado = reintentar
        ? await reservarPublico(anterior.referencia, anterior.datos)
        : await consultarReservaPublica(anterior.referencia);
      setCreadoPublico(resultado); setIncierto(false);
    } catch (e) {
      setError(mensajeError(e));
      const fallo = falloApi(e);
      if (fallo.estado === 410 || (reintentar && fallo.estado === 409 && fallo.codigo !== 'referencia_utilizada')) {
        setIncierto(false); setPasoDatos(false); setHorario(null); setRecarga(n => n + 1); solicitud.current = null;
      }
    } finally { enviando.current = false; setOcupado(false); }
  }

  if (creadoPublico && solicitud.current) return <ConfirmarTurno referencia={solicitud.current.referencia} reservaPublica={creadoPublico} turno={creadoPublico} resumen={`${creadoPublico.servicio} · ${fechaLegible(creadoPublico.fecha)} · ${creadoPublico.hora}`} alVolver={alVerTurnos} />;
  if (creado) return <ConfirmarTurno acceso={acceso} turno={creado} resumen={`${servicio?.nombre ?? 'Servicio'} · ${fechaLegible(fecha)} · ${horario?.hora}`} alVolver={alVerTurnos} />;

  return <>
    <div className="encabezado-pagina encabezado-reserva"><h1>Reservá tu turno</h1></div>
    <ol className="progreso-reserva" aria-label="Pasos de la reserva"><li aria-current={!pasoDatos ? 'step' : undefined}><span>1</span>Horario</li><li aria-current={pasoDatos ? 'step' : undefined}><span>2</span>Datos</li><li><span>3</span>Confirmación</li></ol>
    <div className="reserva-layout reserva-cliente"><div className="columna-reserva panel panel-reserva">
      <section className="catalogo-reserva" aria-label="Tu servicio">
        {cargandoServicios ? <p role="status">Cargando servicios…</p> : errorCatalogo ? <><p className="error" role="alert">{errorCatalogo}</p><button onClick={() => setRecargaCatalogo(n => n + 1)}>Volver a cargar</button></> : servicios.length === 0 ? <p className="vacio">Todavía no hay servicios disponibles. Volvé a consultar más tarde.</p> :
          <fieldset className="servicios" disabled={ocupado || incierto || pasoDatos}><legend className="sr-only">Seleccionar servicio</legend>{servicios.map(s => <label className={`servicio-opcion ${servicioId === s.id ? 'seleccionado' : ''}`} key={s.id}>
            <input type="radio" name="servicio" checked={servicioId === s.id} onChange={() => setServicioId(s.id)} />
            <img className="icono-servicio" src="https://upload.wikimedia.org/wikipedia/commons/7/74/Scissors_icon_black.svg" alt="" width="34" height="34" referrerPolicy="no-referrer" /><span className="servicio-datos"><strong>{s.nombre}</strong><small>30 min · {s.genero === 'UNISEX' ? 'Unisex' : s.genero === 'MASCULINO' ? 'Masculino' : 'Femenino'}</small></span><strong className="precio">{precioLegible(s.precio)}</strong>
          </label>)}</fieldset>}
      </section>
      {!pasoDatos ? <SelectorHorario fecha={fecha} horarios={horarios} seleccionado={horario} cargando={cargando} error={errorHorarios} bloqueado={ocupado || incierto} alFecha={cambiarFecha} alHorario={setHorario} alActualizar={() => { setHorario(null); setRecarga(n => n + 1); }} /> :
        <section className="datos-reserva"><h2>Tus datos</h2><p>Te enviaremos un código al correo para confirmar este turno.</p>
          <form id="datos-reserva" onSubmit={enviar}><fieldset disabled={ocupado || incierto}><CamposContacto datos={datos} alCambiar={setDatos} /></fieldset></form>
          <p className="nota">Confirmar el correo no verifica la titularidad del celular.</p>
          <button disabled={ocupado || incierto} onClick={() => setPasoDatos(false)}>Cambiar día u horario</button>
        </section>}
      <div className="mensajes-reserva">
        <p className="nota">Te enviaremos un código por correo para confirmar. Hasta 2 turnos activos futuros por cliente.</p>
        {error && <p className="error" role="alert">{error}</p>}
        {incierto && (acceso ? <button className="ancho" onClick={alVerTurnos}>Consultar Mis turnos</button> :
          <div className="acciones"><p className="aviso">Conservamos la referencia de esta solicitud. No cambies los datos ni cierres esta pestaña hasta comprobar el resultado.</p><button disabled={ocupado} onClick={() => void recuperar(false)}>Consultar estado</button><button disabled={ocupado} onClick={() => void recuperar(true)}>Reintentar la misma solicitud</button></div>)}
      </div>
    </div><aside className="panel resumen"><h2>Tu reserva</h2>
      <dl><div className="resumen-servicio"><dt className="sr-only">Servicio</dt><dd>{servicio?.nombre ?? 'Elegí un servicio'}</dd></div><div><dt>Día</dt><dd>{fecha ? fechaLegible(fecha) : 'Elegí una fecha'}</dd></div><div><dt>Horario</dt><dd>{horario ? `${horario.hora} · 30 min` : 'Elegí un horario'}</dd></div></dl>
      <p className="resumen-compacto">{fecha ? `${fechaLegible(fecha).slice(0, 3)} ${Number(fecha.slice(-2))}` : 'Elegí una fecha'} · {horario?.hora ?? 'Sin horario'}</p>
      <div className="total"><span>Total</span><strong>{servicio ? precioLegible(servicio.precio) : '—'}</strong></div>
      <p className="nota">Pago en la barbería</p>
      {acceso ? <form onSubmit={enviar}><button className="primario ancho" disabled={ocupado || !servicio || !horario || cargando || cargandoServicios || !!errorCatalogo || incierto}>{ocupado ? 'Reservando…' : 'Reservar turno'}</button></form> :
        pasoDatos ? <button form="datos-reserva" type="submit" className="primario ancho" disabled={ocupado || incierto || !horario || !servicio}>{ocupado ? 'Enviando…' : 'Enviar solicitud'}</button> :
          <button className="primario ancho" disabled={!servicio || !horario || cargando || cargandoServicios || !!errorCatalogo || incierto} onClick={() => setPasoDatos(true)}>Continuar <span aria-hidden="true">→</span></button>}
    </aside></div>
  </>;
}
