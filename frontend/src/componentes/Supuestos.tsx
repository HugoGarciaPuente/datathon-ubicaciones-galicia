// Tabla de supuestos editables. Cada fila dice de dónde sale su valor (oficial, estimación, supuesto o tuyo).
// Los porcentajes se editan en % aunque la API trabaje en proporción.
import { useEffect, useId, useState } from "react";
import type { Supuesto } from "../api/tipos";
import { useT } from "../i18n";
import { mesesCortos, num, pct } from "../util/formato";
import { Origen } from "./Origen";

// `unidad` es un código estable en español; lo que se enseña es `unidad_texto`, ya traducido por la API
const esProporcion = (s: Supuesto) => s.unidad.startsWith("proporción");
const unidad = (s: Supuesto) => s.unidad_texto ?? s.unidad;

function mostrarValor(s: Supuesto): string {
  const MESES = mesesCortos();
  if (Array.isArray(s.valor)) {
    if (typeof s.valor[0] === "boolean") return (s.valor as boolean[]).map((b, i) => (b ? MESES[i] : null)).filter(Boolean).join(", ");
    return (s.valor as number[]).map((v, i) => `${MESES[i]} ${pct(v, v < 0.1 ? 1 : 0)}`).join(", ");
  }
  if (esProporcion(s)) return pct(s.valor as number, 1);
  return `${num(s.valor as number)} ${unidad(s)}`;
}

interface FilaProps {
  s: Supuesto;
  alCambiar: (clave: string, valor: number | boolean[] | null) => void;
}

function CampoNumero({ s, alCambiar }: FilaProps) {
  const id = useId();
  const tx = useT().supuestos;
  const factor = esProporcion(s) ? 100 : 1;
  const externo = String(Math.round((s.valor as number) * factor * 1000) / 1000);
  const [texto, setTexto] = useState(externo);
  const [error, setError] = useState<string | null>(null);
  // si el valor cambia desde fuera (otro escenario, «volver al valor de partida»), el campo lo sigue
  const [previo, setPrevio] = useState(externo);
  if (externo !== previo) {
    setPrevio(externo);
    setTexto(externo);
  }

  useEffect(() => {
    if (texto === externo) return;
    const t = setTimeout(() => {
      const v = Number(texto.replace(",", "."));
      const min = s.minimo == null ? -Infinity : s.minimo * factor;
      const max = s.maximo == null ? Infinity : s.maximo * factor;
      if (texto.trim() === "" || !Number.isFinite(v)) return setError(tx.escribeNumero);
      if (v < min || v > max) return setError(max === Infinity ? tx.minimo(num(min)) : tx.entre(num(min), num(max)));
      setError(null);
      alCambiar(s.clave, v / factor);
    }, 500);
    return () => clearTimeout(t);
  }, [texto, externo, factor, s, alCambiar, tx]);

  return (
    <>
      <div className="campo-num">
        <input id={id} type="number" inputMode="decimal" value={texto} step="any"
          min={s.minimo == null ? undefined : s.minimo * factor} max={s.maximo == null ? undefined : s.maximo * factor}
          name={s.clave} autoComplete="off"
          aria-invalid={error ? true : undefined}
          aria-describedby={[s.nota ? `${s.clave}-nota` : "", error ? `${id}-e` : ""].filter(Boolean).join(" ") || undefined}
          onChange={(e) => setTexto(e.target.value)} />
        <span aria-hidden="true">{esProporcion(s) ? "%" : unidad(s)}</span>
      </div>
      <label htmlFor={id} className="visualmente-oculto">{s.etiqueta} ({esProporcion(s) ? "%" : unidad(s)})</label>
      {error && <span id={`${id}-e`} className="campo-error" role="alert">{error}</span>}
    </>
  );
}

// Alquilar (0) o comprar (1) el local: dos botones en lugar de un número
function CampoRegimen({ s, alCambiar }: FilaProps) {
  const tx = useT().supuestos;
  const valor = s.valor as number;
  return (
    <div className="meses regimen" role="group" aria-label={tx.regimen}>
      {[tx.alquilar, tx.comprar].map((etq, i) => (
        <button key={etq} type="button" aria-pressed={valor === i} onClick={() => valor !== i && alCambiar(s.clave, i)}>
          {etq}
        </button>
      ))}
    </div>
  );
}

function CampoMeses({ s, alCambiar }: FilaProps) {
  const valor = s.valor as boolean[];
  const t = useT();
  return (
    <div className="meses" role="group" aria-label={t.supuestos.mesesAbiertos}>
      {t.meses.map((m, i) => (
        <button key={m} type="button" aria-pressed={valor[i]}
          onClick={() => alCambiar(s.clave, valor.map((b, j) => (j === i ? !b : b)))}>
          {m}
        </button>
      ))}
    </div>
  );
}

export function TablaSupuestos({ supuestos, alCambiar }: { supuestos: Supuesto[]; alCambiar: FilaProps["alCambiar"] }) {
  const tx = useT().supuestos;
  return (
    <ul className="supuestos">
      {supuestos.map((s) => {
        const meses = s.clave === "meses_abiertos";
        const regimen = s.clave === "local_en_propiedad";
        const editable = s.editable && !Array.isArray(s.valor);
        return (
          <li key={s.clave} className={s.origen === "usuario" ? "es-usuario" : undefined}>
            <div className="sup-cabeza">
              <span className="sup-etiqueta" id={`sup-${s.clave}`}>{s.etiqueta}</span>
              <Origen origen={s.origen} />
            </div>
            <div className="sup-valor">
              {meses ? <CampoMeses s={s} alCambiar={alCambiar} />
                : regimen ? <CampoRegimen s={s} alCambiar={alCambiar} />
                : editable ? <CampoNumero s={s} alCambiar={alCambiar} />
                : <span className="sup-fijo">{mostrarValor(s)}</span>}
              {s.origen === "usuario" && (
                <button type="button" className="boton-texto" onClick={() => alCambiar(s.clave, null)}>
                  {tx.volver}
                </button>
              )}
            </div>
            {s.nota && <p className="nota sup-nota" id={`${s.clave}-nota`}>{s.nota}</p>}
          </li>
        );
      })}
    </ul>
  );
}
