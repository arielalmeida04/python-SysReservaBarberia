import type { Horario } from '../types';

export const zonaBarberia = 'America/Argentina/Cordoba';
export function fechaLocal(instante = new Date()): string {
  const partes = new Intl.DateTimeFormat('en-CA', { timeZone: zonaBarberia, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instante);
  return ['year', 'month', 'day'].map(tipo => partes.find(p => p.type === tipo)!.value).join('-');
}
export function sumarDias(fecha: string, cantidad: number): string {
  const [ano, mes, dia] = fecha.split('-').map(Number);
  return new Date(Date.UTC(ano, mes - 1, dia + cantidad)).toISOString().slice(0, 10);
}
export function fechaLegible(fecha: string): string {
  const [ano, mes, dia] = fecha.split('-').map(Number);
  return new Intl.DateTimeFormat('es-AR', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' }).format(new Date(Date.UTC(ano, mes - 1, dia)));
}
// Compara fechas civiles en la misma zona; nunca interpreta YYYY-MM-DD como fecha local del equipo.
export function esFuturo(fecha: string, hora: string, ahora = new Date()): boolean {
  const horaLocal = new Intl.DateTimeFormat('en-GB', { timeZone: zonaBarberia, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(ahora);
  return `${fecha} ${hora}` > `${fechaLocal(ahora)} ${horaLocal}`;
}

export default function SelectorHorario({ fecha, horarios, seleccionado, cargando, error, bloqueado = false, alFecha, alHorario, alActualizar }: {
  fecha: string; horarios: Horario[]; seleccionado: Horario | null; cargando: boolean; error: string; bloqueado?: boolean;
  alFecha: (fecha: string) => void; alHorario: (horario: Horario) => void; alActualizar: () => void;
}) {
  const hoy = fechaLocal();
  const ultimoDia = sumarDias(hoy, 30);
  const inicioDias = fecha && fecha >= hoy && fecha <= ultimoDia ? (fecha > sumarDias(hoy, 26) ? sumarDias(hoy, 26) : fecha) : hoy;
  const dias = Array.from({ length: 5 }, (_, i) => sumarDias(inicioDias, i));
  return <section className="panel selector-horario" aria-busy={cargando}>
    <div className="titulo-paso"><h2>Día y horario</h2></div>
    <div className="barra-fecha">
      <p className="mes-elegido">{fecha ? new Intl.DateTimeFormat('es-AR', { timeZone: 'UTC', month: 'long', year: 'numeric' }).format(new Date(`${fecha}T12:00:00Z`)) : 'Elegí una fecha'}</p>
      <label className="elegir-fecha"><span className="sr-only">Día del turno</span><input type="date" min={hoy} max={ultimoDia} value={fecha} disabled={bloqueado} required onChange={e => alFecha(e.target.value)} /></label>
      <button type="button" className="actualizar-horarios" aria-label="Actualizar" title="Actualizar horarios" disabled={cargando || bloqueado || !fecha} onClick={alActualizar}><span aria-hidden="true">↻</span></button>
    </div>
    <div className="dias-rapidos" role="group" aria-label="Elegir fecha">{dias.map(dia => <button type="button" key={dia} disabled={bloqueado} aria-label={fechaLegible(dia)} aria-pressed={fecha === dia} onClick={() => alFecha(dia)}><span>{fechaLegible(dia).split(',')[0].slice(0, 3)}</span><strong>{Number(dia.slice(-2))}</strong></button>)}</div>
    <p className="sr-only">{fecha ? fechaLegible(fecha) : 'Elegí una fecha'}</p>
    {cargando ? <p role="status" className="vacio">Consultando horarios…</p> : error ? <p role="alert" className="error">{error}</p> : <>
      {!horarios.length && <div className="vacio"><strong>No hay horarios disponibles para este día.</strong><p>Probá con otra fecha. Los horarios publicados dependen de la atención y disponibilidad de la barbería.</p></div>}
      {(['mañana', 'tarde'] as const).map(periodo => {
        const franjas = horarios.filter(h => (h.hora < '14:00') === (periodo === 'mañana'));
        return franjas.length > 0 && <fieldset key={periodo} disabled={bloqueado} className={`grupo-horarios grupo-${periodo}`}><legend>{periodo === 'mañana' ? 'Mañana' : 'Tarde'}</legend><div className="horarios">
          {franjas.map(h => <button type="button" key={h.franja_horaria_id} aria-pressed={seleccionado?.franja_horaria_id === h.franja_horaria_id} onClick={() => alHorario(h)}>{h.hora}{seleccionado?.franja_horaria_id === h.franja_horaria_id && <span className="marca-seleccion" aria-hidden="true">✓</span>}</button>)}
        </div></fieldset>;
      })}
    </>}
  </section>;
}
