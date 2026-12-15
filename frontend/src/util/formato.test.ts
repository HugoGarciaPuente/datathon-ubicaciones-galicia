import { afterEach, describe, expect, it } from "vitest";
import { fijarIdioma, idiomaNavegador } from "../i18n/estado";
import { eur, eurResultado, km, meses, pct, rangoEur, rangoMeses, significativo, variacion } from "./formato";

describe("cifras estimadas", () => {
  it("redondea a dos cifras significativas en cualquier magnitud y signo", () => {
    expect(significativo(40154)).toBe(40000);
    expect(significativo(-25432)).toBe(-25000);
    expect(significativo(0.01378)).toBe(0.014);
    expect(significativo(0)).toBe(0);
  });

  it("un resultado por debajo del 2 % de las ventas se presenta como equilibrio, no como «−22 €»", () => {
    expect(eurResultado(-22, 86000)).toContain("equilibrio");
    expect(eurResultado(-2000, 86000)).not.toContain("equilibrio");
  });

  it("la recuperación pasa a años a partir de dos años y dice cuándo no se recupera", () => {
    expect(meses(18)).toBe("18 meses");
    expect(meses(40)).toBe("3,3 años");
    expect(meses(null)).toBe("más de 10 años");
    expect(rangoMeses(40, null)).toBe("3,3 años a más de 10 años");
  });
});

describe("cifras en cada idioma", () => {
  afterEach(() => fijarIdioma("es"));

  it("español y gallego: punto de millares, coma decimal, € detrás y % con espacio", () => {
    for (const i of ["es", "gl"] as const) {
      fijarIdioma(i);
      expect(eur(-21000)).toBe("-21.000 €");
      expect(pct(0.25)).toBe("25 %");
      expect(km(12.34)).toBe("12,3");
    }
  });

  it("inglés británico: coma de millares, € delante y % pegado", () => {
    fijarIdioma("en");
    expect(eur(-21000)).toBe("-€21,000");
    expect(pct(0.25)).toBe("25%");
    expect(km(12.34)).toBe("12.3");
    expect(rangoEur(-21000, 27000)).toBe("-€21,000 to €27,000");
    expect(meses(null)).toBe("more than 10 years");
    expect(eurResultado(-22, 86000)).toContain("break-even");
  });

  it("gallego: textos propios, no los del español", () => {
    fijarIdioma("gl");
    expect(meses(40)).toBe("3,3 anos");
    expect(meses(null)).toBe("máis de 10 anos");
    expect(rangoMeses(40, null)).toBe("3,3 anos a máis de 10 anos");
  });
});

describe("idioma del navegador", () => {
  it("elige gallego o inglés si van antes; cualquier otro, español", () => {
    expect(idiomaNavegador(["gl-ES", "es-ES"])).toBe("gl");
    expect(idiomaNavegador(["en-US", "es"])).toBe("en");
    expect(idiomaNavegador(["fr-FR", "es-ES"])).toBe("es");
    expect(idiomaNavegador(["fr-FR"])).toBe("es");
    expect(idiomaNavegador([])).toBe("es");
  });
});

describe("variación entre años", () => {
  afterEach(() => fijarIdioma("es"));
  it("lleva signo y redondea a enteros", () => {
    expect(variacion(0.1992)).toBe("+20 %");
    expect(variacion(-0.044)).toBe("−4 %");
    expect(variacion(0)).toBe("0 %");
    expect(variacion(null)).toBe("—");
    fijarIdioma("en");
    expect(variacion(0.697)).toBe("+70%");
  });
});
