import type { Tema } from '../types';

export default function SelectorTema({ tema, alCambiar }: { tema: Tema; alCambiar: (tema: Tema) => void }) {
  return <label className="selector-tema"><span className="sr-only">Tema</span>
    <select value={tema} onChange={e => alCambiar(e.target.value as Tema)}>
      <option value="crema">Crema</option><option value="blanco">Blanco</option><option value="negro">Negro</option>
    </select>
  </label>;
}
