"""API contra la base de datos cargada (marca «db»). Comprueban hechos que pueden fallar de verdad: que la
referenciación lineal da los km que publican las guías, que los flujos suman los totales oficiales, que el simulador
respeta los supuestos editados y que los errores tienen siempre la misma forma."""
import io
import zipfile

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import Ajustes
from app.main import crear_app

pytestmark = pytest.mark.db
SARRIA = {"lat": 42.7808, "lon": -7.4142}


@pytest.fixture(scope="module")
def cliente():
    a = Ajustes()
    try:
        psycopg.connect(a.database_url, connect_timeout=3).close()
    except psycopg.OperationalError:
        pytest.skip("sin base de datos (ejecuta el pipeline de carga)")
    with TestClient(crear_app(a)) as c:
        yield c


@pytest.fixture(scope="module")
def tramo_sarria(cliente):
    return cliente.get("/api/v1/situar", params=SARRIA).json()["tramo_id"]


def test_salud(cliente):
    r = cliente.get("/api/v1/salud").json()
    assert r["estado"] == "ok" and r["tramos"] > 2000


def test_sarria_esta_a_unos_115_km_de_santiago_por_el_frances(cliente, tramo_sarria):
    rutas = {r["ruta_id"]: r for r in cliente.get(f"/api/v1/tramos/{tramo_sarria}").json()["rutas"]}
    assert 110 <= rutas["frances"]["km_santiago"] <= 120     # FEAACS: 114-116 km según la variante


def test_el_flujo_llegando_a_santiago_suma_los_totales_oficiales(cliente):
    rutas = {r["ruta_id"]: r["compostelas"] for r in cliente.get("/api/v1/rutas").json()}
    perfil = cliente.get("/api/v1/rutas/frances/perfil", params={"paso_km": 5}).json()["tramos"]
    ultimo = min(perfil, key=lambda t: t["km_desde"])
    # el Norte (desde Arzúa) y el Primitivo (desde Melide) caminan por el Francés los últimos kilómetros
    assert ultimo["peregrinos"] == rutas["frances"] + rutas["norte"] + rutas["primitivo"]


def test_el_perfil_va_de_la_entrada_a_santiago_y_crece_en_sarria(cliente):
    perfil = cliente.get("/api/v1/rutas/frances/perfil", params={"paso_km": 10}).json()["tramos"]
    kms = [t["km_desde"] for t in perfil]
    assert kms == sorted(kms, reverse=True)
    antes = next(t for t in perfil if t["km_desde"] == 120)
    despues = next(t for t in perfil if t["km_desde"] == 100)
    assert despues["peregrinos"] > 2 * antes["peregrinos"]   # 161.921 compostelas empiezan en Sarria


def test_las_etapas_son_contiguas(cliente):
    etapas = cliente.get("/api/v1/rutas/frances/etapas").json()["etapas"]
    assert etapas[0]["inicio"] == "O Cebreiro" and etapas[-1]["fin"] == "Santiago de Compostela"
    for a, b in zip(etapas, etapas[1:], strict=False):
        assert a["fin"] == b["inicio"] and a["km_fin"] == b["km_inicio"]


def test_situar_fuera_del_camino_da_404_con_el_formato_de_error(cliente):
    r = cliente.get("/api/v1/situar", params={"lat": 42.1, "lon": -6.9})     # montes de Ourense, lejos del Camino
    assert r.status_code == 404
    assert set(r.json()["error"]) == {"codigo", "mensaje"}


def test_coordenadas_fuera_de_galicia_no_se_aceptan(cliente):
    r = cliente.get("/api/v1/situar", params={"lat": 40.4, "lon": -3.7})
    assert r.status_code == 422 and r.json()["error"]["detalles"]


def test_escenarios_ordenados_y_supuesto_del_usuario_aplicado(cliente, tramo_sarria):
    base = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar"}).json()
    res = base["resultados"]
    assert res["pesimista"]["resultado"] <= res["base"]["resultado"] <= res["optimista"]["resultado"]
    assert base["rango_resultado"] == [res["pesimista"]["resultado"], res["optimista"]["resultado"]]
    caro = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar",
                                                    "supuestos": {"ticket_medio": 12}}).json()
    assert caro["resultados"]["base"]["ventas"] == pytest.approx(2 * res["base"]["ventas"], rel=0.05)
    assert next(s for s in caro["supuestos"] if s["clave"] == "ticket_medio")["origen"] == "usuario"


