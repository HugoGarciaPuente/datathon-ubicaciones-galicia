"""Idiomas de la API: el catálogo está completo en los tres idiomas y cada petición responde en el suyo."""
import io
import json
import string
import zipfile
from pathlib import Path

import pytest

from app import i18n
from app.dominio import supuestos as sup
from app.dominio.viabilidad import Sector
from app.i18n.fuentes import FUENTES
from app.i18n.textos import MESES, NOMBRES_RUTA, TEXTOS, TRADUCCION_DATOS

RAIZ = Path(__file__).resolve().parents[2]


def _marcadores(texto: str) -> set[str]:
    return {campo for _, campo, _, _ in string.Formatter().parse(texto) if campo}


@pytest.mark.parametrize("clave", sorted(TEXTOS))
def test_cada_texto_esta_en_los_tres_idiomas_con_los_mismos_marcadores(clave):
    textos = TEXTOS[clave]
    assert set(textos) == set(i18n.IDIOMAS)
    assert all(v.strip() for v in textos.values())
    assert _marcadores(textos["gl"]) == _marcadores(textos["es"]) == _marcadores(textos["en"])


def test_meses_rutas_y_datos_completos():
    assert all(len(MESES[i]) == 12 for i in i18n.IDIOMAS)
    assert all(set(n) == set(i18n.IDIOMAS) for n in NOMBRES_RUTA.values())
    assert all(set(n) == {"gl", "en"} for n in TRADUCCION_DATOS.values())


def test_las_fuentes_traducidas_existen_y_no_tocan_url_ni_id():
    ids = {f["fuente_id"] for f in json.loads((RAIZ / "datos" / "fuentes.json").read_text(encoding="utf-8"))}
    for idioma, fichas in FUENTES.items():
        assert set(fichas) == ids, idioma
        for ficha in fichas.values():
            assert not {"fuente_id", "url", "tipo", "fecha_consulta"} & set(ficha)


def test_un_idioma_desconocido_es_espanol():
    with i18n.en_idioma("fr"):
        assert i18n.idioma() == "es"


@pytest.mark.parametrize(("idioma", "numero", "euros", "porcentaje", "cifra"), [
    ("es", "1.234,5", "-1.234 €", "25 %", "0,5"),
    ("gl", "1.234,5", "-1.234 €", "25 %", "0,5"),
    ("en", "1,234.5", "-€1,234", "25%", "0.5"),
])
def test_cifras_con_el_formato_de_cada_idioma(idioma, numero, euros, porcentaje, cifra):
    with i18n.en_idioma(idioma):
        assert i18n.num(1234.5, 1) == numero
        assert i18n.eur(-1234) == euros
        assert i18n.pct(0.25) == porcentaje
        assert i18n.cifra(0.5) == cifra


CTX = sup.Contexto(sector=Sector.BAR, peregrinos_anuales=50_000, reparto_mensual=(1 / 12,) * 12,
                   ocupacion_albergues=(0.5,) * 12, coste_laboral_mes=2000, competidores_300m=2)


def test_los_supuestos_salen_en_el_idioma_pedido_sin_cambiar_los_codigos():
    with i18n.en_idioma("gl"):
        gl = {s.clave: s for s in sup.por_defecto(CTX)}
    with i18n.en_idioma("en"):
        en = {s.clave: s for s in sup.por_defecto(CTX)}
    assert gl["alquiler_mes"].etiqueta == "Aluguer" and en["alquiler_mes"].etiqueta == "Rent"
    assert gl["alquiler_mes"].unidad == en["alquiler_mes"].unidad == "€/mes"     # código estable
    assert en["alquiler_mes"].unidad_texto == "€/month"
    assert "a bar" in en["captura_pct"].nota and "25%" in en["captura_pct"].nota


def test_los_errores_de_rango_hablan_el_idioma_pedido():
    with i18n.en_idioma("en"), pytest.raises(ValueError, match="between 0 and 2,000,000"):
        sup.resolver(CTX, {"peregrinos_anuales": 3_000_000})
    with i18n.en_idioma("gl"), pytest.raises(ValueError, match="entre 0 e 2.000.000"):
        sup.resolver(CTX, {"peregrinos_anuales": 3_000_000})


