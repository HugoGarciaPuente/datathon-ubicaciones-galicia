import { Link } from "react-router-dom";
import { usePerfil, useRutas } from "../api/cliente";
import type { Etapa, Perfil as TPerfil } from "../api/tipos";
import { Mojon } from "../componentes/Mojon";
import { TablaDatos } from "../graficos/comun";
import { PerfilRuta } from "../graficos/PerfilRuta";
import { useEstadoUrl } from "../estado/url";
import { useT } from "../i18n";
import { km, num } from "../util/formato";

const PASOS = [5, 10] as const;

export function Perfil() {
  const { p, fijar } = useEstadoUrl();
  const rutas = useRutas();
  const ruta = p.get("ruta") ?? "frances";
  const paso = Number(p.get("paso")) === 10 ? 10 : 5;
  const etapaTxt = p.get("etapa");
  const etapaSel = etapaTxt && /^\d{1,2}$/.test(etapaTxt) ? Number(etapaTxt) : null;
  const perfil = usePerfil(ruta, paso);
  const d = perfil.data;
  const etapa = d?.etapas.find((e) => e.orden === etapaSel) ?? null;
  const tx = useT();
  const t = tx.perfil;
  const c = t.col;

  return (
    <div className="pagina">
      <header>
        <h1>{t.h1}</h1>
        <p>{t.intro}</p>
      </header>

      <div className="controles" role="group" aria-label={t.controles}>
        <label className="campo">
          {t.ruta}
          <select value={ruta} onChange={(e) => fijar({ ruta: e.target.value, etapa: null })}>
            {(rutas.data ?? []).map((r) => (
              <option key={r.ruta_id} value={r.ruta_id}>{t.opcionRuta(r.nombre, km(r.longitud_km))}</option>
            ))}
          </select>
        </label>
        <div className="campo">
          <span id="paso-etq">{t.agrupar}</span>
          <div className="segmentado" role="group" aria-labelledby="paso-etq">
            {PASOS.map((k) => (
              <button key={k} type="button" aria-pressed={paso === k} onClick={() => fijar({ paso: k }, { reemplazar: true })}>
                {k} km
              </button>
            ))}
          </div>
        </div>
      </div>

      {perfil.isError && <p className="aviso error">{t.error(perfil.error.message)}</p>}
      {!d && perfil.isLoading && <p className="cargando">{t.cargando}</p>}
      {d && (
        <>
          <Resumen d={d} />
          <section className="bloque" aria-labelledby="perfil-graf">
            <h2 id="perfil-graf" className="visualmente-oculto">{t.graficoH2}</h2>
            <PerfilRuta tramos={d.tramos} etapas={d.etapas} longitud={d.ruta.longitud_km} etapaSel={etapaSel}
              alElegirEtapa={(o) => fijar({ etapa: o === etapaSel ? null : o }, { reemplazar: true })} />
            <TablaDatos resumen={t.verTabla}>
              <table>
                <thead>
                  <tr>
                    <th>{c.kmSantiago}</th><th className="n">{c.peregrinosAnio}</th><th className="n">{c.diaPunta}</th>
                    <th className="n">{c.bares}</th><th className="n">{c.restaurantes}</th><th className="n">{c.tiendas}</th>
                    <th className="n">{c.plazasAlbergue}</th><th className="n">{c.plazasPor100}</th>
                  </tr>
                </thead>
                <tbody>
                  {d.tramos.map((tr) => (
                    <tr key={tr.km_desde}>
                      <td>{tx.comun.rango(km(tr.km_hasta), km(tr.km_desde))}</td>
                      <td className="n">{num(tr.peregrinos)}</td>
                      <td className="n">{num(tr.peregrinos_dia_pico)}</td>
                      <td className="n">{tr.bar}</td><td className="n">{tr.restaurante}</td><td className="n">{tr.tienda}</td>
                      <td className="n">{num(tr.plazas_albergue)}</td>
                      <td className="n">{tr.plazas_por_100_peregrinos_pico == null ? "—" : num(tr.plazas_por_100_peregrinos_pico)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TablaDatos>
          </section>

          {etapa && <FichaEtapa etapa={etapa} ruta={d.ruta.nombre} />}

          <section className="bloque" aria-labelledby="etapas-t">
            <h2 id="etapas-t">{t.etapasH2}</h2>
            <p className="nota">{t.etapasNota}</p>
            <div className="tabla-scroll">
              <table className="tabla-etapas">
                <thead>
                  <tr>
                    <th>{c.etapa}</th><th className="n">{c.km}</th><th className="n">{c.peregrinosAnio}</th>
                    <th className="n">{c.bares}</th><th className="n">{c.restaurantes}</th><th className="n">{c.tiendas}</th>
                    <th className="n">{c.plazasFinal}</th>
                  </tr>
                </thead>
                <tbody>
                  {d.etapas.map((e) => (
                    <tr key={e.orden} aria-current={e.orden === etapaSel ? "true" : undefined}>
                      <td>
                        <button type="button" className="boton-texto" onClick={() => fijar({ etapa: e.orden }, { reemplazar: true })}>
                          {t.filaEtapa(e.orden, e.inicio, e.fin)}
                        </button>
                      </td>
                      <td className="n">{km(e.longitud_km)}</td>
                      <td className="n">{num(e.peregrinos)}</td>
                      <td className="n">{e.bar}</td><td className="n">{e.restaurante}</td><td className="n">{e.tienda}</td>
                      <td className="n">{num(e.plazas_albergue_fin)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function Resumen({ d }: { d: TPerfil }) {
  const ultimo = d.tramos.find((t) => t.km_desde === 0);
  const primero = d.tramos[0];
  const t = useT().perfil.resumen;
  return (
    <dl className="cifras">
      <div>
        <dt>{t.compostelas(d.ruta.compostelas_anio)}</dt>
        <dd>{num(d.ruta.compostelas)}</dd>
        <dd className="fuente">{t.fuenteOficina}</dd>
      </div>
      <div>
        <dt>{t.entrada(d.ruta.entrada)}</dt>
        <dd>{num(primero?.peregrinos)}</dd>
        <dd className="fuente">{t.estFlujo}</dd>
      </div>
      <div>
        <dt>{t.ultimos}</dt>
        <dd>{num(ultimo?.peregrinos)}</dd>
        <dd className="fuente">{t.estFlujo}</dd>
      </div>
      <div>
        <dt>{t.kmGalicia}</dt>
        <dd>{km(d.ruta.longitud_km)}</dd>
        <dd className="fuente">{t.fuenteEje}</dd>
      </div>
    </dl>
  );
}

function FichaEtapa({ etapa, ruta }: { etapa: Etapa; ruta: string }) {
  const q = (sector: string) => `/simulador?tramo=${etapa.tramo_fin}&sector=${sector}`;
  const tx = useT();
  const t = tx.perfil.fichaEtapa;
  return (
    <section className="bloque ficha-etapa" aria-labelledby="ficha-etapa-t">
      <Mojon kmSantiago={etapa.km_fin} ruta={ruta} lugar={etapa.fin} />
      <div>
        <h2 id="ficha-etapa-t">{tx.comun.etapa(etapa.orden, etapa.inicio, etapa.fin)}</h2>
        <p className="secundario">
          {t.texto({
            km: km(etapa.longitud_km), municipios: etapa.municipios?.join(", ") ?? "—", peregrinos: num(etapa.peregrinos),
            albergues: etapa.albergues_fin, plazas: num(etapa.plazas_albergue_fin), bares: etapa.bar,
            restaurantes: etapa.restaurante, tiendas: etapa.tienda,
          })}
        </p>
        {etapa.tramo_fin != null && (
          <div className="acciones">
            <Link className="boton" to={q("albergue")}>{t.albergue}</Link>
            <Link className="boton secundario" to={q("bar")}>{t.bar}</Link>
            <Link className="boton secundario" to={`/mapa?tramo=${etapa.tramo_fin}`}>{tx.comun.verEnMapa}</Link>
          </div>
        )}
      </div>
    </section>
  );
}
