// Tabla de supuestos editables. Cada fila dice de dónde sale su valor (oficial, estimación, supuesto o tuyo).
// Los porcentajes se editan en % aunque la API trabaje en proporción.
import { useEffect, useId, useState } from "react";
import type { Supuesto } from "../api/tipos";
import { MESES, num, pct } from "../util/formato";
import { Origen } from "./Origen";

const esProporcion = (s: Supuesto) => s.unidad.startsWith("proporción");

function mostrarValor(s: Supuesto): string {
  if (Array.isArray(s.valor)) {
    if (typeof s.valor[0] === "boolean") return (s.valor as boolean[]).map((b, i) => (b ? MESES[i] : null)).filter(Boolean).join(", ");
    return (s.valor as number[]).map((v, i) => `${MESES[i]} ${pct(v, v < 0.1 ? 1 : 0)}`).join(", ");
  }
  if (esProporcion(s)) return pct(s.valor as number, 1);
  return `${num(s.valor as number)} ${s.unidad}`;
}

interface FilaProps {
  s: Supuesto;
  alCambiar: (clave: string, valor: number | boolean[] | null) => void;
}

function CampoNumero({ s, alCambiar }: FilaProps) {
  const id = useId();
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
      if (texto.trim() === "" || !Number.isFinite(v)) return setError("Escribe un número.");
      if (v < min || v > max) return setError(max === Infinity ? `Mínimo ${num(min)}.` : `Entre ${num(min)} y ${num(max)}.`);
      setError(null);
      alCambiar(s.clave, v / factor);
    }, 500);
    return () => clearTimeout(t);
  }, [texto, externo, factor, s, alCambiar]);

  return (
    <>
      <div className="campo-num">
        <input id={id} type="number" inputMode="decimal" value={texto} step="any"
          min={s.minimo == null ? undefined : s.minimo * factor} max={s.maximo == null ? undefined : s.maximo * factor}
          name={s.clave} autoComplete="off"
          aria-invalid={error ? true : undefined}
          aria-describedby={[s.nota ? `${s.clave}-nota` : "", error ? `${id}-e` : ""].filter(Boolean).join(" ") || undefined}
          onChange={(e) => setTexto(e.target.value)} />
        <span aria-hidden="true">{esProporcion(s) ? "%" : s.unidad}</span>
      </div>
      <label htmlFor={id} className="visualmente-oculto">{s.etiqueta} ({esProporcion(s) ? "%" : s.unidad})</label>
      {error && <span id={`${id}-e`} className="campo-error" role="alert">{error}</span>}
    </>
  );
}

function CampoMeses({ s, alCambiar }: FilaProps) {
  const valor = s.valor as boolean[];
  return (
    <div className="meses" role="group" aria-label="Meses abiertos">
      {MESES.map((m, i) => (
        <button key={m} type="button" aria-pressed={valor[i]}
          onClick={() => alCambiar(s.clave, valor.map((b, j) => (j === i ? !b : b)))}>
          {m}
        </button>
      ))}
    </div>
  );
}

export function TablaSupuestos({ supuestos, alCambiar }: { supuestos: Supuesto[]; alCambiar: FilaProps["alCambiar"] }) {
  return (
    <ul className="supuestos">
      {supuestos.map((s) => {
        const meses = s.clave === "meses_abiertos";
        const editable = s.editable && !Array.isArray(s.valor);
        return (
          <li key={s.clave} className={s.origen === "usuario" ? "es-usuario" : undefined}>
            <div className="sup-cabeza">
              <span className="sup-etiqueta" id={`sup-${s.clave}`}>{s.etiqueta}</span>
              <Origen origen={s.origen} />
            </div>
            <div className="sup-valor">
              {meses ? <CampoMeses s={s} alCambiar={alCambiar} />
                : editable ? <CampoNumero s={s} alCambiar={alCambiar} />
                : <span className="sup-fijo">{mostrarValor(s)}</span>}
              {s.origen === "usuario" && (
                <button type="button" className="boton-texto" onClick={() => alCambiar(s.clave, null)}>
                  Volver al valor de partida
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
