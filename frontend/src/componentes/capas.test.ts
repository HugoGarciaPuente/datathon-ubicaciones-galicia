import { afterEach, describe, expect, it } from "vitest";
import { fijarIdioma } from "../i18n/estado";
import type { TramosMapa } from "../api/tipos";
import { definirCapa } from "./capas";

// Tres tramos: sin peregrinos, con peregrinos y sin bares, con peregrinos y muchos bares
function datos(): TramosMapa {
  return {
    n: 3,
    campos: {
      tramo_id: [1, 2, 3],
      lon: [0, 0, 0],
      lat: [0, 0, 0],
      peregrinos: [0, 50000, 200000],
      peregrinos_dia_pico: [0, 200, 1000],
      flujo_asignado: [false, true, true],
      ruta_principal: ["a", "a", "a"],
      rutas: [["a"], ["a"], ["a"]],
      km: [null, 50, 10],
      bar: [3, 0, 30],
      restaurante: [0, 0, 0],
      tienda: [0, 0, 0],
      albergue: [0, 0, 2],
      plazas_albergue: [0, 0, 150],
      indice: [{}, { bar: 35 }, { bar: 100 }],
    },
  };
}

describe("capas del mapa", () => {
  it("demanda: una variante sin flujo asignado va a «sin flujo», no al tono más claro", () => {
    const def = definirCapa("demanda", "bar", datos());
    expect(def.clases[def.clasificar(0)]?.etiqueta).toBe("sin flujo asignado");
    expect(def.clases[def.clasificar(1)]?.etiqueta).toBe("30.000 a 80.000");
    expect(def.clases[def.clasificar(2)]?.etiqueta).toBe("150.000 o más");
  });

  it("saturación: sin peregrinos no hay ratio; sin oferta es distinto de poca oferta", () => {
    const def = definirCapa("saturacion", "bar", datos());
    expect(def.clases[def.clasificar(0)]?.etiqueta).toBe("sin peregrinos");
    expect(def.clases[def.clasificar(1)]?.etiqueta).toBe("sin oferta");
    // 30 bares para 1.000 peregrinos al día = 30 por cada 1.000: la clase más saturada
    expect(def.clases[def.clasificar(2)]?.etiqueta).toBe("20 o más");
  });

  it("saturación de albergues: plazas por cada 100 peregrinos del día punta", () => {
    const def = definirCapa("saturacion", "albergue", datos());
    // 150 plazas para 1.000 peregrinos = 15 por cada 100: tramo 15 a 40
    expect(def.clases[def.clasificar(2)]?.etiqueta).toBe("15 a 40");
  });

  it("índice: el percentil 100 cae en la última clase y la falta de índice no se pinta como bajo", () => {
    const def = definirCapa("indice", "bar", datos());
    expect(def.clases[def.clasificar(2)]?.etiqueta).toBe("80 a 100");
    expect(def.clases[def.clasificar(0)]?.etiqueta).toBe("sin índice");
  });
});

describe("capas del mapa en inglés", () => {
  afterEach(() => fijarIdioma("es"));
  it("las etiquetas de clase y el título salen del diccionario y con cifras en-GB", () => {
    fijarIdioma("en");
    const def = definirCapa("demanda", "bar", datos());
    expect(def.titulo).toBe("Pilgrims passing per year");
    expect(def.clases[def.clasificar(1)]?.etiqueta).toBe("30,000 to 80,000");
    expect(def.clases[def.clasificar(0)]?.etiqueta).toBe("no flow assigned");
  });
});
