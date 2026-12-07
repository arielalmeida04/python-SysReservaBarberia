import { useEffect, useRef, useState } from 'react';
import type { SubmitEvent } from 'react';
import { crearCliente, listarClientes } from '../api/administracion';
import { esCancelacion, mensajeError } from '../error';
import type { Acceso, Cliente } from '../types';
import { CamposContacto, contactoVacio } from './ReservarTurno';

export default function Clientes({ acceso, esDueno, puedeConsultar, puedeRegistrar, alElegir }: {
  acceso: Acceso; esDueno: boolean; puedeConsultar: boolean; puedeRegistrar: boolean; alElegir?: (cliente: Cliente) => void;
}) {
  const [clientes, setClientes] = useState<Cliente[]>([]);
  const [busqueda, setBusqueda] = useState('');
  const [datos, setDatos] = useState({ ...contactoVacio });
  const [error, setError] = useState('');
  const [errorAlta, setErrorAlta] = useState('');
  const [mensaje, setMensaje] = useState('');
  const [cargando, setCargando] = useState(puedeConsultar);
  const [ocupado, setOcupado] = useState(false);
  const [recarga, setRecarga] = useState(0);
  const enviando = useRef(false);
  useEffect(() => {
    const control = new AbortController();
    if (!puedeConsultar) { setClientes([]); return () => control.abort(); }
    setCargando(true); setError('');
    listarClientes(acceso, esDueno, control.signal).then(lista => { if (!control.signal.aborted) setClientes(lista); })
      .catch(e => { if (!esCancelacion(e)) setError(mensajeError(e)); }).finally(() => { if (!control.signal.aborted) setCargando(false); });
    return () => control.abort();
  }, [acceso, esDueno, puedeConsultar, recarga]);
  async function enviar(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault(); if (enviando.current) return;
    enviando.current = true; setOcupado(true); setErrorAlta(''); setMensaje('');
    try { await crearCliente(acceso, { nombre: datos.nombre.trim(), celular: datos.celular.trim(), email: datos.email.trim().toLowerCase() }); setDatos({ ...contactoVacio }); setMensaje('Cliente registrado. Ya podés cargar su turno presencial.'); setRecarga(n => n + 1); }
    catch (e) { if (!esCancelacion(e)) setErrorAlta(mensajeError(e)); }
    finally { enviando.current = false; setOcupado(false); }
  }
  const filtrados = clientes.filter(c => `${c.nombre} ${c.email} ${c.celular}`.toLowerCase().includes(busqueda.trim().toLowerCase()));
  return <>
    <div className="encabezado-pagina"><div><p className="ceja">ATENCIÓN EN LA BARBERÍA</p><h1>Clientes</h1><p>Consultá sus datos o registrá un nuevo contacto.</p></div></div>
    <div className="gestion-layout"><section className="panel"><h2>Buscar cliente</h2>{puedeConsultar ? <>
      <label>Nombre, correo o celular<input type="search" value={busqueda} onChange={e => setBusqueda(e.target.value)} /></label><button disabled={cargando} onClick={() => setRecarga(n => n + 1)}>Actualizar clientes</button>
      {error && <p role="alert" className="error">{error}</p>}{cargando ? <p role="status">Cargando clientes…</p> : <ul className="lista-entidades">{filtrados.map(c => <li key={c.id}><div><strong>{c.nombre}</strong><small>{c.email}</small><small>{c.celular}</small></div>{alElegir && <button onClick={() => alElegir(c)}>Cargar turno</button>}</li>)}</ul>}{!cargando && !error && !filtrados.length && <p className="vacio">No se encontraron clientes.</p>}
    </> : <p>No tenés permiso para consultar el listado.</p>}</section>
      {puedeRegistrar && <section className="panel"><h2>Registrar cliente</h2><p className="nota">Nombre, celular y correo obligatorios. Este contacto no tiene contraseña ni acceso al sistema.</p><form onSubmit={enviar}><fieldset disabled={ocupado}><CamposContacto datos={datos} alCambiar={setDatos} /><button className="primario">{ocupado ? 'Registrando…' : 'Registrar cliente'}</button></fieldset></form>{errorAlta && <p className="error" role="alert">{errorAlta}</p>}{mensaje && <p className="exito" role="status">{mensaje}</p>}</section>}
    </div>
  </>;
}
