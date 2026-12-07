import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { cambiarPermisoRol, eliminarRol, guardarRol, listarPermisos, listarRoles } from '../api/administracion';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Permiso, Rol } from '../types';
import { permisosExclusivos } from './GestionPermisos';

const rolesBase = ['admin', 'cliente', 'recepcionista'];
export default function GestionRoles({ acceso }: { acceso: Acceso }) {
  const [lista, setLista] = useState<Rol[]>([]);
  const [permisos, setPermisos] = useState<Permiso[]>([]);
  const [seleccionado, setSeleccionado] = useState<number | null>(null);
  const [nombre, setNombre] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [borrar, setBorrar] = useState<Rol | null>(null);
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  const titulo = useRef<HTMLHeadingElement>(null);
  const rol = lista.find(r => r.id === seleccionado);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError('');
    Promise.all([listarRoles(acceso, control.signal), listarPermisos(acceso, control.signal)]).then(([roles, catalogo]) => {
      if (!control.signal.aborted) { setLista(roles); setPermisos(catalogo); }
    }).catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  function limpiar() { setSeleccionado(null); setNombre(''); setDescripcion(''); }
  async function guardar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); if (enviando.current) return;
    if (!nombre.trim()) { setError('Ingresá un nombre para el rol.'); return; }
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { const nuevo = await guardarRol(acceso, seleccionado, { nombre: nombre.trim(), descripcion: descripcion.trim() }); setLista(actual => seleccionado === null ? [...actual, nuevo] : actual.map(r => r.id === nuevo.id ? nuevo : r)); setSeleccionado(nuevo.id); setNombre(nuevo.nombre); setDescripcion(nuevo.descripcion ?? ''); setMensaje('Rol guardado. Podés administrar sus permisos debajo.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  async function cambiarPermiso(permiso: Permiso, asignar: boolean) {
    if (!rol || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { const nuevo = await cambiarPermisoRol(acceso, rol.id, permiso.id, asignar); setLista(actual => actual.map(r => r.id === nuevo.id ? nuevo : r)); setMensaje(`Permiso ${asignar ? 'asignado' : 'quitado'}: ${permiso.nombre}.`); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  async function eliminar() {
    if (!borrar || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await eliminarRol(acceso, borrar.id); setLista(l => l.filter(r => r.id !== borrar.id)); if (seleccionado === borrar.id) limpiar(); setBorrar(null); setMensaje('Rol eliminado.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">ADMINISTRACIÓN DEL DUEÑO</p><h1>Roles</h1><p>Asigná funciones operativas y revisá sus permisos.</p></div><button disabled={cargando || ocupado} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p role="alert" className="error">{error}</p>}{mensaje && <p role="status" className="exito">{mensaje}</p>}
    {borrar && <div className="panel confirmar-accion"><p>¿Eliminar «{borrar.nombre}»? No puede tener usuarios asignados.</p><div className="acciones"><button disabled={ocupado} className="peligro" onClick={() => void eliminar()}>Eliminar rol</button><button disabled={ocupado} onClick={() => setBorrar(null)}>Volver</button></div></div>}
    <div className="gestion-layout"><section className="panel"><h2>Roles existentes</h2>{cargando ? <p role="status">Cargando roles…</p> : <ul className="lista-entidades">{lista.map(r => <li key={r.id}><div><strong>{r.nombre}</strong><small>{r.descripcion}</small><small>{r.permisos.map(p => p.nombre).join(', ') || 'Sin permisos asignados'}</small></div><div className="acciones"><button disabled={ocupado} onClick={() => { setSeleccionado(r.id); setNombre(r.nombre); setDescripcion(r.descripcion ?? ''); titulo.current?.focus(); }}>Editar</button>{!rolesBase.includes(r.nombre) && <button disabled={ocupado} onClick={() => setBorrar(r)}>Eliminar</button>}</div></li>)}</ul>}{!cargando && !lista.length && <p className="vacio">No hay roles.</p>}</section>
      <section className="panel"><h2 ref={titulo} tabIndex={-1}>{rol ? 'Editar rol' : 'Nuevo rol'}</h2><form onSubmit={guardar}><fieldset disabled={ocupado}><label>Nombre del rol<input required maxLength={50} readOnly={!!rol && rolesBase.includes(rol.nombre)} value={nombre} onChange={e => setNombre(e.target.value)} /></label><label>Descripción<textarea maxLength={255} value={descripcion} onChange={e => setDescripcion(e.target.value)} /></label><div className="acciones"><button className="primario">{ocupado ? 'Guardando…' : 'Guardar rol'}</button>{rol && <button type="button" onClick={limpiar}>Nuevo rol</button>}</div></fieldset></form>
        {rol && <fieldset className="opciones-roles" disabled={ocupado}><legend>Permisos de {rol.nombre}</legend><p className="nota">Cada cambio se guarda al marcar o desmarcar un permiso.</p>{permisos.map(p => { const asignado = rol.permisos.some(actual => actual.id === p.id); const exclusivo = permisosExclusivos.includes(p.nombre); return <label key={p.id} className="check"><input type="checkbox" checked={asignado} disabled={exclusivo && rol.nombre !== 'admin' && !asignado} onChange={e => void cambiarPermiso(p, e.target.checked)} /><span>{p.nombre}{exclusivo && <small>Exclusivo del dueño</small>}</span></label>; })}</fieldset>}
        <p className="nota">El dueño conserva acceso a todas las funciones. Los roles base no se eliminan ni cambian de nombre.</p>
      </section></div>
  </>;
}
