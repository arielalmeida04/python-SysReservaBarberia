import { useEffect, useRef, useState } from 'react';
import { consultarIdentidad } from './api/autenticacion';
import { esCancelacion, falloApi, mensajeError } from './error';
import type { Acceso, Identidad, Pantalla, Tema, Cliente } from './types';
import Cabecera, { puedeVer } from './componentes/Cabecera';
import Login from './componentes/Login';
import ReservarTurno from './componentes/ReservarTurno';
import MisTurnos from './componentes/MisTurnos';
import Agenda from './componentes/Agenda';
import TurnoPresencial from './componentes/TurnoPresencial';
import Clientes from './componentes/Clientes';
import GestionUsuarios from './componentes/GestionUsuarios';
import GestionRoles from './componentes/GestionRoles';
import GestionPermisos from './componentes/GestionPermisos';
import GestionFranjas from './componentes/GestionFranjas';
import GestionServicios from './componentes/GestionServicios';

function temaGuardado(): Tema {
  try { const valor = localStorage.getItem('gk-tema'); return valor === 'negro' || valor === 'blanco' ? valor : 'crema'; }
  catch { return 'crema'; }
}
function pantallaInicial(usuario: Identidad): Pantalla {
  return puedeVer(usuario, 'agenda') ? 'agenda' : puedeVer(usuario, 'reservar') ? 'reservar' : 'servicios';
}

