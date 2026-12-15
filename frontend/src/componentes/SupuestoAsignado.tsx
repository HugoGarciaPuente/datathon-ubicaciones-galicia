import type { Analisis } from "../api/tipos";
import { useT } from "../i18n";
import { idioma } from "../i18n/estado";
import { dec, eur, nombreSector, num, pct } from "../util/formato";

function eurTicket(x: number): string {
  if (Math.abs(x - Math.round(x)) < 0.01) return eur(x);
  const d = dec(x, 2);
  return idioma() === "en" ? `€${d}` : `${d} €`;
}

/** Resumen breve y llano del supuesto asignado (valores de partida + ajustes propios) para el punto elegido. */
export function SupuestoAsignado({ a, compacto = false }: { a: Analisis; compacto?: boolean }) {
  const v = useT().simulador.veredicto;
  const mapa = new Map(a.supuestos.map((s) => [s.clave, s.valor]));
  const numVal = (k: string, def = 0) => {
    const x = mapa.get(k);
    return typeof x === "number" && Number.isFinite(x) ? x : def;
  };
  const meses = mapa.get("meses_abiertos");
  const nMeses = Array.isArray(meses) ? meses.filter(Boolean).length : 12;
  const mesesTxt = nMeses === 12 ? v.todoAnio : v.nMeses(nMeses);
  const regimen = numVal("local_en_propiedad", 0);
  const m2 = numVal("superficie_m2", 0);
  const alqMes = numVal("alquiler_mes", 0);
  const invInicial = numVal("inversion_inicial", 0);
  const compraLocal = numVal("compra_local", 0);
  const localTxt = regimen === 1
    ? v.localCompra(eur(invInicial + compraLocal))
    : v.localAlquiler(eur(alqMes));
  const emp = numVal("empleados", 0);
  const equipo = Math.abs(emp - Math.round(emp)) < 0.05 ? num(emp) : dec(emp, 1);
  const nUsuario = a.supuestos.filter((s) => s.origen === "usuario").length;

  let resumen: string;
  if (a.sector === "albergue") {
    resumen = v.supuestoAlbergue({
      plazas: num(numVal("plazas", 0)),
      m2: num(m2),
      precio: eurTicket(numVal("ticket_medio", 0)),
      meses: mesesTxt,
      equipo,
      local: localTxt,
      factor: dec(numVal("factor_ocupacion", 1), 2),
    });
  } else {
    resumen = v.supuestoComercio({
      sector: nombreSector(a.sector),
      m2: num(m2),
      ticket: eurTicket(numVal("ticket_medio", 0)),
      meses: mesesTxt,
      equipo,
      local: localTxt,
      localesDia: num(numVal("clientes_locales_dia", 0)),
      captura: pct(numVal("captura_pct", 0), 1),
    });
  }

  return (
    <div className={compacto ? "supuesto-asignado compacto" : "supuesto-asignado"}>
      <p className="supuesto-asignado-titulo">{v.supuestoTitulo}</p>
      <p className="supuesto-asignado-texto">
        {resumen}
        {nUsuario > 0 && v.conTusCambios(nUsuario)}
      </p>
    </div>
  );
}
