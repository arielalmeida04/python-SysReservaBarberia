import { useEffect, useRef, useState } from 'react';
import { cambiarFranja, listarFranjas } from '../api/administracion';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Franja } from '../types';

const dias: Record<number, string> = { 1: 'Lunes', 2: 'Martes', 3: 'Miércoles', 4: 'Jueves', 5: 'Viernes', 6: 'Sábado', 7: 'Domingo' };
export default function GestionFranjas({ acceso }: { acceso: Acceso }) {
  const [franjas, setFranjas] = useState<Franja[]>([]);
  const [dia, setDia] = useState(2);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError('');
    listarFranjas(acceso, control.signal).then(datos => { if (!control.signal.aborted) setFranjas(datos); })
      .catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  async function cambiar(franja: Franja) {
    if (enviando.current) return;
    enviando.current = true; setOcupado(franja.id); setError(''); setMensaje('');
    try { const nueva = await cambiarFranja(acceso, franja.id, !franja.habilitada); setFranjas(lista => lista.map(f => f.id === nueva.id ? nueva : f)); setMensaje(`${dias[nueva.dia]} ${nueva.hora}: ${nueva.habilitada ? 'habilitada' : 'deshabilitada'} para nuevas reservas.`); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(null); }
  }
  return <><div className="encabezado-pagina"><div><p className="ceja">PLANTILLA SEMANAL</p><h1>Franjas horarias</h1><p>Los cambios afectan únicamente a nuevas reservas.</p></div><button disabled={cargando || ocupado !== null} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    <div className="aviso">Deshabilitar una franja no cancela ni cambia los turnos existentes.</div>{error && <p role="alert" className="error">{error}</p>}{mensaje && <p role="status" className="exito">{mensaje}</p>}
    <section className="panel"><label>Día de la semana<select value={dia} onChange={e => setDia(Number(e.target.value))}>{Object.entries(dias).map(([valor, nombre]) => <option key={valor} value={valor}>{nombre}</option>)}</select></label>
      {cargando ? <p role="status">Cargando franjas…</p> : <ul className="lista-franjas">{franjas.filter(f => f.dia === dia).sort((a, b) => a.hora.localeCompare(b.hora)).map(f => <li key={f.id}><strong>{f.hora}</strong><span>{f.habilitada ? 'Habilitada' : 'Deshabilitada'}</span><button aria-label={`${f.habilitada ? 'Deshabilitar' : 'Habilitar'} ${f.hora}`} disabled={ocupado !== null} onClick={() => void cambiar(f)}>{ocupado === f.id ? 'Guardando…' : f.habilitada ? 'Deshabilitar' : 'Habilitar'}</button></li>)}</ul>}
      {!cargando && !franjas.some(f => f.dia === dia) && <p className="vacio">No hay franjas configuradas para este día.</p>}
    </section></>;
}
