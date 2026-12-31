import { describe, expect, it } from "vitest";
import { bar, domain } from "./chart";
import { percent, periodName, points, signed } from "./format";
import { describe as describeReading } from "./reading";
import { isIgnored } from "./stats";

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
  it("puanı gereken kadar basamakla yazar", () => {
    expect([5, -2.5, 0.25, 0].map(points)).toEqual(["+5 puan", "−2,5 puan", "+0,25 puan", "0 puan"]);
  });
  it("dönemi adıyla yazar", () => expect(periodName("2026-11")).toBe("Kasım 2026"));
});

describe("sorudan anlaşılan", () => {
  it("yalnızca değişen ayarları sayar, sıfırı atlamaz", () => {
    expect(describeReading({ shock_bp: -500, deposit_beta: 0 })).toBe(
      "faiz −5 puan, mevduat faizi değişimin %0 kadarını izliyor",
    );
  });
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

describe("ziyaret sayacı", () => {
  it("?sayma ile gelen tarayıcıyı bir daha saymaz", () => {
    const saved = new Map<string, string>();
    const storage = {
      getItem: (key: string) => saved.get(key) ?? null,
      setItem: (key: string, value: string) => void saved.set(key, value),
    };
    expect(isIgnored("", storage)).toBe(false);
    expect(isIgnored("?sayma", storage)).toBe(true);
    expect(isIgnored("", storage)).toBe(true);
  });
});