def test_las_cifras_salen_redondeadas_a_dos_cifras_significativas(cliente, tramo_sarria):
    r = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "restaurante"}).json()
    for v in (r["resultados"]["base"]["ventas"], r["resultados"]["base"]["resultado"]):
        digitos = str(abs(int(v))).rstrip("0")
        assert len(digitos) <= 2


def test_no_se_puede_cambiar_un_dato_oficial(cliente, tramo_sarria):
    r = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "albergue",
                                                 "supuestos": {"ocupacion_mensual": [0.9] * 12}})
    assert r.status_code == 422 and "oficial" in r.json()["error"]["mensaje"]


def test_comparar_no_copia_la_demanda_de_un_punto_a_otro(cliente, tramo_sarria):
    otro = cliente.get("/api/v1/situar", params={"lat": 42.6996, "lon": -7.0435}).json()["tramo_id"]   # O Cebreiro
    r = cliente.post("/api/v1/comparar", json={"tramos": [tramo_sarria, otro], "sector": "bar",
                                               "supuestos": {"peregrinos_anuales": 1, "ticket_medio": 7}}).json()
    pere = [next(s for s in p["supuestos"] if s["clave"] == "peregrinos_anuales") for p in r["puntos"]]
    assert all(p["origen"] == "modelo" for p in pere) and pere[0]["valor"] > pere[1]["valor"]
    assert all(next(s for s in p["supuestos"] if s["clave"] == "ticket_medio")["valor"] == 7 for p in r["puntos"])


def test_comparar_rechaza_tramos_repetidos(cliente, tramo_sarria):
    r = cliente.post("/api/v1/comparar", json={"tramos": [tramo_sarria, tramo_sarria], "sector": "bar"})
    assert r.status_code == 422


def test_informes_pdf_y_xlsx(cliente, tramo_sarria):
    p = cliente.post("/api/v1/informes/pdf", json={"tramo_id": tramo_sarria, "sector": "albergue"})
    assert p.status_code == 200 and p.content[:5] == b"%PDF-"
    assert "attachment" in p.headers["content-disposition"]
    x = cliente.post("/api/v1/informes/xlsx", json={"tramo_id": tramo_sarria, "sector": "bar"})
    hojas = zipfile.ZipFile(io.BytesIO(x.content)).namelist()
    assert "xl/workbook.xml" in hojas and sum(h.startswith("xl/worksheets/sheet") for h in hojas) == 4


def test_cabeceras_de_seguridad_y_cache(cliente):
    r = cliente.get("/api/v1/rutas")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "max-age" in r.headers["cache-control"]
    assert cliente.post("/api/v1/viabilidad", json={"tramo_id": 0, "sector": "bar"}).headers["cache-control"] == "no-store"


def test_municipio_su_punto_de_referencia_es_el_de_mas_paso(cliente):
    m = cliente.get("/api/v1/municipios/27057").json()  # Sarria
    frances = next(c for c in m["camino"] if c["ruta_id"] == "frances")
    assert frances["peregrinos_max"] >= frances["peregrinos"]
    ficha = cliente.get(f"/api/v1/tramos/{frances['tramo_referencia']}").json()
    assert round(ficha["tramo"]["peregrinos_anuales"]) == frances["peregrinos_max"]


def test_rutas_inexistentes_usan_el_formato_de_error(cliente):
    r = cliente.get("/api/v1/no-existe")
    assert r.status_code == 404
    assert r.json()["error"]["codigo"] == 404


def test_cada_etapa_trae_el_tramo_de_su_final(cliente):
    etapas = cliente.get("/api/v1/rutas/frances/etapas").json()["etapas"]
    sarria = next(e for e in etapas if e["fin"] == "Sarria")
    ficha = cliente.get(f"/api/v1/tramos/{sarria['tramo_fin']}").json()
    assert ficha["tramo"]["municipio"] == "Sarria"