# ------------------------------------------------------------------ API (necesita la base de datos)
@pytest.fixture(scope="module")
def cliente():
    import psycopg
    from fastapi.testclient import TestClient

    from app.config import Ajustes
    from app.main import crear_app

    a = Ajustes()
    try:
        psycopg.connect(a.database_url, connect_timeout=3).close()
    except psycopg.OperationalError:
        pytest.skip("sin base de datos (ejecuta el pipeline de carga)")
    with TestClient(crear_app(a)) as c:
        yield c


@pytest.mark.db
def test_la_api_responde_en_el_idioma_de_la_peticion(cliente):
    rutas = {r["ruta_id"]: r["nombre"] for r in cliente.get("/api/v1/rutas", params={"lang": "en"}).json()}
    assert rutas["frances"] == "French Way"
    assert cliente.get("/api/v1/rutas").json()[0]["nombre"].startswith("Camino")     # sin lang, español
    tramo = cliente.get("/api/v1/situar", params={"lat": 42.7808, "lon": -7.4142}).json()["tramo_id"]
    r = cliente.post("/api/v1/viabilidad?lang=gl", json={"tramo_id": tramo, "sector": "bar", "supuestos": {}}).json()
    assert "Non é asesoramento financeiro" in r["aviso_legal"]
    assert any(s["etiqueta"] == "Aluguer" for s in r["supuestos"])
    assert r["tramo"]["rutas"][0]["nombre"].startswith("Camiño")
    e = cliente.get("/api/v1/situar", params={"lat": 43.9, "lon": -9.5, "lang": "en"}).json()
    assert e["error"]["mensaje"] == "that point is more than 3 km from the Way"
    v = cliente.get("/api/v1/situar", params={"lat": 50, "lon": 0, "lang": "gl"}).json()
    assert v["error"]["mensaje"] == "Algún dato da petición non é válido."
    f = cliente.get("/api/v1/fuentes", params={"lang": "en"}).json()
    assert next(x for x in f["fuentes"] if x["fuente_id"] == "ine-padron")["atribucion"] == "Fuente: INE"
    assert f["modelo"]["bar"]["nombre"] == "Bar / café"


@pytest.mark.db
@pytest.mark.parametrize("idioma", ["gl", "en"])
def test_los_informes_salen_en_el_idioma_pedido(cliente, idioma):
    tramo = cliente.get("/api/v1/situar", params={"lat": 42.7808, "lon": -7.4142}).json()["tramo_id"]
    cuerpo = {"tramo_id": tramo, "sector": "albergue", "supuestos": {}}
    pdf = cliente.post(f"/api/v1/informes/pdf?lang={idioma}", json=cuerpo)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    xlsx = cliente.post(f"/api/v1/informes/xlsx?lang={idioma}", json=cuerpo)
    assert xlsx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(xlsx.content)) as z:
        libro = z.read("xl/workbook.xml").decode()
        compartidas = z.read("xl/sharedStrings.xml").decode() if "xl/sharedStrings.xml" in z.namelist() else ""
        hojas = "".join(z.read(n).decode() for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
    esperado = {"gl": ("Supostos", "Ano tipo", "non se recupera"), "en": ("Assumptions", "Typical year", "not recovered")}
    hoja_sup, hoja_anio, no_recupera = esperado[idioma]
    assert hoja_sup in libro and hoja_anio in libro
    assert f"'{hoja_sup}'!$B$" in hojas and no_recupera in hojas + compartidas


def test_en_gallego_la_preposicion_se_contrae_con_el_articulo():
    with i18n.en_idioma("gl"):
        assert i18n.t("pdf.titulo", sector=i18n.t("sector.un.bar"), lugar="Barreira") == "Viabilidade dun bar en Barreira"
        nota = i18n.t("sup.captura_pct.nota.0", pct="25 %", articulo=i18n.t("sector.un.tienda"))
        assert "nunha tenda" in nota
        assert "en unha" not in nota
    with i18n.en_idioma("es"):
        assert i18n.t("pdf.titulo", sector=i18n.t("sector.un.bar"), lugar="Barreira") == "Viabilidad de un bar en Barreira"
