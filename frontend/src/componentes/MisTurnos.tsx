import { useEffect, useRef, useState } from 'react';
import { listarServicios, misTurnos, solicitarCancelacion } from '../api/turnos';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, EstadoTurno, MisTurnosSalida, Servicio, Turno } from '../types';
import ConfirmarTurno from './ConfirmarTurno';
import { esFuturo, fechaLegible } from './SelectorHorario';

export const nombresEstados: Record<EstadoTurno, string> = {
  pendiente: 'Pendiente de confirmar', confirmado: 'Confirmado', cancelacion_solicitada: 'Cancelación solicitada', cancelado: 'Cancelado', vencido: 'Vencido',
};
export function Estado({ estado }: { estado: EstadoTurno }) { return <span className={`estado estado-${estado}`}>{nombresEstados[estado] ?? estado}</span>; }
export function estadoVisible(turno: Turno, ahora = Date.now()): EstadoTurno {
  return turno.estado === 'pendiente' && Date.parse(turno.vence_en) <= ahora ? 'vencido' : turno.estado;
}

export default function MisTurnos({ acceso, alReservar }: { acceso: Acceso; alReservar: () => void }) {
  const [datos, setDatos] = useState<MisTurnosSalida | null>(null);
  const [servicios, setServicios] = useState<Servicio[]>([]);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const [cargando, setCargando] = useState(true);
  const [vista, setVista] = useState<'proximos' | 'historial'>('proximos');
  const [confirmar, setConfirmar] = useState<Turno | null>(null);
  const [solicitar, setSolicitar] = useState<number | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [ahora, setAhora] = useState(Date.now);
  const enviando = useRef(false);
  useEffect(() => { const id = window.setInterval(() => setAhora(Date.now()), 1000); return () => clearInterval(id); }, []);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError(''); setDatos(null);
    Promise.all([misTurnos(acceso, control.signal), listarServicios(acceso, control.signal)]).then(([turnos, catalogo]) => {
      if (control.signal.aborted) return;
      setDatos(turnos); setServicios(catalogo);
    }).catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); })
      .finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  async function cancelar(id: number) {
    if (enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await solicitarCancelacion(acceso, id); setSolicitar(null); setMensaje('Solicitud enviada. El turno conserva su lugar hasta que el personal acepte la cancelación.'); setRecarga(n => n + 1); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  const nombreServicio = (id: number) => servicios.find(s => s.id === id)?.nombre ?? `Servicio #${id}`;
  if (confirmar) return <ConfirmarTurno acceso={acceso} turno={confirmar} resumen={`${nombreServicio(confirmar.tipo_corte_id)} · ${fechaLegible(confirmar.fecha)} · ${confirmar.hora}`} alVolver={() => { setConfirmar(null); setRecarga(n => n + 1); }} />;
  const todos = datos ? [...datos.proximos, ...datos.historial] : [];
  const lista = todos.filter(t => esFuturo(t.fecha, t.hora, new Date(ahora)) === (vista === 'proximos')).sort((a, b) => (`${a.fecha}${a.hora}`).localeCompare(`${b.fecha}${b.hora}`) * (vista === 'proximos' ? 1 : -1));
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">TU AGENDA PERSONAL</p><h1>Mis turnos</h1><p>Todo listo para tu próxima visita.</p></div><button className="primario" onClick={alReservar}>Reservar un turno</button></div>
    <div className="barra-filtros"><div className="segmentado" aria-label="Vista de turnos"><button aria-pressed={vista === 'proximos'} onClick={() => { setVista('proximos'); setSolicitar(null); }}>Próximos</button><button aria-pressed={vista === 'historial'} onClick={() => { setVista('historial'); setSolicitar(null); }}>Historial</button></div><button disabled={cargando || ocupado} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p className="error" role="alert">{error}</p>}{mensaje && <p className="exito" role="status">{mensaje}</p>}
    {cargando ? <p role="status">Cargando tus turnos…</p> : datos && <div className="lista-turnos">{lista.length === 0 && <div className="panel vacio"><h2>{vista === 'proximos' ? 'Todavía no tenés próximos turnos' : 'Tu historial está vacío'}</h2><p>Acá vas a encontrar tus reservas y sus estados.</p></div>}
      {lista.map(t => { const estado = estadoVisible(t, ahora); return <article className="panel tarjeta-turno" key={t.id}>
        <div className="hora-grande">{t.hora}<small>{fechaLegible(t.fecha)}</small></div><div><h2>{nombreServicio(t.tipo_corte_id)}</h2><Estado estado={estado} />{t.detalle && <p>{t.detalle}</p>}
          {estado === 'cancelacion_solicitada' && <p className="nota">{vista === 'proximos' ? 'La solicitud está pendiente de resolución. Tu lugar sigue reservado.' : 'La solicitud quedó sin resolver antes del inicio.'}</p>}</div>
        <div className="acciones">{vista === 'proximos' && estado === 'pendiente' && <button className="primario" onClick={() => setConfirmar(t)}>Confirmar con código</button>}
          {vista === 'proximos' && estado === 'confirmado' && <button disabled={ocupado} onClick={() => setSolicitar(t.id)}>Solicitar cancelación</button>}</div>
        {solicitar === t.id && <div className="confirmar-accion"><p>¿Solicitar la cancelación de este turno? El personal debe aceptarla para liberar el horario.</p><div className="acciones"><button className="peligro" disabled={ocupado} onClick={() => void cancelar(t.id)}>{ocupado ? 'Enviando…' : 'Sí, solicitar cancelación'}</button><button disabled={ocupado} onClick={() => setSolicitar(null)}>Volver</button></div></div>}
      </article>; })}
    </div>}
    {vista === 'historial' && <p className="nota">El historial conserva el estado de la reserva. «Confirmado» no indica que el turno haya sido atendido.</p>}
  </>;
}
