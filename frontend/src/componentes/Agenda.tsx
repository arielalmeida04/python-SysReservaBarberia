import { useEffect, useRef, useState } from 'react';
import { consultarAgenda, resolverTurno } from '../api/administracion';
import { listarServicios } from '../api/turnos';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Servicio, TurnoAgenda } from '../types';
import { Estado, estadoVisible } from './MisTurnos';
import { esFuturo, fechaLegible, fechaLocal, sumarDias } from './SelectorHorario';

export default function Agenda({ acceso, alPresencial }: { acceso: Acceso; alPresencial?: () => void }) {
  const [fecha, setFecha] = useState(fechaLocal);
  const [turnos, setTurnos] = useState<TurnoAgenda[]>([]);
  const [servicios, setServicios] = useState<Servicio[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const [soloSolicitudes, setSoloSolicitudes] = useState(false);
  const [accion, setAccion] = useState<{ turno: TurnoAgenda; tipo: 'cancelar' | 'rechazar-cancelacion' } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [ahora, setAhora] = useState(Date.now);
  const enviando = useRef(false);
  useEffect(() => { const id = window.setInterval(() => setAhora(Date.now()), 1000); return () => clearInterval(id); }, []);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError(''); setTurnos([]); setAccion(null);
    if (!fecha) { setCargando(false); return () => control.abort(); }
    Promise.all([consultarAgenda(acceso, fecha, control.signal), listarServicios(acceso, control.signal)]).then(([agenda, catalogo]) => {
      if (control.signal.aborted) return;
      setTurnos(agenda.turnos); setServicios(catalogo);
    }).catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, fecha, recarga]);
  async function ejecutar() {
    if (!accion || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await resolverTurno(acceso, accion.turno.id, accion.tipo); setMensaje(accion.tipo === 'cancelar' ? 'Turno cancelado.' : 'Solicitud rechazada. El turno continúa confirmado.'); setAccion(null); setRecarga(n => n + 1); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  const lista = turnos.filter(t => !soloSolicitudes || (t.estado === 'cancelacion_solicitada' && esFuturo(t.fecha, t.hora, new Date(ahora))));
  return <>
    <div className="encabezado-pagina encabezado-agenda"><div><h1 aria-label="Agenda">Agenda del día</h1><p>Turnos, clientes y solicitudes en un solo lugar.</p></div>{alPresencial && <button className="primario" onClick={alPresencial}>+ Turno presencial</button>}</div>
    <div className="barra-filtros filtros-agenda"><div className="acciones fecha-agenda"><button aria-label="Día anterior" disabled={!fecha || ocupado} onClick={() => setFecha(sumarDias(fecha, -1))}>‹</button><label>Fecha de agenda<input type="date" value={fecha} disabled={ocupado} onChange={e => setFecha(e.target.value)} /></label><button aria-label="Día siguiente" disabled={!fecha || ocupado} onClick={() => setFecha(sumarDias(fecha, 1))}>›</button></div>
      <div className="filtro-solicitudes"><button aria-pressed={!soloSolicitudes} onClick={() => setSoloSolicitudes(false)}>Todos</button><label className={`check ${soloSolicitudes ? 'seleccionado' : ''}`}><input type="checkbox" checked={soloSolicitudes} onChange={e => setSoloSolicitudes(e.target.checked)} />Solo solicitudes pendientes</label></div><button className="actualizar-agenda boton-texto" disabled={cargando || ocupado || !fecha} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p role="alert" className="error">{error}</p>}{mensaje && <p role="status" className="exito">{mensaje}</p>}
    {accion && <section className="panel confirmar-accion" aria-label="Confirmar acción sobre turno"><h2>{accion.tipo === 'cancelar' ? 'Cancelar este turno' : 'Rechazar la solicitud'}</h2><p>{accion.turno.cliente.nombre} {accion.turno.cliente.apellido} · {fechaLegible(accion.turno.fecha)} · {accion.turno.hora}</p><p>{accion.tipo === 'cancelar' ? 'Se cancelará la reserva y se liberará el cupo. Esta acción no se puede deshacer.' : 'El turno volverá a confirmado y conservará su lugar.'}</p><div className="acciones"><button disabled={ocupado} className="peligro" onClick={() => void ejecutar()}>{ocupado ? 'Guardando…' : 'Confirmar acción'}</button><button disabled={ocupado} onClick={() => setAccion(null)}>Volver</button></div></section>}
    {cargando ? <p role="status">Cargando agenda…</p> : <div className="panel tabla-panel"><table className="agenda"><caption>{fecha ? fechaLegible(fecha) : 'Elegí una fecha'}</caption><thead><tr><th>Hora</th><th>Cliente</th><th>Servicio</th><th>Estado</th><th>Acciones</th></tr></thead><tbody>
      {lista.map(t => { const estado = estadoVisible(t, ahora); const futuro = esFuturo(t.fecha, t.hora, new Date(ahora)); return <tr key={t.id} className={estado === 'cancelacion_solicitada' ? 'solicitud' : undefined}>
        <td data-titulo="Hora"><strong className="hora-agenda">{t.hora}</strong></td><td data-titulo="Cliente"><strong>{t.cliente.nombre} {t.cliente.apellido}</strong><small>{t.cliente.celular}</small></td><td data-titulo="Servicio">{servicios.find(s => s.id === t.tipo_corte_id)?.nombre ?? `Servicio #${t.tipo_corte_id}`}{t.detalle && <small>{t.detalle}</small>}</td><td data-titulo="Estado"><Estado estado={estado} /></td>
        <td data-titulo="Acciones"><div className="acciones">{futuro && ['pendiente', 'confirmado', 'cancelacion_solicitada'].includes(estado) && <button disabled={ocupado} onClick={() => setAccion({ turno: t, tipo: 'cancelar' })}>{estado === 'cancelacion_solicitada' ? 'Aceptar cancelación' : 'Cancelar'}</button>}{futuro && estado === 'cancelacion_solicitada' && <button disabled={ocupado} onClick={() => setAccion({ turno: t, tipo: 'rechazar-cancelacion' })}>Rechazar</button>}{(!futuro || ['cancelado', 'vencido'].includes(estado)) && <span className="muted">Sin acciones</span>}</div></td>
      </tr>; })}
    </tbody></table>{!lista.length && <p className="vacio">{soloSolicitudes ? 'No hay solicitudes pendientes de acción para esta fecha.' : 'No hay turnos para esta fecha.'}</p>}</div>}
    <p className="nota">La agenda conserva los estados de las reservas. Un turno confirmado no indica asistencia.</p>
  </>;
}