def test_el_rango_va_del_peor_al_mejor_aunque_se_inviertan_los_escenarios(cliente, tramo_sarria):
    # el usuario llama «pesimista» a un escenario mejor que el «optimista»: el rango no puede salir al revés
    esc = {"pesimista": {"demanda": 1.5, "ticket": 1.2, "costes": 0.8}, "base": {},
           "optimista": {"demanda": 0.5, "ticket": 0.9, "costes": 1.3}}
    r = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar", "escenarios": esc}).json()
    bajo, alto = r["rango_resultado"]
    assert bajo == r["resultados"]["optimista"]["resultado"] < alto == r["resultados"]["pesimista"]["resultado"]
    rec = [m if m is not None else 10**9 for m in r["rango_recuperacion_meses"]]
    assert rec == sorted(rec)


def test_comparar_aplica_los_escenarios_editados(cliente, tramo_sarria):
    otro = cliente.get("/api/v1/situar", params={"lat": 42.9268, "lon": -8.1636}).json()["tramo_id"]
    esc = {"pesimista": {"demanda": 0.5}, "base": {}, "optimista": {}}
    defecto = cliente.post("/api/v1/comparar", json={"tramos": [tramo_sarria, otro], "sector": "bar"}).json()
    editado = cliente.post("/api/v1/comparar", json={"tramos": [tramo_sarria, otro], "sector": "bar", "escenarios": esc}).json()
    for d, e in zip(defecto["puntos"], editado["puntos"], strict=True):
        assert e["escenarios"]["pesimista"]["demanda"] == 0.5
        assert e["rango_resultado"][0] < d["rango_resultado"][0]


def test_afluencia_cuadra_con_los_totales_oficiales(cliente):
    a = cliente.get("/api/v1/afluencia").json()
    assert a["anios"] == ["2023", "2024", "2025"]
    # el total del año es la suma de sus meses, y los caminos de la tabla no pueden sumar más que eso
    for anio in a["anios"]:
        assert a["total"][anio] == pytest.approx(sum(a["meses"][anio]))
        assert a["total_rutas"][anio] <= a["total"][anio]
    frances = next(r for r in a["rutas"] if r["ruta_id"] == "frances")
    assert frances["anios"]["2025"] == 241_995 and a["rutas"][0]["ruta_id"] == "frances"
    e = a["estacionalidad"]
    assert len(e["meses_temporada"]) == 4 and 0.4 < e["cuota_temporada"] < 0.8 and e["cuota_nov_feb"] < 0.1


def test_ranking_un_concello_una_vez_y_ordenado(cliente):
    r = cliente.get("/api/v1/ranking", params={"sector": "bar", "n": 20}).json()
    municipios = [f["municipio"] for f in r["mejores"]]
    assert len(municipios) == len(set(municipios)) == 20
    resultados = [f["resultado"] for f in r["mejores"]]
    assert resultados == sorted(resultados, reverse=True)
    assert 0 < r["positivos"] <= r["lugares"]
    # el primero se puede abrir en el simulador y da el mismo resultado base
    f = r["mejores"][0]
    v = cliente.post("/api/v1/viabilidad", json={"tramo_id": f["tramo_id"], "sector": "bar", "supuestos": {}}).json()
    assert v["resultados"]["base"]["resultado"] == f["resultado"]


def test_ranking_filtra_por_camino(cliente):
    r = cliente.get("/api/v1/ranking", params={"sector": "tienda", "ruta": "ingles"}).json()
    assert r["mejores"] and all(f["ruta_id"] == "ingles" for f in r["mejores"])


def test_viabilidad_incluye_probabilistico_xai_gemelos_y_supervivencia(cliente, tramo_sarria):
    r = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar"}).json()
    prob = r["probabilistico"]
    assert prob["n_simulaciones"] == 2500
    assert 0.0 <= prob["probabilidad_rentable"] <= 1.0
    p = prob["percentiles_resultado"]
    assert p["p10"] <= p["p50"] <= p["p90"]
    assert prob["colchon_caja_p95"] >= 0
    assert len(prob["sensibilidad_global"]) >= 3
    mod = r["modelo_punto"]
    assert mod["cuota_huff"] is not None and 0 < mod["cuota_huff"] <= 1
    assert len(mod["factores"]) >= 4
    assert len(mod["gemelos"]) == 3
    surv = r["supervivencia_sector"]
    assert surv is not None and surv["provincia"] == "Lugo" and surv["jovenes_3t"] is not None
    # Benchmark y ablación visibles en /api/v1/fuentes
    f = cliente.get("/api/v1/fuentes").json()
    assert "benchmark_etapa1" in f["modelo"]["bar"]
    assert "ablacion" in f["modelo"]["bar"]
    assert "val_slices" in f["modelo"]["bar"]


