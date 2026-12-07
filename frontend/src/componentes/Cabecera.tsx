import type { Identidad, Pantalla, Tema } from '../types';
import SelectorTema from './SelectorTema';

export const nombresPantallas: Record<Pantalla, string> = {
  reservar: 'Reservar', 'mis-turnos': 'Mis turnos', agenda: 'Agenda', presencial: 'Turno presencial',
  clientes: 'Clientes', usuarios: 'Usuarios', roles: 'Roles', permisos: 'Permisos', franjas: 'Franjas', servicios: 'Servicios',
};

export function puedeVer(usuario: Identidad, pantalla: Pantalla): boolean {
  const permisos: Partial<Record<Pantalla, string>> = {
    reservar: 'turnos_propios', 'mis-turnos': 'turnos_propios', agenda: 'gestionar_turnos', presencial: 'gestionar_turnos',
  };
  if (usuario.es_dueno) return true;
  if (pantalla === 'servicios') return true;
  if (pantalla === 'clientes') return usuario.permisos.some(p => ['consultar_clientes', 'registrar_clientes'].includes(p));
  if (pantalla === 'presencial') return usuario.permisos.includes('gestionar_turnos') && usuario.permisos.includes('consultar_clientes');
  return !!permisos[pantalla] && usuario.permisos.includes(permisos[pantalla]!);
}

export default function Cabecera({ usuario, pantalla, tema, alNavegar, alCambiarTema, alSalir, alPersonal }: {
  usuario: Identidad | null; pantalla: Pantalla; tema: Tema;
  alNavegar: (pantalla: Pantalla) => void; alCambiarTema: (tema: Tema) => void; alSalir?: () => void;
  alPersonal?: () => void;
}) {
  return <header className="cabecera">
    <div className="cabecera-interior">
      <div className="marca" aria-label="GK Barbería"><img className="poste-barbero" src="https://freesvg.org/img/barber-pole.png" alt="" width="18" height="36" referrerPolicy="no-referrer" />
        <span className="marca-nombre">GK BARBERÍA</span>
      </div>
      <div className="herramientas"><SelectorTema tema={tema} alCambiar={alCambiarTema} />
        {!usuario && alPersonal && <button className="boton-texto acceso-personal" aria-label="Acceso del personal" onClick={alPersonal}><span className="personal-escritorio">Acceso del personal</span><span className="personal-movil" aria-hidden="true">Personal</span></button>}
        {alSalir && <button className="boton-texto" onClick={alSalir}>Cerrar sesión</button>}
      </div>
    </div>
    {usuario && <div className="barra-navegacion"><nav aria-label="Navegación principal">
      {(Object.keys(nombresPantallas) as Pantalla[]).filter(p => puedeVer(usuario, p)).map(p =>
        <button key={p} aria-current={pantalla === p ? 'page' : undefined} onClick={() => alNavegar(p)}>{nombresPantallas[p]}</button>)}
    </nav><span className="saludo">Hola, {usuario.nombre}</span></div>}
  </header>;
}
