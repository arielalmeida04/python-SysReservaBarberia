import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { eliminarPermiso, guardarPermiso, listarPermisos } from '../api/administracion';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Permiso } from '../types';

export const permisosExclusivos = ['gestionar_usuarios', 'gestionar_roles', 'gestionar_permisos', 'gestionar_franjas', 'gestionar_tipos_cortes'];
export const permisosBase = [...permisosExclusivos, 'turnos_propios', 'gestionar_turnos', 'consultar_clientes', 'registrar_clientes'];

export default function GestionPermisos({ acceso }: { acceso: Acceso }) {
  const [lista, setLista] = useState<Permiso[]>([]);
  const [editando, setEditando] = useState<Permiso | null>(null);
  const [nombre, setNombre] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [borrar, setBorrar] = useState<Permiso | null>(null);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  const titulo = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError('');
    listarPermisos(acceso, control.signal).then(datos => { if (!control.signal.aborted) setLista(datos); })
      .catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  function limpiar() { setEditando(null); setNombre(''); setDescripcion(''); }
  async function guardar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); if (enviando.current) return;
    if (!nombre.trim()) { setError('Ingresá un nombre para el permiso.'); return; }
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { const permiso = await guardarPermiso(acceso, editando?.id ?? null, { nombre: nombre.trim(), descripcion: descripcion.trim() }); setLista(actual => editando ? actual.map(p => p.id === permiso.id ? permiso : p) : [...actual, permiso]); limpiar(); setMensaje('Permiso guardado.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  async function eliminar() {
    if (!borrar || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await eliminarPermiso(acceso, borrar.id); setLista(l => l.filter(p => p.id !== borrar.id)); if (editando?.id === borrar.id) limpiar(); setBorrar(null); setMensaje('Permiso eliminado.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">ADMINISTRACIÓN DEL DUEÑO</p><h1>Permisos</h1><p>Catálogo de autorizaciones del sistema.</p></div><button disabled={cargando || ocupado} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p role="alert" className="error">{error}</p>}{mensaje && <p role="status" className="exito">{mensaje}</p>}
    {borrar && <div className="panel confirmar-accion"><p>¿Eliminar «{borrar.nombre}»? Primero debe estar desvinculado de todos los roles.</p><div className="acciones"><button disabled={ocupado} className="peligro" onClick={() => void eliminar()}>Eliminar permiso</button><button disabled={ocupado} onClick={() => setBorrar(null)}>Volver</button></div></div>}
    <div className="gestion-layout"><section className="panel"><h2>Catálogo</h2>{cargando ? <p role="status">Cargando permisos…</p> : <ul className="lista-entidades">{lista.map(p => <li key={p.id}><div><strong>{p.nombre}</strong><small>{p.descripcion}</small>{permisosExclusivos.includes(p.nombre) && <span className="etiqueta">Solo dueño</span>}</div><div className="acciones"><button disabled={ocupado} onClick={() => { setEditando(p); setNombre(p.nombre); setDescripcion(p.descripcion ?? ''); titulo.current?.focus(); }}>Editar</button>{!permisosBase.includes(p.nombre) && <button disabled={ocupado} onClick={() => setBorrar(p)}>Eliminar</button>}</div></li>)}</ul>}{!cargando && !lista.length && <p className="vacio">No hay permisos.</p>}</section>
      <section className="panel"><h2 ref={titulo} tabIndex={-1}>{editando ? 'Editar permiso' : 'Nuevo permiso'}</h2><form onSubmit={guardar}><fieldset disabled={ocupado}><label>Nombre del permiso<input required maxLength={80} readOnly={!!editando && permisosBase.includes(editando.nombre)} value={nombre} onChange={e => setNombre(e.target.value)} /></label><label>Descripción<textarea maxLength={255} value={descripcion} onChange={e => setDescripcion(e.target.value)} /></label><div className="acciones"><button className="primario">{ocupado ? 'Guardando…' : 'Guardar permiso'}</button>{editando && <button type="button" onClick={limpiar}>Cancelar edición</button>}</div></fieldset></form><p className="nota">Los permisos base conservan su nombre y no pueden eliminarse. Crear un permiso no agrega funciones nuevas a la aplicación.</p></section>
    </div>
  </>;
}
