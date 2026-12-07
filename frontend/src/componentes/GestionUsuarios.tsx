import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { crearUsuario, editarUsuario, eliminarUsuario, listarRoles, listarUsuarios } from '../api/administracion';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Rol, Usuario } from '../types';
import { CamposRegistro, datosVacios, limpiarRegistro } from './Registro';

export default function GestionUsuarios({ acceso }: { acceso: Acceso }) {
  const [lista, setLista] = useState<Usuario[]>([]);
  const [roles, setRoles] = useState<Rol[]>([]);
  const [datos, setDatos] = useState({ ...datosVacios });
  const [rolesIds, setRolesIds] = useState<number[]>([]);
  const [editando, setEditando] = useState<Usuario | null>(null);
  const [borrar, setBorrar] = useState<Usuario | null>(null);
  const [busqueda, setBusqueda] = useState('');
  const [error, setError] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [cargando, setCargando] = useState(true);
  const [ocupado, setOcupado] = useState(false);
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  const tituloFormulario = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const control = new AbortController(); setCargando(true); setError('');
    Promise.all([listarUsuarios(acceso, control.signal), listarRoles(acceso, control.signal)]).then(([usuarios, opciones]) => {
      if (!control.signal.aborted) { setLista(usuarios); setRoles(opciones); }
    }).catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, recarga]);
  function limpiar() { setEditando(null); setDatos({ ...datosVacios }); setRolesIds([]); }
  function editar(usuario: Usuario) { setEditando(usuario); setDatos({ nombre: usuario.nombre, apellido: usuario.apellido, celular: usuario.celular, email: usuario.email, contrasena: '' }); setRolesIds(usuario.roles.map(r => r.id)); setError(''); setMensaje(''); tituloFormulario.current?.focus(); }
  async function guardar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); if (enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try {
      const limpios = limpiarRegistro(datos);
      const usuario = editando
        ? await editarUsuario(acceso, editando.id, { nombre: limpios.nombre, apellido: limpios.apellido, email: limpios.email, celular: limpios.celular, roles_ids: rolesIds, ...(limpios.contrasena ? { contrasena: limpios.contrasena } : {}) })
        : await crearUsuario(acceso, { ...limpios, roles_ids: rolesIds });
      setLista(actual => editando ? actual.map(u => u.id === usuario.id ? usuario : u) : [...actual, usuario]); limpiar(); setMensaje('Cuenta guardada. Los cambios de permisos se aplican desde la siguiente consulta al servidor.');
    } catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); setDatos(d => ({ ...d, contrasena: '' })); }
  }
  async function eliminar() {
    if (!borrar || enviando.current) return;
    enviando.current = true; setOcupado(true); setError(''); setMensaje('');
    try { await eliminarUsuario(acceso, borrar.id); setLista(l => l.filter(u => u.id !== borrar.id)); if (editando?.id === borrar.id) limpiar(); setBorrar(null); setMensaje('Cuenta eliminada.'); }
    catch (e) { if (!esCancelacion(e)) setError(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  const filtrados = lista.filter(u => `${u.nombre} ${u.apellido} ${u.email}`.toLowerCase().includes(busqueda.trim().toLowerCase()));
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">ADMINISTRACIÓN DEL DUEÑO</p><h1>Usuarios</h1><p>Cuentas, datos personales y asignación de roles.</p></div><button disabled={cargando || ocupado} onClick={() => setRecarga(n => n + 1)}>Actualizar</button></div>
    {error && <p role="alert" className="error">{error}</p>}{mensaje && <p role="status" className="exito">{mensaje}</p>}
    {borrar && <div className="panel confirmar-accion"><p>¿Eliminar la cuenta de {borrar.nombre} {borrar.apellido}? No se puede eliminar si tiene turnos asociados.</p><div className="acciones"><button disabled={ocupado} className="peligro" onClick={() => void eliminar()}>Eliminar cuenta</button><button disabled={ocupado} onClick={() => setBorrar(null)}>Volver</button></div></div>}
    <div className="gestion-layout"><section className="panel"><h2>Cuentas existentes</h2><label>Buscar usuario<input type="search" value={busqueda} onChange={e => setBusqueda(e.target.value)} /></label>
      {cargando ? <p role="status">Cargando usuarios…</p> : <ul className="lista-entidades">{filtrados.map(u => <li key={u.id}><div><strong>{u.nombre} {u.apellido}</strong><small>{u.email}</small><small>{u.celular}</small><small>{u.roles.map(r => r.nombre).join(', ') || 'Sin roles'}</small></div><div className="acciones"><button disabled={ocupado} onClick={() => editar(u)}>Editar</button>{!u.roles.some(r => r.nombre === 'admin') && <button disabled={ocupado} onClick={() => setBorrar(u)}>Eliminar</button>}</div></li>)}</ul>}{!cargando && !filtrados.length && <p className="vacio">No se encontraron usuarios.</p>}
    </section><section className="panel"><h2 ref={tituloFormulario} tabIndex={-1}>{editando ? 'Editar cuenta' : 'Crear cuenta'}</h2><form onSubmit={guardar}><fieldset disabled={ocupado || cargando}>
      <CamposRegistro datos={datos} alCambiar={setDatos} edicion={!!editando} /><fieldset className="opciones-roles"><legend>Roles</legend>{roles.filter(r => r.nombre !== 'admin' || rolesIds.includes(r.id)).map(r => <label className="check" key={r.id}><input type="checkbox" checked={rolesIds.includes(r.id)} disabled={r.nombre === 'admin'} onChange={e => setRolesIds(actual => e.target.checked ? [...actual, r.id] : actual.filter(id => id !== r.id))} />{r.nombre}{r.nombre === 'admin' && ' (dueño protegido)'}</label>)}</fieldset>
      <p className="nota">No se puede crear otro dueño ni quitarle su rol. Una cuenta sin roles no tendrá permisos operativos.</p><div className="acciones"><button className="primario">{ocupado ? 'Guardando…' : 'Guardar cuenta'}</button>{editando && <button type="button" onClick={limpiar}>Cancelar edición</button>}</div>
    </fieldset></form></section></div>
  </>;
}
