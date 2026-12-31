import { describe, expect, it } from "vitest";
import { bar, domain } from "./chart";
import { percent, periodName, signed } from "./format";

describe("sayı yazımı", () => {
  it("artı ve eksiyi açıkça yazar", () => {
    expect(signed(37.6)).toBe("+38");
    expect(signed(-26.94, 1)).toBe("−26,9");
  });
  it("yuvarlanınca sıfır olana işaret koymaz", () => {
    expect(signed(-0.04)).toBe("0");
    expect(signed(0.04, 1)).toBe("0");
  });
  it("yüzdeyi Türkçe yazar", () => expect(percent(15.63)).toBe("%15,6"));
  it("dönemi adıyla yazar", () => expect(periodName("2026-11")).toBe("Kasım 2026"));
});

describe("çubuklar", () => {
  it("eksi sıfırın solunda, artı sağında", () => {
    const range = domain([-30, 10]);
    expect(bar(-30, range)).toEqual({ start: 0, size: 75, zero: 75 });
    expect(bar(10, range)).toEqual({ start: 75, size: 25, zero: 75 });
  });
  it("hepsi sıfırken bölme hatası vermez", () => {
    expect(bar(0, domain([0, 0]))).toEqual({ start: 50, size: 0, zero: 50 });
  });
});
