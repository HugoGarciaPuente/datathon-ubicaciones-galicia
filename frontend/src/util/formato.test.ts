import { describe, expect, it } from "vitest";
import { eurResultado, meses, rangoMeses, significativo } from "./formato";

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
