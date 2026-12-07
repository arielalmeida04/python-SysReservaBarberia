import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { crearPresencial, listarClientes } from '../api/administracion';
import { consultarDisponibilidad, listarServicios } from '../api/turnos';
import { esCancelacion, falloApi, mensajeError } from '../error';
import type { Acceso, Horario, ResultadoTurno, Servicio, Cliente } from '../types';
import SelectorHorario, { fechaLegible, fechaLocal, sumarDias } from './SelectorHorario';
import { precioLegible } from './ReservarTurno';

export default function TurnoPresencial({ acceso, esDueno, clienteInicial, alAgenda }: {
  acceso: Acceso; esDueno: boolean; clienteInicial: Cliente | null; alAgenda: () => void;
}) {
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [clienteId, setClienteId] = useState<number | null>(clienteInicial?.id ?? null);
  const [busqueda, setBusqueda] = useState('');
  const [servicios, setServicios] = useState<Servicio[]>([]);
  const [servicioId, setServicioId] = useState<number | null>(null);
  const [fecha, setFecha] = useState(fechaLocal);
  const [horarios, setHorarios] = useState<Horario[]>([]);
  const [horario, setHorario] = useState<Horario | null>(null);
  const [detalle, setDetalle] = useState('');
  const [cargando, setCargando] = useState(true);
  const [cargandoDatos, setCargandoDatos] = useState(true);
  const [error, setError] = useState('');
  const [errorDatos, setErrorDatos] = useState('');
  const [errorHorarios, setErrorHorarios] = useState('');
  const [recarga, setRecarga] = useState(0);
  const [recargaDatos, setRecargaDatos] = useState(0);
  const [ocupado, setOcupado] = useState(false);
  const [resultado, setResultado] = useState<ResultadoTurno | null>(null);
  const [incierto, setIncierto] = useState(false);
  const enviando = useRef(false);
  useEffect(() => {
    const control = new AbortController(); setCargandoDatos(true); setErrorDatos('');
    Promise.all([listarClientes(acceso, esDueno, control.signal), listarServicios(acceso, control.signal)]).then(([usuarios, catalogo]) => {
      if (control.signal.aborted) return;
      setClientes(usuarios); setServicios(catalogo); setServicioId(catalogo[0]?.id ?? null);
    }).catch(e => { if (!esCancelacion(e)) setErrorDatos(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargandoDatos(false); });
    return () => control.abort();
  }, [acceso, esDueno, recargaDatos]);
  useEffect(() => {
    const control = new AbortController(); setHorarios([]); setHorario(null); setErrorHorarios(''); setCargando(true);
    const hoy = fechaLocal();
    if (!fecha || fecha < hoy || fecha > sumarDias(hoy, 30)) { setErrorHorarios('Elegí una fecha desde hoy hasta dentro de 30 días.'); setCargando(false); return () => control.abort(); }
    consultarDisponibilidad(acceso, fecha, true, control.signal).then(d => { if (!control.signal.aborted) setHorarios(d.franjas); })
      .catch(e => { if (!esCancelacion(e)) setErrorHorarios(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, fecha, recarga]);
  const cliente = clientes.find(c => c.id === clienteId);
  const servicio = servicios.find(s => s.id === servicioId);
  async function enviar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    if (enviando.current || !cliente || !servicio || !horario || cargando || incierto || resultado) return;
    enviando.current = true; setOcupado(true); setError('');
    try { setResultado(await crearPresencial(acceso, { cliente_id: cliente.id, tipo_corte_id: servicio.id, franja_horaria_id: horario.franja_horaria_id, fecha, ...(detalle.trim() ? { detalle: detalle.trim() } : {}) })); }
    catch (e) {
      if (esCancelacion(e)) return;
      setError(mensajeError(e)); const fallo = falloApi(e);
      if (fallo.estado === 409) { setHorario(null); setRecarga(n => n + 1); }
      if (!fallo.estado || fallo.estado >= 500) setIncierto(true);
    } finally { enviando.current = false; setOcupado(false); }
  }
  if (resultado) return <section className="panel confirmacion"><p className="ceja">RESERVA PRESENCIAL</p><h1>Turno confirmado</h1><p role="status" className="exito">Se creó el turno #{resultado.id} para {cliente?.nombre}.</p><p>{servicio?.nombre} · {fechaLegible(fecha)} · {horario?.hora}</p><p>No necesita código de verificación. El pago se realiza en la barbería.</p><button className="primario" onClick={alAgenda}>Volver a la agenda</button></section>;
  const filtrados = clientes.filter(c => c.id === clienteId || `${c.nombre} ${c.email} ${c.celular}`.toLowerCase().includes(busqueda.trim().toLowerCase()));
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">ATENCIÓN PRESENCIAL</p><h1>Cargar un turno</h1><p>La reserva queda confirmada directamente.</p></div><button onClick={alAgenda}>Ver agenda</button></div>
    <div className="reserva-layout"><div className="columna-reserva"><section className="panel"><h2>Cliente y servicio</h2>
      {cargandoDatos ? <p role="status">Cargando clientes y servicios…</p> : errorDatos ? <><p className="error" role="alert">{errorDatos}</p><button onClick={() => setRecargaDatos(n => n + 1)}>Volver a cargar</button></> : <fieldset disabled={ocupado}>
        <label>Buscar cliente<input type="search" value={busqueda} onChange={e => setBusqueda(e.target.value)} /></label>
        <label>Cliente<select value={clienteId ?? ''} onChange={e => setClienteId(Number(e.target.value) || null)}><option value="">Elegí un cliente</option>{filtrados.map(c => <option key={c.id} value={c.id}>{c.nombre} · {c.email}</option>)}</select></label>
        {!clientes.length && <p className="vacio">No hay clientes disponibles. Registrá uno desde Clientes.</p>}
        <label>Servicio<select value={servicioId ?? ''} onChange={e => setServicioId(Number(e.target.value) || null)}><option value="" disabled>Elegí un servicio</option>{servicios.map(s => <option key={s.id} value={s.id}>{s.nombre} · {precioLegible(s.precio)}</option>)}</select></label>
        {!servicios.length && <p className="vacio">No hay servicios disponibles.</p>}
        <label>Observación (opcional)<textarea maxLength={500} value={detalle} onChange={e => setDetalle(e.target.value)} /></label>
      </fieldset>}
    </section><SelectorHorario fecha={fecha} horarios={horarios} seleccionado={horario} cargando={cargando} error={errorHorarios} bloqueado={ocupado} alFecha={f => { setHorario(null); setHorarios([]); setCargando(true); setFecha(f); }} alHorario={setHorario} alActualizar={() => { setHorario(null); setRecarga(n => n + 1); }} /></div>
      <aside className="panel resumen"><p className="ceja">REVISÁ LOS DATOS</p><h2>Resumen del turno</h2><dl><div><dt>Cliente</dt><dd>{cliente ? `${cliente.nombre}` : 'Sin seleccionar'}</dd></div><div><dt>Servicio</dt><dd>{servicio?.nombre ?? 'Sin seleccionar'}</dd></div><div><dt>Día y hora</dt><dd>{fecha && fechaLegible(fecha)} · {horario?.hora ?? 'Sin horario'}</dd></div></dl><div className="total"><span>Precio actual</span><strong>{servicio ? precioLegible(servicio.precio) : '—'}</strong></div><p className="nota">Pago en la barbería. La reserva presencial no envía un código.</p>
        <form onSubmit={enviar}><button className="primario ancho" disabled={ocupado || cargando || cargandoDatos || !!errorDatos || !cliente || !servicio || !horario || incierto}>{ocupado ? 'Guardando…' : 'Confirmar turno presencial'}</button></form>{error && <p className="error" role="alert">{error}</p>}{incierto && <button onClick={alAgenda}>Consultar agenda antes de repetir</button>}
      </aside></div>
  </>;
}
