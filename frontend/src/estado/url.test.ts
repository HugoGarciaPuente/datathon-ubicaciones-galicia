import { describe, expect, it } from "vitest";
import { cambiosComunes, escribirSupuesto, leerEscenarios, leerSupuestos } from "./url";

describe("supuestos en la URL", () => {
  it("ida y vuelta de números y meses abiertos", () => {
    let p = new URLSearchParams("tramo=12&sector=bar");
    p = escribirSupuesto(p, "ticket_medio", 7.5);
    p = escribirSupuesto(p, "superficie_m2", 60);
    p = escribirSupuesto(p, "meses_abiertos", [false, false, true, true, true, true, true, true, true, true, false, false]);
    expect(p.toString()).toContain("s.meses_abiertos=001111111100");
    expect(leerSupuestos(p)).toEqual({
      ticket_medio: 7.5,
      superficie_m2: 60,
      meses_abiertos: [false, false, true, true, true, true, true, true, true, true, false, false],
    });
  });

  it("borrar un supuesto lo devuelve a su valor por defecto", () => {
    const p = escribirSupuesto(new URLSearchParams("s.alquiler_mes=900"), "alquiler_mes", null);
    expect(leerSupuestos(p)).toEqual({});
  });

  it("ignora valores manipulados en vez de mandarlos a la API", () => {
    const p = new URLSearchParams("s.ticket_medio=abc&s.meses_abiertos=10&s.__proto__=1&s.constructor=1&s.prototype=1&s.alquiler_mes=");
    expect(leerSupuestos(p)).toEqual({});
  });
});

describe("escenarios en la URL", () => {
  it("sin parámetros usa los de la API", () => {
    expect(leerEscenarios(new URLSearchParams("tramo=1"))).toBeUndefined();
  });

  it("completa los no indicados con los valores por defecto y descarta los fuera de rango", () => {
    const e = leerEscenarios(new URLSearchParams("e.pesimista=0.5,0.9,1.2&e.optimista=9,1,1"));
    expect(e?.pesimista).toEqual({ demanda: 0.5, ticket: 0.9, costes: 1.2 });
    expect(e?.optimista).toEqual({ demanda: 1.2, ticket: 1.05, costes: 0.95 });
  });
});

describe("cambios que se llevan a otro punto", () => {
  it("conserva los supuestos comunes y los escenarios, pero no los que dependen del punto", () => {
    const p = new URLSearchParams("tramo=1954&sector=bar&s.ticket_medio=8&s.peregrinos_anuales=240000&s.captura_pct=0.1&e.pesimista=0.5,1,1");
    const q = cambiosComunes(p);
    expect(q.get("s.ticket_medio")).toBe("8");
    expect(q.get("e.pesimista")).toBe("0.5,1,1");
    expect(q.has("s.peregrinos_anuales")).toBe(false);
    expect(q.has("s.captura_pct")).toBe(false);
    expect(q.has("tramo")).toBe(false);
  });
});