export default function App() {
  const [tema, setTema] = useState<Tema>(temaGuardado);
  const [acceso, setAcceso] = useState<Acceso | null>(null);
  const [usuario, setUsuario] = useState<Identidad | null>(null);
  const [pantalla, setPantalla] = useState<Pantalla>('reservar');
  const [personal, setPersonal] = useState(false);
  const [nuevaReserva, setNuevaReserva] = useState(0);
  const [aviso, setAviso] = useState('');
  const [errorPerfil, setErrorPerfil] = useState('');
  const [perfilCargando, setPerfilCargando] = useState(false);
  const [recargaPerfil, setRecargaPerfil] = useState(0);
  const [clientePresencial, setClientePresencial] = useState<Cliente | null>(null);
  const sesion = useRef<AbortController | null>(null);
  const principal = useRef<HTMLElement>(null);
  const ultimaVista = useRef({ pantalla, personal, usuarioId: usuario?.id });

  useEffect(() => {
    document.documentElement.dataset.tema = tema;
    try { localStorage.setItem('gk-tema', tema); } catch { /* El tema funciona aunque el navegador bloquee almacenamiento. */ }
  }, [tema]);
  useEffect(() => () => sesion.current?.abort(), []);
  useEffect(() => {
    const anterior = ultimaVista.current;
    if (anterior.pantalla !== pantalla || anterior.personal !== personal || anterior.usuarioId !== usuario?.id) {
      principal.current?.focus();
    }
    ultimaVista.current = { pantalla, personal, usuarioId: usuario?.id };
  }, [pantalla, personal, usuario?.id]);

  function salir(mensaje = '') {
    sesion.current?.abort(); sesion.current = null;
    setAcceso(null); setUsuario(null); setClientePresencial(null); setPantalla('reservar');
    setPersonal(false); setNuevaReserva(n => n + 1); setAviso(mensaje); setErrorPerfil(''); setPerfilCargando(false);
  }
  function entrar(token: string) {
    sesion.current?.abort(); const control = new AbortController(); sesion.current = control;
    setUsuario(null); setClientePresencial(null); setPantalla('agenda'); setAviso(''); setErrorPerfil(''); setPerfilCargando(true);
    setAcceso({ token, signal: control.signal, alVencer: () => {
      if (sesion.current === control && !control.signal.aborted) salir('Tu sesión venció. Volvé a ingresar.');
    } });
  }
  useEffect(() => {
    if (!acceso) return;
    const control = new AbortController(); setErrorPerfil(''); setPerfilCargando(true);
    consultarIdentidad(acceso, control.signal).then(actual => {
      if (control.signal.aborted || acceso.signal.aborted) return;
      if (!actual.es_dueno && !actual.permisos.some(p => p !== 'turnos_propios')) {
        setUsuario(null); setErrorPerfil('Esta cuenta no tiene funciones del personal. Podés volver a la reserva pública.');
        return;
      }
      setUsuario(actual); setPantalla(anterior => puedeVer(actual, anterior) ? anterior : pantallaInicial(actual));
    }).catch(e => {
      if (esCancelacion(e)) return;
      setUsuario(null); setClientePresencial(null);
      setErrorPerfil(falloApi(e).estado === 404 ? 'No se pudo consultar tu perfil. La conexión necesita la ruta de identidad del servidor (/auth/me).' : mensajeError(e));
    }).finally(() => { if (!control.signal.aborted && !acceso.signal.aborted) setPerfilCargando(false); });
    return () => control.abort();
  }, [acceso, recargaPerfil]);
  useEffect(() => {
    if (!acceso) return;
    const actualizar = () => setRecargaPerfil(n => n + 1);
    window.addEventListener('focus', actualizar);
    const id = window.setInterval(actualizar, 60000);
    return () => { window.removeEventListener('focus', actualizar); clearInterval(id); };
  }, [acceso]);

  function navegar(destino: Pantalla) {
    if (!usuario || !puedeVer(usuario, destino)) return;
    setClientePresencial(null); setPantalla(destino); setRecargaPerfil(n => n + 1);
  }
  function pantallaPrivada() {
    if (!acceso || !usuario) return null;
    const permiso = (nombre: string) => usuario.es_dueno || usuario.permisos.includes(nombre);
    switch (pantalla) {
      case 'reservar': return <ReservarTurno acceso={acceso} alVerTurnos={() => navegar('mis-turnos')} />;
      case 'mis-turnos': return <MisTurnos acceso={acceso} alReservar={() => navegar('reservar')} />;
      case 'agenda': return <Agenda acceso={acceso} alPresencial={puedeVer(usuario, 'presencial') ? () => navegar('presencial') : undefined} />;
      case 'presencial': return <TurnoPresencial acceso={acceso} esDueno={usuario.es_dueno} clienteInicial={clientePresencial} alAgenda={() => navegar('agenda')} />;
      case 'clientes': return <Clientes acceso={acceso} esDueno={usuario.es_dueno} puedeConsultar={permiso('consultar_clientes')} puedeRegistrar={permiso('registrar_clientes')} alElegir={puedeVer(usuario, 'presencial') ? cliente => { setClientePresencial(cliente); setPantalla('presencial'); } : undefined} />;
      case 'usuarios': return <GestionUsuarios acceso={acceso} />;
      case 'roles': return <GestionRoles acceso={acceso} />;
      case 'permisos': return <GestionPermisos acceso={acceso} />;
      case 'franjas': return <GestionFranjas acceso={acceso} />;
      case 'servicios': return <GestionServicios acceso={acceso} esDueno={usuario.es_dueno} />;
    }
  }
  return <>
    <a className="saltar" href="#contenido">Saltar al contenido</a>
    <Cabecera usuario={usuario} pantalla={pantalla} tema={tema} alNavegar={navegar} alCambiarTema={setTema} alSalir={acceso ? () => salir() : undefined} alPersonal={!acceso ? () => setPersonal(true) : undefined} />
    <main id="contenido" ref={principal} tabIndex={-1}>
      {!acceso ? <>
        <div hidden={personal}>{aviso && <p role="status" className="aviso">{aviso}</p>}<ReservarTurno key={nuevaReserva} alVerTurnos={() => setNuevaReserva(n => n + 1)} /></div>
        {personal && <Login alIngresar={entrar} alVolver={() => setPersonal(false)} aviso={aviso} />}
      </>
        : usuario ? <div key={usuario.id}>{puedeVer(usuario, pantalla) && pantallaPrivada()}</div>
          : <section className="panel confirmacion"><h1>{perfilCargando ? 'Preparando tu cuenta' : 'No pudimos abrir tu cuenta'}</h1>{perfilCargando && <p role="status">Consultando tu identidad y permisos…</p>}{errorPerfil && <><p className="error" role="alert">{errorPerfil}</p><button onClick={() => setRecargaPerfil(n => n + 1)}>Volver a consultar</button></>}</section>}
    </main>
  </>;
}
