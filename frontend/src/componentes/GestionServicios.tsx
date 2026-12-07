import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { guardarServicio, eliminarServicio } from '../api/administracion';
import { listarServicios } from '../api/turnos';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Genero, Servicio } from '../types';
import { precioLegible } from './ReservarTurno';

export default function GestionServicios({ acceso, esDueno }: { acceso: Acceso; esDueno: boolean }) {
  const [lista, setLista] = useState<Servicio[]>([]);
  const [editando, setEditando] = useState<number | null>(null);
  const [nombre, setNombre] = useState('');
  const [precio, setPrecio] = useState('');
  const [genero, setGenero] = useState<Genero>('UNISEX');
  const [borrar, setBorrar] = useState<Servicio | null>(null);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  const formulario = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError('');
    listarServicios(acceso, control.signal).then(datos => { if (!control.signal.aborted) setLista(datos); })
      .catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  function limpiar() { setEditando(null); setNombre(''); setPrecio(''); setGenero('UNISEX'); }
  function editar(s: Servicio) { setEditando(s.id); setNombre(s.nombre); setPrecio(String(s.precio)); setGenero(s.genero); setError(''); setMensaje(''); formulario.current?.focus(); }
  async function guardar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); if (enviando.current) return;
    if (!nombre.trim() || precio === '' || !Number.isFinite(Number(precio))) { setError('Completá el nombre y un precio válido.'); return; }
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { const servicio = await guardarServicio(acceso, editando, { nombre: nombre.trim(), precio: Number(precio), genero }); setLista(actual => editando === null ? [...actual, servicio] : actual.map(s => s.id === servicio.id ? servicio : s)); limpiar(); setMensaje('Servicio guardado. El catálogo ya muestra el precio actualizado.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  async function eliminar() {
    if (!borrar || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await eliminarServicio(acceso, borrar.id); setLista(l => l.filter(s => s.id !== borrar.id)); if (editando === borrar.id) limpiar(); setBorrar(null); setMensaje('Servicio eliminado.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">CATÁLOGO DE LA BARBERÍA</p><h1>Servicios y precios</h1><p>{esDueno ? 'Administrá los servicios que pueden reservar tus clientes.' : 'Conocé los servicios y sus precios actuales.'}</p></div><button disabled={cargando || ocupado} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p className="error" role="alert">{error}</p>}{mensaje && <p className="exito" role="status">{mensaje}</p>}
    {borrar && <div className="panel confirmar-accion"><p>¿Eliminar «{borrar.nombre}»? Solo es posible si no tiene turnos asociados.</p><div className="acciones"><button className="peligro" disabled={ocupado} onClick={() => void eliminar()}>Eliminar servicio</button><button disabled={ocupado} onClick={() => setBorrar(null)}>Volver</button></div></div>}
    <div className={esDueno ? 'gestion-layout' : ''}><section className="panel"><h2>Servicios disponibles</h2>{cargando ? <p role="status">Cargando servicios…</p> : <ul className="lista-entidades">{lista.map(s => <li key={s.id}><div><strong>{s.nombre}</strong><small>{s.genero}</small><span className="precio">{precioLegible(s.precio)}</span></div>{esDueno && <div className="acciones"><button disabled={ocupado} onClick={() => editar(s)}>Editar</button><button disabled={ocupado} onClick={() => setBorrar(s)}>Eliminar</button></div>}</li>)}</ul>}{!cargando && !lista.length && <p className="vacio">No hay servicios disponibles.</p>}</section>
      {esDueno && <section className="panel"><h2 ref={formulario} tabIndex={-1}>{editando === null ? 'Nuevo servicio' : 'Editar servicio'}</h2><form onSubmit={guardar}><fieldset disabled={ocupado}>
        <label>Nombre del servicio<input required maxLength={80} value={nombre} onChange={e => setNombre(e.target.value)} /></label><label>Precio (ARS)<input type="number" required min="0" max="99999999.99" step="0.01" value={precio} onChange={e => setPrecio(e.target.value)} /></label><label>Género<select value={genero} onChange={e => setGenero(e.target.value as Genero)}><option value="UNISEX">Unisex</option><option value="MASCULINO">Masculino</option><option value="FEMENINO">Femenino</option></select></label>
        <div className="acciones"><button className="primario">{ocupado ? 'Guardando…' : 'Guardar servicio'}</button>{editando !== null && <button type="button" onClick={limpiar}>Cancelar edición</button>}</div>
      </fieldset></form><p className="nota">Los precios pertenecen al catálogo actual. El sistema no guarda un precio histórico por turno.</p></section>}
    </div>
  </>;
}
