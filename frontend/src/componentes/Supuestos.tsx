// Tabla de supuestos editables. Cada fila dice de dónde sale su valor (oficial, estimación, supuesto o tuyo).
// Los porcentajes se editan en % aunque la API trabaje en proporción.
import { memo, useEffect, useId, useState } from "react";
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

function CampoNumero({ s, inputId, alCambiar }: FilaProps & { inputId: string }) {
  const tx = useT().supuestos;
  const factor = esProporcion(s) ? 100 : 1;
  const externo = String(Math.round((s.valor as number) * factor * 1000) / 1000);
  const [texto, setTexto] = useState(externo);
  const [error, setError] = useState<string | null>(null);
  // si el valor cambia desde fuera (otro escenario, «volver al valor de partida»), el campo lo sigue y limpia errores
  const [previo, setPrevio] = useState(externo);
  if (externo !== previo) {
    setPrevio(externo);
    setTexto(externo);
    if (error) setError(null);
  }

  const { clave, minimo, maximo } = s;
  useEffect(() => {
    if (texto === externo) return;
    const t = setTimeout(() => {
      const v = Number(texto.replace(",", "."));
      const min = minimo == null ? -Infinity : minimo * factor;
      const max = maximo == null ? Infinity : maximo * factor;
      if (texto.trim() === "" || !Number.isFinite(v)) return setError(tx.escribeNumero);
      if (v < min || v > max) return setError(max === Infinity ? tx.minimo(num(min)) : tx.entre(num(min), num(max)));
      setError(null);
      alCambiar(clave, v / factor);
    }, 500);
    return () => clearTimeout(t);
  }, [texto, externo, factor, clave, minimo, maximo, alCambiar, tx]);

  return (
    <>
      <div className="campo-num">
        <input id={inputId} type="number" inputMode="decimal" value={texto} step="any"
          min={minimo == null ? undefined : minimo * factor} max={maximo == null ? undefined : maximo * factor}
          name={clave} autoComplete="off"
          aria-invalid={error ? true : undefined}
          aria-describedby={[s.nota ? `${clave}-nota` : "", error ? `${inputId}-e` : ""].filter(Boolean).join(" ") || undefined}
          onChange={(e) => setTexto(e.target.value)} />
        <span aria-hidden="true">{esProporcion(s) ? "%" : unidad(s)}</span>
      </div>
      {error && <span id={`${inputId}-e`} className="campo-error" role="alert">{error}</span>}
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

/** Lo que más mueve el resultado y conviene revisar primero; el resto queda plegado (y a la vista si lo cambias). */
const ESENCIALES = new Set([
  "peregrinos_anuales", "captura_pct", "plazas", "factor_ocupacion", "ticket_medio", "meses_abiertos", "empleados",
  "local_en_propiedad",
]);

function Fila({ s, alCambiar }: FilaProps) {
  const tx = useT().supuestos;
  const inputId = useId();
  const meses = s.clave === "meses_abiertos";
  const regimen = s.clave === "local_en_propiedad";
  const editable = s.editable && !Array.isArray(s.valor);
  const esNumero = !meses && !regimen && editable;
  return (
    <li className={s.origen === "usuario" ? "es-usuario" : undefined}>
      <div className="sup-cabeza">
        {esNumero ? (
          <label htmlFor={inputId} className="sup-etiqueta" id={`sup-${s.clave}`}>
            {s.etiqueta}<span className="visualmente-oculto"> ({esProporcion(s) ? "%" : unidad(s)})</span>
          </label>
        ) : (
          <span className="sup-etiqueta" id={`sup-${s.clave}`}>{s.etiqueta}</span>
        )}
        <Origen origen={s.origen} />
      </div>
      <div className="sup-valor">
        {meses ? <CampoMeses s={s} alCambiar={alCambiar} />
          : regimen ? <CampoRegimen s={s} alCambiar={alCambiar} />
          : editable ? <CampoNumero s={s} inputId={inputId} alCambiar={alCambiar} />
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
}

export const TablaSupuestos = memo(function TablaSupuestos({ supuestos, alCambiar }: { supuestos: Supuesto[]; alCambiar: FilaProps["alCambiar"] }) {
  const tx = useT().supuestos;
  const visible = (s: Supuesto) => ESENCIALES.has(s.clave) || s.origen === "usuario";
  const resto = supuestos.filter((s) => !visible(s));
  return (
    <>
      <ul className="supuestos">
        {supuestos.filter(visible).map((s) => <Fila key={s.clave} s={s} alCambiar={alCambiar} />)}
      </ul>
      {resto.length > 0 && (
        <details className="mas-supuestos">
          <summary>{tx.mas(resto.length)}</summary>
          <p className="nota">{tx.masNota}</p>
          <ul className="supuestos">
            {resto.map((s) => <Fila key={s.clave} s={s} alCambiar={alCambiar} />)}
          </ul>
        </details>
      )}
    </>
  );
});