def test_finales_de_etapa_y_recomendacion_inversion_en_toda_la_api(cliente, tramo_sarria):
    # Mapa: tramos y GeoJSON de finales de etapa
    tm = cliente.get("/api/v1/mapa/tramos").json()
    assert "es_fin_etapa" in tm["campos"]
    assert any(tm["campos"]["es_fin_etapa"])
    et = cliente.get("/api/v1/mapa/etapas.geojson").json()
    assert et["features"] and all("tramo_id" in feat["properties"] for feat in et["features"])
    # Buscador
    busq = cliente.get("/api/v1/buscar", params={"q": "Sarria"}).json()
    assert busq and all("es_fin_etapa" in item for item in busq)
    assert any(item["es_fin_etapa"] for item in busq)
    # Municipio (Sarria = 27057)
    mun = cliente.get("/api/v1/municipios/27057").json()
    assert mun["municipio"]["es_fin_etapa"] is True
    assert any(c["es_fin_etapa"] for c in mun["camino"])
    # Viabilidad: gemelos con es_fin_etapa + recomendacion personalizada con métricas de inversión
    v = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar"}).json()
    assert all("es_fin_etapa" in g for g in v["modelo_punto"]["gemelos"])
    rec = v["recomendacion"]
    assert rec is not None
    assert "palancas" in rec and "inversion_recomendada" in rec and "meses_recuperacion_recomendado" in rec
    if rec["hay_mejora"]:
        # Aplicar la recomendación en una segunda llamada debe ser válido
        v2 = cliente.post("/api/v1/viabilidad", json={
            "tramo_id": tramo_sarria, "sector": "bar", "supuestos": rec["cambios_aplicables"],
        }).json()
        assert v2["probabilistico"]["percentiles_resultado"]["p50"] >= v["probabilistico"]["percentiles_resultado"]["p50"] - 1500


def test_endurecimiento_seguridad_y_limites_entrada(cliente, tramo_sarria):
    # M-1: entero > 32 bits rechazado con 422 en el borde, nunca 500 de PostgreSQL
    assert cliente.get("/api/v1/tramos/9999999999").status_code == 422
    assert cliente.post("/api/v1/viabilidad", json={"tramo_id": 9_999_999_999, "sector": "bar"}).status_code == 422
    # M-2: claves extra en escenarios rechazadas en Pydantic con 422
    esc_mal = {"pesimista": {}, "base": {}, "optimista": {}, "extra": {}}
    assert cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar", "escenarios": esc_mal}).status_code == 422
    # L-1: meses_abiertos con tipo incorrecto devuelve 422 localizado, no TypeError crudo
    r_mes = cliente.post("/api/v1/viabilidad", json={"tramo_id": tramo_sarria, "sector": "bar", "supuestos": {"meses_abiertos": 123}})
    assert r_mes.status_code == 422
    assert "has no len" not in r_mes.text
    # L-2: comodines o espacios en /buscar devuelven [] sin barrido general
    assert cliente.get("/api/v1/buscar", params={"q": "  "}).json() == []
    assert cliente.get("/api/v1/buscar", params={"q": "%%"}).json() == []
    # L-3: ruta_id con caracteres no permitidos rechazado con 422
    assert cliente.get("/api/v1/rutas/frances$bad/perfil").status_code == 422
    # M-4: cabeceras de seguridad endurecidas (COOP, CORP, object-src 'none')
    r_ok = cliente.get("/api/v1/rutas")
    assert r_ok.headers["cross-origin-opener-policy"] == "same-origin"
    assert r_ok.headers["cross-origin-resource-policy"] in ("same-origin", "same-site")
    assert "object-src 'none'" in r_ok.headers["content-security-policy"]
    # Comparar sin recomendacion omite el optimizador manteniendo el contrato
    otro = cliente.get("/api/v1/situar", params={"lat": 42.9268, "lon": -8.1636}).json()["tramo_id"]
    r_cmp = cliente.post("/api/v1/comparar", json={
        "tramos": [tramo_sarria, otro], "sector": "bar", "incluir_recomendacion": False,
    })
    assert r_cmp.status_code == 200
    assert all(p["recomendacion"] is None for p in r_cmp.json()["puntos"])
